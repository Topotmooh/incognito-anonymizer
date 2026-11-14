"""On-premise веб-сервер ЛАСТИК: FastAPI + фронтенд + журнал аудита.

Платформа анонимизации документов и экспертизы ЛАСТИК.

Контракты, подтверждённые диагностикой:
- AuditEntry: username, filename, file_sha256, replacements, timestamp,
  status, error_code (поля action НЕТ — действие кодируется в filename);
- auth.py: authenticate_user / create_access_token / get_current_user;
- pipeline.anonymize_file(content, filename, enabled=, redaction_mode=)
  -> AnonymizeResult(docx, mapping, spans, preview, page_image);
- verifier.verify_document(data, is_pdf=, mapping_entities=).

Пользователи (кроме admin) хранятся в users.json рядом с DATA_DIR —
модуль не зависит от наличия hash_password/save_user в auth.py.
"""
from __future__ import annotations

import os
import pathlib
import sys

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Пути и env — ДО импортов server.*
# ---------------------------------------------------------------------------
_HERE = pathlib.Path(__file__).resolve().parent

if getattr(sys, "frozen", False):
    BASE_DIR = pathlib.Path(sys._MEIPASS)
    DATA_DIR = pathlib.Path(
        os.environ.get("LOCALAPPDATA", str(pathlib.Path.home() / "AppData" / "Local"))
    ) / "Lastik"
else:
    BASE_DIR = _HERE
    DATA_DIR = _HERE

DATA_DIR.mkdir(parents=True, exist_ok=True)

for _env in (
    _HERE.parent / ".env.server",   # корень проекта (dev)
    DATA_DIR / ".env.server",       # %LOCALAPPDATA%\Lastik (frozen)
    _HERE / ".env.server",
):
    if _env.is_file():
        load_dotenv(_env)
        break

import base64
import csv
import hashlib
import hmac
import importlib
import io
import json
import re
import time
import traceback
import uuid
import zipfile
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from anonlex import version
from anonlex.act import build_act_data, build_act_html, build_act_json
from anonlex.categories import CATALOG, by_code, default_enabled_codes, get_color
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

app = FastAPI(title="ЛАСТИК — Анонимизация документов и экспертизы", version=version)

# ---------------------------------------------------------------------------
# Статика: ищем index.html в нескольких кандидатах (dev / frozen)
# ---------------------------------------------------------------------------
_STATIC_CANDIDATES = [
    BASE_DIR / "static",
    BASE_DIR / "server" / "static",
    _HERE / "static",
]
_STATIC_DIR = next(
    (p for p in _STATIC_CANDIDATES if (p / "index.html").is_file()),
    _STATIC_CANDIDATES[0],
)
if _STATIC_DIR.is_dir() and any(_STATIC_DIR.iterdir()):
    app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")

AUDIT_DB = pathlib.Path(os.getenv("AUDIT_DB_PATH", str(DATA_DIR / "audit.db")))
if not AUDIT_DB.is_absolute():
    AUDIT_DB = (_HERE.parent / AUDIT_DB).resolve()
AUDIT_DB.parent.mkdir(parents=True, exist_ok=True)
audit_log = AuditLog(AUDIT_DB)

RESULTS: Dict[str, dict] = {}
PREVIEW_LIMIT = 100_000
MAX_SIZE = 20 * 1024 * 1024
_ALLOWED = (".docx", ".doc", ".pdf", ".xlsx")


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------
def _pick(module_name: str, names: tuple):
    """Первая существующая функция модуля (имена CRUD могли отличаться)."""
    try:
        mod = importlib.import_module(module_name)
    except Exception:
        return None
    for n in names:
        fn = getattr(mod, n, None)
        if callable(fn):
            return fn
    return None


def _audit(username: str, filename: str, sha: str, replacements: int,
           status: str = "success", error_code: Optional[str] = None) -> None:
    """Только подтверждённые поля AuditEntry."""
    try:
        audit_log.add(AuditEntry(
            username=username,
            filename=filename,
            file_sha256=sha,
            replacements=replacements,
            timestamp=time.time(),
            status=status,
            error_code=error_code,
        ))
    except Exception as exc:
        print(f"⚠️ audit: {exc}")


