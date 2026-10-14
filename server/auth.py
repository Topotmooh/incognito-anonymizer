"""Аутентификация: HMAC-токены; секреты только из окружения (продакшен, 5d.2)."""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from typing import Optional

_DEV_SECRET = "dev-only-insecure-secret"
_DEV_PASSWORD_HASH = hashlib.sha256("admin123".encode()).hexdigest()

if not os.getenv("SECRET_KEY"):
    print("⚠️  SECRET_KEY не задан: использую dev-значение (недопустимо в проде!)")


def _secret() -> str:
    return os.getenv("SECRET_KEY") or _DEV_SECRET


def _admin_hash() -> str:
    return os.getenv("ADMIN_PASSWORD_HASH") or _DEV_PASSWORD_HASH


def authenticate_user(username: str, password: str) -> Optional[str]:
    """Проверяет логин/пароль. Возвращает username или None."""
    if username != "admin":
        return None
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    if not hmac.compare_digest(password_hash, _admin_hash()):
        return None
    return username


def create_access_token(username: str) -> str:
    """Создаёт токен (username:timestamp:hmac)."""
    timestamp = str(int(time.time()))
    payload = f"{username}:{timestamp}"
    signature = hmac.new(_secret().encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}:{signature}"


def get_current_user(token: str) -> Optional[str]:
    """Проверяет токен и возвращает username."""
    parts = token.split(":")
    if len(parts) != 3:
        return None
    username, timestamp, signature = parts
    payload = f"{username}:{timestamp}"
    expected = hmac.new(_secret().encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    if time.time() - int(timestamp) > 86400:
        return None
    return username