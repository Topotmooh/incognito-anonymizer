"""On-premise веб-сервер AnonLex: FastAPI + фронтенд + журнал аудита (спринт 5b)."""

from __future__ import annotations

import hashlib
import io
import pathlib
import time
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from anonlex.pipeline import anonymize_docx
from server.auth import authenticate_user, create_access_token, get_current_user
from server.audit import AuditLog, AuditEntry

app = FastAPI(title="AnonLex On-Premise", version="0.1.0")
app.mount("/static", StaticFiles(directory=pathlib.Path(__file__).parent / "static"), name="static")

audit_log = AuditLog(pathlib.Path(__file__).parent / "audit.db")


@app.get("/", response_class=HTMLResponse)
async def index():
    """Главная страница: загрузка документа."""
    return (pathlib.Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


@app.post("/api/login")
async def login(username: str = Form(...), password: str = Form(...)):
    """Аутентификация: возвращает JWT-токен."""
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
    """Анонимизация .docx: принимает файл, возвращает обезличенную копию + маппинг."""
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail="Недействительный токен")

    if not file.filename or not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Нужен файл .docx")

    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Файл больше 20 МБ")

    try:
        result = anonymize_docx(content)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ошибка обработки: {exc}")

    # Журнал аудита
    file_hash = hashlib.sha256(content).hexdigest()
    audit_log.add(
        AuditEntry(
            username=username,
            filename=file.filename,
            file_sha256=file_hash,
            replacements=result.spans,
            timestamp=time.time(),
        )
    )

    # Возвращаем файл + маппинг как JSON в заголовке
    headers = {
        "X-Mapping": result.mapping.to_json(),
        "X-Replacements": str(result.spans),
    }
    return StreamingResponse(
        io.BytesIO(result.docx),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
        filename=f"anon_{file.filename}",
    )


@app.get("/api/audit")
async def audit(token: str):
    """Журнал аудита: список обработанных файлов."""
    username = get_current_user(token)
    if not username:
        raise HTTPException(status_code=401, detail="Недействительный токен")
    entries = audit_log.get_all()
    return [e.to_dict() for e in entries]