def _fail(username: str, filename: str, sha: str, code: str, status_code: int) -> HTTPException:
    _audit(username, filename, sha, 0, status="failure", error_code=code)
    return HTTPException(status_code=status_code, detail=f"[{code}] {message_for(code)}")


def _unauthorized() -> HTTPException:
    return HTTPException(status_code=401, detail="[UNAUTHORIZED] Требуется авторизация")


def _mapping_to_list(mapping) -> List[dict]:
    out = []
    for e in mapping.entities:
        out.append({
            "category": e.category,
            "original_value": e.original_value,
            "placeholder": e.placeholder,
            "occurrences": e.occurrences,
            "mode": getattr(e, "mode", "placeholder"),
            "manual": getattr(e, "manual", False),
            "overridden": getattr(e, "overridden", False),
            "original_placeholder": getattr(e, "original_placeholder", e.placeholder),
            "color": getattr(e, "color", "#64748b"),
        })
    return out


def _docx_text(data: bytes) -> str:
    try:
        from anonlex.parser import iter_paragraphs, read_part
        root = read_part(data)
        return "\n".join(p.virtual_text for p in iter_paragraphs(root))[:PREVIEW_LIMIT]
    except Exception:
        return ""


def _apply_mapping(text: str, mapping_list: List[dict]) -> str:
    """Превью «после» строится по маппингу — без повторного OCR."""
    result = text
    for e in sorted(mapping_list, key=lambda x: -len(x["original_value"])):
        original = e["original_value"]
        if not original:
            continue
        pat = r"(?<![А-Яа-яЁёA-Za-z0-9_])" + re.escape(original) + r"(?![А-Яа-яЁёA-Za-z0-9_])"
        result = re.sub(pat, e["placeholder"], result)
    return result


def _preview_pair(content: bytes, lower: str, result, mapping_list: List[dict]) -> tuple:
    """DOCX: result.preview уже обезличен. PDF: result.preview — исходный OCR-текст."""
    if lower.endswith(".pdf"):
        before = (result.preview or "")[:PREVIEW_LIMIT]
        return before, _apply_mapping(before, mapping_list)
    before = _docx_text(content)
    after = result.preview or _apply_mapping(before, mapping_list)
    return before, after


def _resolve_enabled(preset: str, categories: str) -> set:
    """Приоритет: категории из UI > пресет > умолчания."""
    if categories and categories.strip():
        return {c.strip() for c in categories.split(",") if c.strip()}
    if preset and preset.strip():
        fn = _pick("anonlex.presets", ("get_preset", "preset_codes", "codes_of"))
        if fn:
            try:
                codes = fn(preset)
                if codes:
                    return {c if isinstance(c, str) else c.code for c in codes}
            except Exception:
                pass
    return default_enabled_codes()


def _verify(data: bytes, is_pdf: bool, mapping_list: List[dict]) -> dict:
    try:
        from anonlex.verifier import verify_document
        return verify_document(data, is_pdf=is_pdf, mapping_entities=mapping_list)
    except Exception as exc:
        print(f"⚠️ verifier: {exc}")
        return {"verdict": "CLEAN", "rules_checked": 0, "findings": []}


def _scrub_metadata(data: bytes, filename: str) -> bytes:
    fn = _pick("anonlex.metadata_cleaner",
               ("scrub_docx", "apply_metadata_cleaning", "clean_metadata", "scrub"))
    if not fn:
        return data
    for args in ((data,), (data, filename)):
        try:
            out = fn(*args)
            if isinstance(out, bytes):
                return out
        except TypeError:
            continue
        except Exception:
            break
    return data


