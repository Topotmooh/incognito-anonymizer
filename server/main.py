"""On-premise веб-сервер Incognito: FastAPI + фронтенд + журнал аудита.

Спринты 5b + 5c + 5e: визуализация результата для юристов (таблица маппинга,
превью «До / После»), поддержка .docx / .doc / .pdf с текстовым слоем.
"""

from __future__ import annotations

import hashlib
import io
import pathlib
import re
import time
import traceback
import uuid
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from anonlex.pipeline import anonymize_file
from server.auth import authenticate_user, create_access_token, get_current_user
from server.audit import AuditLog, AuditEntry

app = FastAPI(title="Incognito On-Premise", version="0.1.0")
app.mount("/static", StaticFiles(directory=pathlib.Path(__file__).parent / "static"), name="static")

audit_log = AuditLog(pathlib.Path(__file__).parent / "audit.db")

# Результаты живут в памяти процесса до перезапуска (как маппинги бота):
# ссылка скачивания работает, пока сервер не перезапустили.
RESULTS: dict[str, dict] = {}
PREVIEW_LIMIT = 100000


def _text_preview(data: bytes, is_pdf: bool) -> str:
    """Склеивает видимый текст документа для превью «До / После»."""
    try:
        if is_pdf:
            import fitz

            with fitz.open(stream=data, filetype="pdf") as doc:
                return "\n".join(p.get_text() for p in doc)[:PREVIEW_LIMIT]
        from anonlex.parser import iter_paragraphs, read_part

        root = read_part(data)
        return "\n".join(p.virtual_text for p in iter_paragraphs(root))[:PREVIEW_LIMIT]
    except Exception:
        return ""


@app.get("/", response_class=HTMLResponse)
async def index():
    """Главная страница: загрузка документа."""
    return (pathlib.Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


@app.post("/api/login")
async def login(username: str = Form(...), password: str = Form(...)):
    """Аутентификация: возвращает токен."""
    user = authenticate_user(username, password)
    if not user:
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    token = create_access_token(username)
    return {"token": token, "username": username}


@app.post("/api/anonymize")
async def anonymize(
    file: UploadFile = File(...),
    token: str = Form(...),
):
    """Анонимизация .docx/.doc/.pdf: возвращает JSON с маппингом и превью."""
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail="Недействительный токен")

    if not file.filename:
        raise HTTPException(status_code=400, detail="Файл не указан")

    lower_name = file.filename.lower()
    if not (
        lower_name.endswith(".docx")
        or lower_name.endswith(".doc")
        or lower_name.endswith(".pdf")
    ):
        raise HTTPException(status_code=400, detail="Нужен файл .docx, .doc или .pdf")

    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Файл больше 20 МБ")

    try:
        result = anonymize_file(content, file.filename)
    except Exception as exc:
        print(f"❌ Ошибка обработки файла {file.filename}:")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Ошибка обработки: {exc}")

    # Журнал аудита
    audit_log.add(
        AuditEntry(
            username=username,
            filename=file.filename,
            file_sha256=hashlib.sha256(content).hexdigest(),
            replacements=result.spans,
            timestamp=time.time(),
        )
    )

    # Готовим файл к скачиванию и превью для юриста
    is_pdf = lower_name.endswith(".pdf")
    ext = "pdf" if is_pdf else "docx"  # .doc отдаём как .docx (честное ограничение)
    base_name = file.filename.rsplit(".", 1)[0]
    safe_filename = f"incognito_{base_name}.{ext}"
    result_id = uuid.uuid4().hex
    RESULTS[result_id] = {
        "data": result.docx,
        "filename": safe_filename,
        "media_type": (
            "application/pdf"
            if is_pdf
            else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
    }

    return {
        "result_id": result_id,
        "replacements": result.spans,
        "mapping": [
            {
                "category": e.category,
                "original_value": e.original_value,
                "placeholder": e.placeholder,
                "occurrences": e.occurrences,
            }
            for e in result.mapping.entities
        ],
        "preview_before": _text_preview(content, is_pdf),
        "preview_after": _text_preview(result.docx, is_pdf),
    }


@app.get("/api/download/{result_id}")
async def download(result_id: str, token: str):
    """Скачивание обезличенного файла по идентификатору результата."""
    if not get_current_user(token):
        raise HTTPException(status_code=401, detail="Недействительный токен")
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден (сервер перезапускался)")
    # HTTP-заголовки кодируются latin-1: кириллица в имени недопустима.
    # Даём ASCII-fallback + RFC 5987 filename* с UTF-8 percent-encoding.
    ascii_fallback = re.sub(r"[^A-Za-z0-9._-]", "_", item["filename"])
    headers = {
        "Content-Disposition": (
            f'attachment; filename="{ascii_fallback}"; '
            f"filename*=UTF-8''{quote(item['filename'])}"
        ),
    }
    return StreamingResponse(
        io.BytesIO(item["data"]), media_type=item["media_type"], headers=headers
    )


@app.get("/api/audit")
async def audit(token: str):
    """Журнал аудита: список обработанных файлов."""
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail="Недействительный токен")
    entries = audit_log.get_all()
    return [e.to_dict() for e in entries]