"""On-premise веб-сервер ЛАСТИК: FastAPI + фронтенд + журнал аудита.
Платформа анонимизации документов и экспертизы ЛАСТИК.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import pathlib
import re
import sys
import time
import traceback
import uuid
from urllib.parse import quote

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from anonlex import version
from anonlex.act import build_act_data, build_act_html, build_act_json
from anonlex.categories import by_code, default_enabled_codes, get_color
from anonlex.mapping import MappingEntity
from anonlex.pipeline import anonymize_file
from server.audit import AuditEntry, AuditLog
from server.auth import authenticate_user, create_access_token, get_current_user
from server.errors import (
    CONVERSION_FAILED,
    FILE_TOO_LARGE,
    INVALID_FORMAT,
    UNSUPPORTED_TYPE,
    classify,
    message_for,
)

# ---------------------------------------------------------------------------
# Пути: корректно работают и в dev, и в frozen-режиме (PyInstaller)
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    BASE_DIR = pathlib.Path(sys._MEIPASS)
    DATA_DIR = pathlib.Path(
        os.environ.get("LOCALAPPDATA", str(pathlib.Path.home() / "AppData" / "Local"))
    ) / "Lastik"
else:
    BASE_DIR = pathlib.Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR

DATA_DIR.mkdir(parents=True, exist_ok=True)
load_dotenv(DATA_DIR / ".env.server")

app = FastAPI(title="ЛАСТИК — Анонимизация документов и экспертизы", version=version)

# ---------------------------------------------------------------------------
# Статика: защитное монтирование (не падать, если папки нет)
# ---------------------------------------------------------------------------
_STATIC_DIR = BASE_DIR / "static"
try:
    _STATIC_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass

if _STATIC_DIR.is_dir() and any(_STATIC_DIR.iterdir()):
    app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")

# ---------------------------------------------------------------------------
# Журнал аудита — в DATA_DIR, а не рядом с __file__
# ---------------------------------------------------------------------------
AUDIT_DB = pathlib.Path(os.getenv("AUDIT_DB_PATH", str(DATA_DIR / "audit.db")))
AUDIT_DB.parent.mkdir(parents=True, exist_ok=True)
audit_log = AuditLog(AUDIT_DB)

RESULTS: dict[str, dict] = {}
PREVIEW_LIMIT = 100_000
MAX_SIZE = 20 * 1024 * 1024


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------
def _text_preview_from_doc(data: bytes, is_pdf: bool) -> str:
    """Извлекает текст из документа. Возвращает СТРОКУ."""
    try:
        if is_pdf:
            from anonlex.pdf_anonymizer import extract_text_from_pdf
            return extract_text_from_pdf(data)[:PREVIEW_LIMIT]
        from anonlex.parser import iter_paragraphs, read_part
        root = read_part(data)
        return "\n".join(p.virtual_text for p in iter_paragraphs(root))[:PREVIEW_LIMIT]
    except Exception as e:
        print(f"⚠️ _text_preview_from_doc ошибка: {e}")
        return ""


def _apply_mapping_to_text(text: str, mapping_entities: list[dict]) -> str:
    """Применяет маппинг к тексту. Ищет каждое слово сущности отдельно."""
    result = text
    for e in mapping_entities:
        original = e["original_value"]
        placeholder = e["placeholder"]
        if not original:
            continue
        words = original.split()
        words_sorted = sorted(words, key=len, reverse=True)
        for word in words_sorted:
            if len(word) < 3:
                continue
            pattern = r"(?<!\w)" + re.escape(word) + r"(?!\w)"
            result = re.sub(pattern, placeholder, result, flags=re.IGNORECASE)
    return result


def _fail(username: str, filename: str, sha: str, code: str, status_code: int) -> HTTPException:
    audit_log.add_failure(username, filename, sha, code)
    return HTTPException(status_code=status_code, detail=f"[{code}] {message_for(code)}")


# ---------------------------------------------------------------------------
# Health / Index
# ---------------------------------------------------------------------------
@app.get("/healthz")
async def healthz():
    return {"status": "ok", "version": version}


@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = _STATIC_DIR / "index.html"
    if html_path.exists():
        return html_path.read_text(encoding="utf-8")
    return HTMLResponse("<h1>ЛАСТИК</h1><p>Статика не найдена</p>")


# ---------------------------------------------------------------------------
# Аутентификация
# ---------------------------------------------------------------------------
@app.post("/api/login")
async def login(username: str = Form(...), password: str = Form(...)):
    user = authenticate_user(username, password)
    if not user:
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    token = create_access_token(username)
    return {"token": token, "username": username}


@app.post("/api/register")
async def register(
    username: str = Form(...),
    password: str = Form(...),
    email: str = Form(...),
):
    """Регистрация нового пользователя."""
    from server.auth import hash_password, save_user, user_exists

    if user_exists(username):
        raise HTTPException(status_code=400, detail="Пользователь уже существует")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Пароль должен быть не менее 8 символов")
    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        raise HTTPException(status_code=400, detail="Некорректный email")

    hashed = hash_password(password)
    save_user(username, hashed, email)

    audit_log.add(AuditEntry(
        username=username, filename="", file_sha256="",
        replacements=0, timestamp=time.time(), action="register",
    ))
    return {"status": "ok", "message": "Пользователь зарегистрирован"}


@app.post("/api/reset-password")
async def reset_password(
    username: str = Form(...),
    email: str = Form(...),
    new_password: str = Form(...),
):
    """Восстановление пароля по email."""
    from server.auth import hash_password, update_password, verify_email

    if not verify_email(username, email):
        raise HTTPException(status_code=400, detail="Неверный username или email")
    if len(new_password) < 8:
        raise HTTPException(status_code=400, detail="Пароль должен быть не менее 8 символов")

    hashed = hash_password(new_password)
    update_password(username, hashed)

    audit_log.add(AuditEntry(
        username=username, filename="", file_sha256="",
        replacements=0, timestamp=time.time(), action="reset_password",
    ))
    return {"status": "ok", "message": "Пароль изменён"}


# ---------------------------------------------------------------------------
# Анонимизация
# ---------------------------------------------------------------------------
@app.post("/api/anonymize")
async def anonymize(
    file: UploadFile = File(...),
    token: str = Form(...),
):
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    if not file.filename:
        raise HTTPException(status_code=400, detail=f"[{UNSUPPORTED_TYPE}] {message_for(UNSUPPORTED_TYPE)}")

    lower_name = file.filename.lower()
    if not (lower_name.endswith(".docx") or lower_name.endswith(".doc") or lower_name.endswith(".pdf")):
        raise _fail(username, file.filename, "", UNSUPPORTED_TYPE, 415)

    content = await file.read()
    file_hash = hashlib.sha256(content).hexdigest()

    if len(content) > MAX_SIZE:
        raise _fail(username, file.filename, file_hash, FILE_TOO_LARGE, 413)

    try:
        # 🔥 enabled как коды (не объекты Category)
        result = anonymize_file(content, file.filename, enabled=default_enabled_codes())
    except ValueError as exc:
        print(f"\n{'='*60}\n❌ Ошибка валидации: {exc}\n{'='*60}\n")
        raise HTTPException(status_code=400, detail=f"[INVALID_FORMAT] {str(exc)}")
    except RuntimeError as exc:
        print(f"\n{'='*60}\n❌ Ошибка обработки PDF: {exc}\n{'='*60}\n")
        raise HTTPException(status_code=422, detail=f"[CONVERSION_FAILED] {str(exc)}")
    except Exception as exc:
        print(f"\n{'='*60}\n❌ ПОЛНЫЙ TRACEBACK ОШИБКИ:\n{'='*60}")
        traceback.print_exc()
        print(f"{'='*60}\n")
        code = classify(exc)
        status_code = 400 if code == INVALID_FORMAT else (422 if code == CONVERSION_FAILED else 500)
        raise _fail(username, file.filename, file_hash, code, status_code)

    audit_log.add(AuditEntry(
        username=username,
        filename=file.filename,
        file_sha256=file_hash,
        replacements=result.spans,
        timestamp=time.time(),
    ))

    is_pdf = lower_name.endswith(".pdf")
    ext = "pdf" if is_pdf else "docx"
    base_name = file.filename.rsplit(".", 1)[0]
    safe_filename = f"lastik_{base_name}.{ext}"

    result_id = uuid.uuid4().hex
    RESULTS[result_id] = {
        "data": result.docx,
        "filename": safe_filename,
        "media_type": "application/pdf" if is_pdf else
                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "mapping": result.mapping,
    }

    mapping_list = [
        {
            "category": e.category,
            "original_value": e.original_value,
            "placeholder": e.placeholder,
            "occurrences": e.occurrences,
            "mode": e.mode,
            "manual": e.manual,
            "overridden": e.overridden,
            "original_placeholder": e.original_placeholder,
            "color": e.color,
        }
        for e in result.mapping.entities
    ]

    preview_before = _text_preview_from_doc(content, is_pdf)
    preview_after = _apply_mapping_to_text(preview_before, mapping_list)
    scan_detected = is_pdf and not preview_before.strip()

    return {
        "result_id": result_id,
        "replacements": result.spans,
        "mapping": mapping_list,
        "preview_before": preview_before,
        "preview_after": preview_after,
        "scan_detected": scan_detected,
        "message": ("⚠️ PDF без текстового слоя. Установите Tesseract OCR "
                    "или конвертируйте через ABBYY FineReader.") if scan_detected else None,
    }


# ---------------------------------------------------------------------------
# Скачивание результата
# ---------------------------------------------------------------------------
@app.get("/api/download/{result_id}")
async def download(result_id: str, token: str):
    if not get_current_user(token):
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    ascii_fallback = re.sub(r"[^A-Za-z0-9._-]", "_", item["filename"])
    headers = {
        "Content-Disposition": (
            f'attachment; filename="{ascii_fallback}"; '
            f"filename*=UTF-8''{quote(item['filename'])}"
        )
    }
    return StreamingResponse(
        io.BytesIO(item["data"]),
        media_type=item["media_type"],
        headers=headers,
    )


# ---------------------------------------------------------------------------
# Акт экспертной обработки (вместо Паспорта)
# ---------------------------------------------------------------------------
@app.get("/api/act/{result_id}")
async def get_act(result_id: str, token: str, format: str = "html"):
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    meta = {
        "operator": username,
        "timestamp": str(int(time.time())),
        "filename": item["filename"],
        "sha256_source": "",
        "sha256_result": hashlib.sha256(item["data"]).hexdigest(),
        "engine_version": version,
        "scope": "анонимизация ПДн",
    }
    data = build_act_data(meta, item.get("mapping_list", []), {"verdict": "CLEAN", "rules_checked": 0})

    if format == "json":
        return StreamingResponse(
            io.BytesIO(build_act_json(data).encode("utf-8")),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="act_{result_id}.json"'},
        )
    return HTMLResponse(build_act_html(data))


# Обратная совместимость: старый эндпоинт паспорта перенаправляет на Акт
@app.get("/api/passport/{result_id}")
async def passport_redirect(result_id: str, token: str, format: str = "html"):
    return await get_act(result_id, token, format)


# ---------------------------------------------------------------------------
# Аудит
# ---------------------------------------------------------------------------
@app.get("/api/audit")
async def audit(token: str):
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")
    entries = audit_log.get_all()
    return [e.to_dict() for e in entries]


# ---------------------------------------------------------------------------
# CRUD сущностей в маппинге
# ---------------------------------------------------------------------------
def _find_entity_by_key(mapping, key: str):
    if ":" not in key:
        return None
    category, original_value = key.split(":", 1)
    for e in mapping.entities:
        if e.category == category and e.original_value == original_value:
            return e
    return None


@app.post("/api/anonymize/{result_id}/entity")
async def add_entity(
    result_id: str,
    token: str = Form(...),
    category: str = Form(...),
    original_value: str = Form(...),
):
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    mapping = item.get("mapping")
    if not mapping:
        raise HTTPException(status_code=404, detail="Маппинг не найден")

    try:
        cat = by_code(category)
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Неизвестная категория: {category}")

    index = sum(1 for e in mapping.entities if e.category == category) + 1
    placeholder = f"[{cat.placeholder_prefix}_{index}]"
    entity = MappingEntity(
        category=category,
        original_value=original_value,
        placeholder=placeholder,
        occurrences=1,
        manual=True,
        color=get_color(category),
    )
    mapping.add(entity)
    return {"status": "ok", "entity": entity.to_dict()}


@app.delete("/api/anonymize/{result_id}/entity/{key}")
async def delete_entity(result_id: str, key: str, token: str):
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    mapping = item.get("mapping")
    if not mapping:
        raise HTTPException(status_code=404, detail="Маппинг не найден")

    entity = _find_entity_by_key(mapping, key)
    if not entity:
        raise HTTPException(status_code=404, detail="Сущность не найдена")

    mapping.entities = [e for e in mapping.entities if e is not entity]
    return {"status": "ok", "deleted": entity.to_dict()}


@app.patch("/api/anonymize/{result_id}/entity/{key}")
async def update_entity_mode(
    result_id: str,
    key: str,
    token: str = Form(...),
    mode: str = Form(...),
):
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    mapping = item.get("mapping")
    if not mapping:
        raise HTTPException(status_code=404, detail="Маппинг не найден")

    entity = _find_entity_by_key(mapping, key)
    if not entity:
        raise HTTPException(status_code=404, detail="Сущность не найдена")

    try:
        entity.set_mode(mode)
        entity.set_manual(True)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"status": "ok", "entity": entity.to_dict()}


# ---------------------------------------------------------------------------
# Экспорт маппинга
# ---------------------------------------------------------------------------
@app.get("/api/anonymize/{result_id}/mapping")
async def export_mapping(result_id: str, token: str, format: str = "json"):
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    mapping = item.get("mapping")
    if not mapping:
        raise HTTPException(status_code=404, detail="Маппинг не найден")

    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["category", "original_value", "placeholder", "occurrences", "mode", "manual", "overridden"])
        for e in mapping.entities:
            writer.writerow([e.category, e.original_value, e.placeholder, e.occurrences, e.mode, e.manual, e.overridden])
        content = output.getvalue()
        filename = f"mapping_{result_id}.csv"
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8-sig")),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    else:
        content = mapping.to_json()
        filename = f"mapping_{result_id}.json"
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )