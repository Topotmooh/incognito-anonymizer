"""Роли доступа: operator / reviewer / officer (спринт 8.0)."""

from __future__ import annotations

import json
import os
from pathlib import Path

ROLES_PATH = Path(os.getenv("ROLES_PATH", str(Path(__file__).parent / "roles.json")))
DEFAULT_ROLE = "operator"
OVERRIDES = {"admin": "officer"}  # админ всегда compliance-офицер
VALID = {"operator", "reviewer", "officer"}


def _load() -> dict:
    if ROLES_PATH.exists():
        try:
            return json.loads(ROLES_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def get_role(username: str) -> str:
    if username in OVERRIDES:
        return OVERRIDES[username]
    role = _load().get(username, DEFAULT_ROLE)
    return role if role in VALID else DEFAULT_ROLE


def set_role(username: str, role: str) -> None:
    if role not in VALID:
        raise ValueError(f"Неизвестная роль: {role}")
    data = _load()
    data[username] = role
    ROLES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")