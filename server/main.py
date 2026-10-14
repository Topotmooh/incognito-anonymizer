"""On-premise веб-сервер Incognito: FastAPI + фронтенд + журнал аудита.

Спринты 5b + 5c + 5e + 5d (продакшен):
- единые коды ошибок API (ТЗ UC-4) и аудит неудачных попыток;
- /healthz для Docker healthcheck и мониторинга;
- секреты только из env: SECRET_KEY, ADMIN_PASSWORD_HASH, AUDIT_DB_PATH.
"""

from __future__ import annotations

import hashlib
import io
import os
import pathlib
import re
import time
import traceback
import uuid
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from anonlex import __version__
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

app = FastAPI(title="Incognito On-Premise", version=__version__)
app.mount("/static", StaticFiles(directory=pathlib.Path(__file__).parent / "static"), name="static")

AUDIT_DB = pathlib.Path(os.getenv("AUDIT_DB_PATH", str(pathlib.Path(__file__).parent / "audit.db")))
AUDIT_DB.parent.mkdir(parents=True, exist_ok=True)
audit_log = AuditLog(AUDIT_DB)

# Результаты живут в памяти процесса до перезапуска.
RESULTS: dict[str, dict] = {}
PREVIEW_LIMIT = 100000
MAX_SIZE = 20 * 1024 * 1024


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


def _fail(username: str, filename: str, sha: str, code: str, status_code: int) -> HTTPException:
    """Фиксирует отказ в журнале аудита и возвращает ошибку с кодом (ТЗ UC-4)."""
    audit_log.add_failure(username, filename, sha, code)
    return HTTPException(status_code=status_code, detail=f"[{code}] {message_for(code)}")


@app.get("/healthz")
async def healthz():
    """Health-эндпоинт для Docker healthcheck и мониторинга (без auth)."""
    return {"status": "ok", "version": __version__}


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
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")

    if not file.filename:
        raise HTTPException(status_code=400, detail=f"[{UNSUPPORTED_TYPE}] {message_for(UNSUPPORTED_TYPE)}")

    lower_name = file.filename.lower()
    if not (
        lower_name.endswith(".docx")
        or lower_name.endswith(".doc")
        or lower_name.endswith(".pdf")
    ):
        raise _fail(username, file.filename, "", UNSUPPORTED_TYPE, 415)

    content = await file.read()
    file_hash = hashlib.sha256(content).hexdigest()
    if len(content) > MAX_SIZE:
        raise _fail(username, file.filename, file_hash, FILE_TOO_LARGE, 413)

    try:
        result = anonymize_file(content, file.filename)
    except Exception as exc:
        print(f"❌ Ошибка обработки файла {file.filename}:")
        print(traceback.format_exc())
        code = classify(exc)
        status_code = 400 if code == INVALID_FORMAT else (422 if code == CONVERSION_FAILED else 500)
        raise _fail(username, file.filename, file_hash, code, status_code)

    audit_log.add(
        AuditEntry(
            username=username,
            filename=file.filename,
            file_sha256=file_hash,
            replacements=result.spans,
            timestamp=time.time(),
        )
    )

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
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")
    item = RESULTS.get(result_id)
    if not item:
        raise HTTPException(status_code=404, detail="Результат не найден (сервер перезапускался)")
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
    """Журнал аудита: события с успехом/отказом и кодом ошибки."""
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail=f"[UNAUTHORIZED] {message_for('UNAUTHORIZED')}")
    entries = audit_log.get_all()
    return [e.to_dict() for e in entries]