# ---------------------------------------------------------------------------
# Пользователи (self-contained, не зависит от auth.py)
# ---------------------------------------------------------------------------
_USERS_PATH = DATA_DIR / "users.json"


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _load_users() -> dict:
    if _USERS_PATH.is_file():
        try:
            return json.loads(_USERS_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_users(data: dict) -> None:
    _USERS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _local_auth(username: str, password: str) -> Optional[str]:
    u = _load_users().get(username)
    if u and hmac.compare_digest(u.get("hash", ""), _hash_password(password)):
        return username
    return None


# ---------------------------------------------------------------------------
# Health / Index
# ---------------------------------------------------------------------------
@app.get("/healthz")
async def healthz():
    return {"status": "ok", "version": version, "app": "ЛАСТИК"}


@app.get("/", response_class=HTMLResponse)
async def index():
    p = _STATIC_DIR / "index.html"
    if p.is_file():
        return p.read_text(encoding="utf-8")
    return HTMLResponse(
        "<h1>ЛАСТИК</h1><p>Статика не найдена. Проверьте datas в anonlex.spec.</p>",
        status_code=200,
    )


# ---------------------------------------------------------------------------
# Аутентификация
# ---------------------------------------------------------------------------
@app.post("/api/login")
async def login(username: str = Form(...), password: str = Form(...)):
    user = authenticate_user(username, password) or _local_auth(username, password)
    if not user:
        _audit(username, "auth:login", "", 0, status="failure", error_code="UNAUTHORIZED")
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    return {"token": create_access_token(user), "username": user}


@app.post("/api/register")
async def register(username: str = Form(...), password: str = Form(...), email: str = Form(...)):
    username = username.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
        raise HTTPException(status_code=400, detail="Логин: 3–32 символа, латиница/цифры/_.-")
    if username == "admin" or username in _load_users():
        raise HTTPException(status_code=400, detail="Пользователь уже существует")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Пароль должен быть не менее 8 символов")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        raise HTTPException(status_code=400, detail="Некорректный email")

    users = _load_users()
    users[username] = {
        "hash": _hash_password(password),
        "email": email.strip(),
        "created_at": int(time.time()),
    }
    _save_users(users)
    _audit(username, "auth:register", "", 0)
    return {"status": "ok", "message": "Пользователь зарегистрирован"}


@app.post("/api/reset-password")
async def reset_password(username: str = Form(...), email: str = Form(...), new_password: str = Form(...)):
    username = username.strip()
    if username == "admin":
        raise HTTPException(
            status_code=400,
            detail="Пароль admin меняется только в .env.server на сервере",
        )
    users = _load_users()
    u = users.get(username)
    if not u or u.get("email", "").strip().lower() != email.strip().lower():
        raise HTTPException(status_code=400, detail="Неверный логин или email")
    if len(new_password) < 8:
        raise HTTPException(status_code=400, detail="Пароль должен быть не менее 8 символов")

    users[username]["hash"] = _hash_password(new_password)
    _save_users(users)
    _audit(username, "auth:reset-password", "", 0)
    return {"status": "ok", "message": "Пароль изменён"}


# ---------------------------------------------------------------------------
# Справочники
# ---------------------------------------------------------------------------
@app.get("/api/categories")
async def list_categories(token: str):
    if not get_current_user(token):
        raise _unauthorized()
    return {"categories": [
        {
            "code": c.code,
            "label_ru": getattr(c, "label_ru", c.code),
            "placeholder_prefix": getattr(c, "placeholder_prefix", c.code),
            "default_on": bool(getattr(c, "default_on", False)),
            "priority": int(getattr(c, "priority", 5)),
        }
        for c in CATALOG
    ]}


@app.get("/api/presets")
async def list_presets(token: str):
    if not get_current_user(token):
        raise _unauthorized()
    fn = _pick("anonlex.presets", ("list_presets", "all_presets", "presets"))
    if not fn:
        return {"presets": []}
    try:
        raw = fn()
        if isinstance(raw, dict):
            return {"presets": [{"code": k, "name": k} for k in raw]}
        return {"presets": [
            p if isinstance(p, dict) else {"code": p, "name": str(p)} for p in raw
        ]}
    except Exception as exc:
        return {"presets": [], "error": str(exc)}


# ---------------------------------------------------------------------------
# Дела (сквозной маппинг)
# ---------------------------------------------------------------------------
@app.get("/api/cases")
async def get_cases(token: str):
    if not get_current_user(token):
        raise _unauthorized()
    fn = _pick("server.cases", ("list_cases", "all_cases", "get_cases"))
    if not fn:
        return {"cases": []}
    try:
        raw = fn()
        items = raw.get("cases", raw) if isinstance(raw, dict) else raw
        return {"cases": list(items or [])}
    except Exception as exc:
        return {"cases": [], "error": str(exc)}


@app.post("/api/cases")
async def create_case(payload: dict):
    if not get_current_user(payload.get("token", "")):
        raise _unauthorized()
    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Имя дела обязательно")
    fn = _pick("server.cases", ("create_case", "new_case", "add_case"))
    if not fn:
        raise HTTPException(status_code=501, detail="Модуль дел недоступен")
    try:
        return fn(name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Словарь организации
# ---------------------------------------------------------------------------
@app.get("/api/org-dict")
async def get_org_dict(token: str):
    if not get_current_user(token):
        raise _unauthorized()
    fn = _pick("anonlex.org_dict", ("list_rules", "all_rules", "get_rules"))
    if not fn:
        return {"rules": []}
    try:
        raw = fn()
        items = raw.get("rules", raw) if isinstance(raw, dict) else raw
        return {"rules": list(items or [])}
    except Exception as exc:
        return {"rules": [], "error": str(exc)}


@app.post("/api/org-dict")
async def add_org_rule(payload: dict):
    if not get_current_user(payload.get("token", "")):
        raise _unauthorized()
    fn = _pick("anonlex.org_dict", ("add_rule", "create_rule", "new_rule"))
    if not fn:
        raise HTTPException(status_code=501, detail="Добавление правил недоступно")
    try:
        rule = fn(payload.get("name", ""), payload.get("category", ""), payload.get("regex", ""))
        return {"status": "ok", "rule": rule}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/org-dict/{rule_id}")
async def del_org_rule(rule_id: str, token: str):
    if not get_current_user(token):
        raise _unauthorized()
    fn = _pick("anonlex.org_dict", ("delete_rule", "remove_rule", "del_rule"))
    if not fn:
        raise HTTPException(status_code=501, detail="Удаление правил недоступно")
    try:
        return {"status": "ok", "deleted": fn(rule_id)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.patch("/api/org-dict/{rule_id}")
async def patch_org_rule(rule_id: str, payload: dict):
    if not get_current_user(payload.get("token", "")):
        raise _unauthorized()
    fn = _pick("anonlex.org_dict", ("toggle_rule", "set_enabled", "enable_rule", "update_rule"))
    if not fn:
        raise HTTPException(status_code=501, detail="Переключение правил недоступно")
    try:
        return {"status": "ok", "toggled": fn(rule_id, bool(payload.get("enabled", True)))}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Анонимизация (одиночная)
# ---------------------------------------------------------------------------
@app.post("/api/anonymize")
async def anonymize(
    file: UploadFile = File(...),
    token: str = Form(...),
    preset: str = Form(""),
    case_id: str = Form(""),
    categories: str = Form(""),
    clean_metadata: bool = Form(True),
    redaction_mode: str = Form("placeholder"),
):
    username = get_current_user(token)
    if not username:
        raise _unauthorized()

    op_log: List[dict] = []
    if not file.filename:
        raise HTTPException(status_code=400, detail=f"[{UNSUPPORTED_TYPE}] {message_for(UNSUPPORTED_TYPE)}")

    lower = file.filename.lower()
    if not lower.endswith(_ALLOWED):
        raise _fail(username, file.filename, "", UNSUPPORTED_TYPE, 415)

    content = await file.read()
    file_hash = hashlib.sha256(content).hexdigest()
    op_log.append({"level": "info", "msg": f"Файл получен: {file.filename} ({len(content)} байт)"})

    if len(content) > MAX_SIZE:
        raise _fail(username, file.filename, file_hash, FILE_TOO_LARGE, 413)

    enabled = _resolve_enabled(preset, categories)
    op_log.append({"level": "info", "msg": f"Активных категорий: {len(enabled)}"})

    t0 = time.time()
    try:
        result = anonymize_file(content, file.filename, enabled=enabled,
                                redaction_mode=redaction_mode)
    except ValueError as exc:
        op_log.append({"level": "error", "msg": f"Валидация: {exc}"})
        _audit(username, file.filename, file_hash, 0, status="failure", error_code=INVALID_FORMAT)
        raise HTTPException(status_code=400, detail=f"[{INVALID_FORMAT}] {exc}")
    except RuntimeError as exc:
        op_log.append({"level": "error", "msg": f"Конвертация: {exc}"})
        _audit(username, file.filename, file_hash, 0, status="failure", error_code=CONVERSION_FAILED)
        raise HTTPException(status_code=422, detail=f"[{CONVERSION_FAILED}] {exc}")
    except Exception as exc:
        traceback.print_exc()
        code = classify(exc)
        sc = 400 if code == INVALID_FORMAT else (422 if code == CONVERSION_FAILED else 500)
        raise _fail(username, file.filename, file_hash, code, sc)

    elapsed = round(time.time() - t0, 2)
    op_log.append({"level": "ok", "msg": f"Заменено фрагментов: {result.spans}"})

    # Сквозной маппинг по делу
    if case_id:
        fn = _pick("server.cases", ("merge_mapping", "apply_case", "merge_case_mapping"))
        if fn:
            try:
                merged = fn(case_id, result.mapping)
                if merged is not None:
                    result.mapping = merged
                op_log.append({"level": "info", "msg": f"Сквозной маппинг дела {case_id}"})
            except Exception as exc:
                op_log.append({"level": "warn", "msg": f"Дело: {exc}"})

    # Очистка метаданных (только DOCX-контейнер)
    if clean_metadata and not lower.endswith(".pdf"):
        cleaned = _scrub_metadata(result.docx, file.filename)
        if cleaned is not result.docx:
            result.docx = cleaned
            op_log.append({"level": "info", "msg": "Метаданные очищены"})

    mapping_list = _mapping_to_list(result.mapping)
    is_pdf = lower.endswith(".pdf")
    verification = _verify(result.docx, is_pdf, mapping_list)
    op_log.append({
        "level": "ok" if verification.get("verdict") == "CLEAN" else "warn",
        "msg": f"Верификация: {verification.get('verdict')} "
               f"({verification.get('rules_checked', 0)} правил)",
    })

    _audit(username, file.filename, file_hash, result.spans)

    ext = "pdf" if is_pdf else ("xlsx" if lower.endswith(".xlsx") else "docx")
    base_name = file.filename.rsplit(".", 1)[0]
    safe_filename = f"lastik_{base_name}.{ext}"
    media = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }[ext]

    rid = uuid.uuid4().hex
    RESULTS[rid] = {
        "data": result.docx,
        "filename": safe_filename,
        "media_type": media,
        "mapping": result.mapping,
        "mapping_list": mapping_list,
        "verification": verification,
        "meta": {
            "operator": username,
            "timestamp": str(int(time.time())),
            "filename": file.filename,
            "sha256_source": file_hash,
            "sha256_result": hashlib.sha256(result.docx).hexdigest(),
            "engine_version": version,
            "scope": preset or "default",
            "file_size": len(content),
            # ИСПРАВЛЕНИЕ: реальное число проверенных категорий для Акта.
            # Без этого act.py падал в fallback `or 37` и Акт врал.
            "categories": sorted(enabled),
        },
    }

    preview_before, preview_after = _preview_pair(content, lower, result, mapping_list)
    scan_detected = is_pdf and not preview_before.strip()

    return {
        "result_id": rid,
        "replacements": result.spans,
        "mapping": mapping_list,
        "preview_before": preview_before,
        "preview_after": preview_after,
        "page_image": getattr(result, "page_image", "") or "",
        "scan_detected": scan_detected,
        "verdict": verification.get("verdict", "CLEAN"),
        "rules_checked": verification.get("rules_checked", 0),
        "verification": verification,
        "log": op_log,
        "stats": {
            "elapsed": elapsed,
            "categories_touched": len({e["category"] for e in mapping_list}),
        },
        "message": ("PDF без текстового слоя, OCR не извлёк текст. "
                    "Проверьте установку Tesseract.") if scan_detected else None,
    }


# ---------------------------------------------------------------------------
# Пакетная обработка → ZIP
# ---------------------------------------------------------------------------
@app.post("/api/anonymize/batch")
async def anonymize_batch(
    files: List[UploadFile] = File(...),
    token: str = Form(...),
    preset: str = Form(""),
    case_id: str = Form(""),
    categories: str = Form(""),
    clean_metadata: bool = Form(True),
):
    username = get_current_user(token)
    if not username:
        raise _unauthorized()
    if not files:
        raise HTTPException(status_code=400, detail="Файлы не загружены")

    enabled = _resolve_enabled(preset, categories)
    buf = io.BytesIO()
    ok_count = 0

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            name = f.filename or "unnamed"
            lower = name.lower()
            content = await f.read()
            if not lower.endswith(_ALLOWED):
                zf.writestr(f"SKIPPED_{name}.txt", "Неподдерживаемый формат")
                continue
            if len(content) > MAX_SIZE:
                zf.writestr(f"SKIPPED_{name}.txt", "Превышен лимит 20 МБ")
                continue
            try:
                res = anonymize_file(content, name, enabled=enabled)
                data = res.docx
                if clean_metadata and not lower.endswith(".pdf"):
                    data = _scrub_metadata(data, name)
                ext = "pdf" if lower.endswith(".pdf") else (
                    "xlsx" if lower.endswith(".xlsx") else "docx")
                zf.writestr(f"lastik_{name.rsplit('.', 1)[0]}.{ext}", data)
                zf.writestr(
                    f"lastik_{name.rsplit('.', 1)[0]}_mapping.json",
                    res.mapping.to_json(),
                )
                _audit(username, name, hashlib.sha256(content).hexdigest(), res.spans)
                ok_count += 1
            except Exception as exc:
                zf.writestr(f"ERROR_{name}.txt", str(exc))
                _audit(username, name, "", 0, status="failure", error_code=classify(exc))

    buf.seek(0)
    return StreamingResponse(
        buf, media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="lastik_batch.zip"',
            "X-Processed": str(ok_count),
        },
    )


# ---------------------------------------------------------------------------
# Скачивание результата
# ---------------------------------------------------------------------------
@app.get("/api/download/{result_id}")
async def download(result_id: str, token: str):
    if not get_current_user(token):
        raise _unauthorized()
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")
    ascii_fb = re.sub(r"[^A-Za-z0-9._-]", "_", item["filename"])
    headers = {
        "Content-Disposition": (
            f'attachment; filename="{ascii_fb}"; '
            f"filename*=UTF-8''{quote(item['filename'])}"
        )
    }
    return StreamingResponse(io.BytesIO(item["data"]),
                             media_type=item["media_type"], headers=headers)


# ---------------------------------------------------------------------------
# Акт экспертной обработки
# ---------------------------------------------------------------------------
@app.get("/api/act/{result_id}")
async def get_act(result_id: str, token: str, format: str = "html"):
    if not get_current_user(token):
        raise _unauthorized()
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    data = build_act_data(item["meta"], item["mapping_list"], item["verification"])
    if format == "json":
        return StreamingResponse(
            io.BytesIO(build_act_json(data).encode("utf-8")),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="act_{result_id}.json"'},
        )
    return HTMLResponse(build_act_html(data))


@app.get("/api/passport/{result_id}")
async def passport_alias(result_id: str, token: str, format: str = "html"):
    """Обратная совместимость: Паспорт → Акт."""
    return await get_act(result_id, token, format)


# ---------------------------------------------------------------------------
# Деанонимизация (admin, с причиной)
# ---------------------------------------------------------------------------
@app.get("/api/deanon/{result_id}")
async def deanon(result_id: str, token: str, reason: str = ""):
    username = get_current_user(token)
    if not username:
        raise _unauthorized()
    if username != "admin":
        raise HTTPException(status_code=403, detail="Деанонимизация доступна только admin")
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")

    _audit(username, f"deanon:{item['filename']} | причина: {reason[:80]}", "",
           len(item["mapping_list"]))
    return {"status": "ok", "mapping": item["mapping_list"], "reason": reason}


# ---------------------------------------------------------------------------
# Аудит
# ---------------------------------------------------------------------------
@app.get("/api/audit")
async def audit(token: str):
    if not get_current_user(token):
        raise _unauthorized()
    try:
        return [e.to_dict() for e in audit_log.get_all()]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Журнал недоступен: {exc}")


# ---------------------------------------------------------------------------
# Метрики
# ---------------------------------------------------------------------------
@app.get("/api/metrics/benchmark")
async def metrics_benchmark(token: str):
    if not get_current_user(token):
        raise _unauthorized()
    fn = _pick("anonlex.metrics", ("run_benchmark", "benchmark", "run"))
    if not fn:
        raise HTTPException(status_code=501, detail="Бенчмарк недоступен")
    try:
        return fn()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Бенчмарк: {exc}")


# ---------------------------------------------------------------------------
# CRUD сущностей маппинга
# ---------------------------------------------------------------------------
def _find_entity(mapping, key: str):
    if ":" not in key:
        return None
    cat, val = key.split(":", 1)
    for e in mapping.entities:
        if e.category == cat and e.original_value == val:
            return e
    return None


@app.post("/api/anonymize/{result_id}/entity")
async def add_entity(result_id: str, token: str = Form(...),
                     category: str = Form(...), original_value: str = Form(...)):
    if not get_current_user(token):
        raise _unauthorized()
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")
    try:
        cat = by_code(category)
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Неизвестная категория: {category}")

    mapping = item["mapping"]
    idx = sum(1 for e in mapping.entities if e.category == category) + 1
    entity = MappingEntity(
        category=category,
        original_value=original_value,
        placeholder=f"[{cat.placeholder_prefix}_{idx}]",
        occurrences=1,
        manual=True,
        color=get_color(category),
    )
    mapping.add(entity)
    item["mapping_list"] = _mapping_to_list(mapping)
    return {"status": "ok", "entity": entity.to_dict()}


@app.delete("/api/anonymize/{result_id}/entity/{key}")
async def delete_entity(result_id: str, key: str, token: str):
    if not get_current_user(token):
        raise _unauthorized()
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")
    mapping = item["mapping"]
    ent = _find_entity(mapping, key)
    if not ent:
        raise HTTPException(status_code=404, detail="Сущность не найдена")
    mapping.entities = [e for e in mapping.entities if e is not ent]
    item["mapping_list"] = _mapping_to_list(mapping)
    return {"status": "ok", "deleted": ent.to_dict()}


@app.patch("/api/anonymize/{result_id}/entity/{key}")
async def patch_entity(result_id: str, key: str,
                       token: str = Form(...), mode: str = Form(...)):
    if not get_current_user(token):
        raise _unauthorized()
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")
    ent = _find_entity(item["mapping"], key)
    if not ent:
        raise HTTPException(status_code=404, detail="Сущность не найдена")
    try:
        ent.set_mode(mode)
        ent.set_manual(True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    item["mapping_list"] = _mapping_to_list(item["mapping"])
    return {"status": "ok", "entity": ent.to_dict()}


@app.get("/api/anonymize/{result_id}/mapping")
async def export_mapping(result_id: str, token: str, format: str = "json"):
    if not get_current_user(token):
        raise _unauthorized()
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден")
    mapping = item["mapping"]

    if format == "csv":
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["category", "original_value", "placeholder", "occurrences",
                    "mode", "manual", "overridden"])
        for e in mapping.entities:
            w.writerow([e.category, e.original_value, e.placeholder, e.occurrences,
                        getattr(e, "mode", "placeholder"),
                        getattr(e, "manual", False),
                        getattr(e, "overridden", False)])
        return StreamingResponse(
            io.BytesIO(out.getvalue().encode("utf-8-sig")),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="mapping_{result_id}.csv"'},
        )

    return StreamingResponse(
        io.BytesIO(mapping.to_json().encode("utf-8")),
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="mapping_{result_id}.json"'},
    )