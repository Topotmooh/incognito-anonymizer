"""Аутентификация: bcrypt + JWT (упрощённый, без внешних зависимостей)."""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Optional

# Хеш пароля администратора (по умолчанию: admin / admin123)
# В проде менять через env-переменную
ADMIN_PASSWORD_HASH = hashlib.sha256("admin123".encode()).hexdigest()

SECRET_KEY = "change-this-in-production"  # В проде: os.getenv("SECRET_KEY")


def authenticate_user(username: str, password: str) -> Optional[str]:
    """Проверяет логин/пароль. Возвращает username или None."""
    if username != "admin":
        return None
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    if not hmac.compare_digest(password_hash, ADMIN_PASSWORD_HASH):
        return None
    return username


def create_access_token(username: str) -> str:
    """Создаёт простой токен (username:timestamp:hmac)."""
    timestamp = str(int(time.time()))
    payload = f"{username}:{timestamp}"
    signature = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}:{signature}"


def get_current_user(token: str) -> Optional[str]:
    """Проверяет токен и возвращает username."""
    parts = token.split(":")
    if len(parts) != 3:
        return None
    username, timestamp, signature = parts
    payload = f"{username}:{timestamp}"
    expected = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    # Токен живёт 24 часа
    if time.time() - int(timestamp) > 86400:
        return None
    return username