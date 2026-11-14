"""Аутентификация ЛАСТИК.

admin — из env (ADMIN_PASSWORD_HASH), остальные — из users.json.
Секреты читаются В МОМЕНТ ВЫЗОВА, не при импорте: иначе uvicorn --reload
кэширует старое значение и вход «не принимается».
Формат токена: base64(username:timestamp:sha256(payload)[:32]), TTL 24 ч.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import pathlib
import sys
import time
from typing import Optional

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Пути + загрузка .env.server (сам модуль, чтобы работать и при прямом импорте)
# ---------------------------------------------------------------------------
_HERE = pathlib.Path(__file__).resolve().parent

if getattr(sys, "frozen", False):
    _DATA_DIR = pathlib.Path(
        os.environ.get("LOCALAPPDATA", str(pathlib.Path.home() / "AppData" / "Local"))
    ) / "Lastik"
else:
    _DATA_DIR = _HERE

for _env in (_HERE.parent / ".env.server", _DATA_DIR / ".env.server", _HERE / ".env.server"):
    if _env.is_file():
        load_dotenv(_env)
        break


def _data_dir() -> pathlib.Path:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    return _DATA_DIR


def _users_path() -> pathlib.Path:
    return _data_dir() / "users.json"


def _admin_hash() -> str:
    return os.getenv("ADMIN_PASSWORD_HASH", "")


def _secret_key() -> str:
    return os.getenv("SECRET_KEY", "lastik-dev-secret-change-me")


# ---------------------------------------------------------------------------
# Хеш пароля (sha256 hex — совместим с ADMIN_PASSWORD_HASH из .env.server)
# ---------------------------------------------------------------------------
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Хранилище пользователей
# ---------------------------------------------------------------------------
def _load_users() -> dict:
    p = _users_path()
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_users(data: dict) -> None:
    _users_path().write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def user_exists(username: str) -> bool:
    return username in _load_users()


def save_user(username: str, password_hash: str, email: str = "") -> None:
    data = _load_users()
    data[username] = {
        "hash": password_hash,
        "email": email,
        "created_at": int(time.time()),
    }
    _save_users(data)


def verify_email(username: str, email: str) -> bool:
    u = _load_users().get(username)
    return bool(u) and u.get("email", "").strip().lower() == email.strip().lower()


def update_password(username: str, password_hash: str) -> bool:
    data = _load_users()
    if username not in data:
        return False
    data[username]["hash"] = password_hash
    _save_users(data)
    return True


# ---------------------------------------------------------------------------
# Проверка подлинности
# ---------------------------------------------------------------------------
def authenticate_user(username: str, password: str) -> Optional[str]:
    if username == "admin":
        h = _admin_hash()
        if h and hmac.compare_digest(h, hash_password(password)):
            return "admin"
        return None
    u = _load_users().get(username)
    if u and hmac.compare_digest(u.get("hash", ""), hash_password(password)):
        return username
    return None


# ---------------------------------------------------------------------------
# Токены
# ---------------------------------------------------------------------------
def _sign(payload: str) -> str:
    return hmac.new(_secret_key().encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]


def create_access_token(username: str) -> str:
    payload = f"{username}:{int(time.time())}"
    raw = f"{payload}:{_sign(payload)}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def get_current_user(token: str) -> Optional[str]:
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        username, ts, sig = raw.split(":")
        if not hmac.compare_digest(sig, _sign(f"{username}:{ts}")):
            return None
        if time.time() - int(ts) > 86400:
            return None
        return username
    except Exception:
        return None