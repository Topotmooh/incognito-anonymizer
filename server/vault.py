"""Зашифрованное хранилище маппинга: AES-256-GCM (спринт 8.0)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import List, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DB_PATH = Path(os.getenv("AUDIT_DB_PATH", str(Path(__file__).parent / "audit.db")))


def _load_secret() -> bytes:
    """Ключ Vault: VAULT_KEY / VAULT_KEY_PATH, иначе SECRET_KEY (совместимость)."""
    key_path = os.getenv("VAULT_KEY_PATH")
    if key_path:
        path = Path(key_path)
        if path.exists():
            return path.read_bytes().strip()
    return (
        os.getenv("VAULT_KEY")
        or os.getenv("SECRET_KEY")
        or "dev-secret-change-me"
    ).encode()


_SECRET = _load_secret()
_LOCK = threading.Lock()


def _key() -> bytes:
    return hashlib.pbkdf2_hmac("sha256", _SECRET, b"incognito-vault-v1", 120_000, 32)


def _init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS vault (
            result_id TEXT PRIMARY KEY,
            nonce TEXT NOT NULL,
            ct TEXT NOT NULL,
            owner TEXT NOT NULL,
            created_at REAL NOT NULL
        )"""
    )


def store(result_id: str, mapping_list: List[dict], username: str) -> None:
    nonce = os.urandom(12)
    ct = AESGCM(_key()).encrypt(
        nonce, json.dumps(mapping_list, ensure_ascii=False).encode("utf-8"), None
    )
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        _init_db(conn)
        conn.execute(
            "INSERT OR REPLACE INTO vault (result_id, nonce, ct, owner, created_at) VALUES (?,?,?,?,?)",
            (result_id, base64.b64encode(nonce).decode(), base64.b64encode(ct).decode(), username, time.time()),
        )
        conn.commit()


def reveal(result_id: str) -> Optional[List[dict]]:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        _init_db(conn)
        row = conn.execute("SELECT nonce, ct FROM vault WHERE result_id = ?", (result_id,)).fetchone()
    if not row:
        return None
    nonce = base64.b64decode(row[0])
    ct = base64.b64decode(row[1])
    plain = AESGCM(_key()).decrypt(nonce, ct, None)
    return json.loads(plain.decode("utf-8"))