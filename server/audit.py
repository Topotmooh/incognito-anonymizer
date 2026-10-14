"""Журнал аудита: SQLite, события с успехом/отказом и кодом ошибки (5d.2)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class AuditEntry:
    """Запись в журнале аудита."""

    username: str
    filename: str
    file_sha256: str
    replacements: int
    timestamp: float
    status: str = "success"
    error_code: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "username": self.username,
            "filename": self.filename,
            "file_sha256": self.file_sha256,
            "replacements": self.replacements,
            "timestamp": self.timestamp,
            "status": self.status,
            "error_code": self.error_code,
        }


class AuditLog:
    """Журнал аудита на SQLite с миграцией старых баз."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS anonymization_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_sha256 TEXT NOT NULL,
                    replacements INTEGER NOT NULL,
                    timestamp REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'success',
                    error_code TEXT
                )
                """
            )
            cols = {row[1] for row in conn.execute("PRAGMA table_info(anonymization_events)")}
            if "status" not in cols:
                conn.execute(
                    "ALTER TABLE anonymization_events ADD COLUMN status TEXT NOT NULL DEFAULT 'success'"
                )
            if "error_code" not in cols:
                conn.execute("ALTER TABLE anonymization_events ADD COLUMN error_code TEXT")

    def add(self, entry: AuditEntry):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO anonymization_events (username, filename, file_sha256, replacements, timestamp, status, error_code) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (entry.username, entry.filename, entry.file_sha256, entry.replacements, entry.timestamp, entry.status, entry.error_code),
            )

    def add_failure(self, username: str, filename: str, file_sha256: str, error_code: str):
        """ТЗ UC-4 / требование ИБ: неудачные попытки тоже фиксируются."""
        import time

        self.add(
            AuditEntry(
                username=username,
                filename=filename,
                file_sha256=file_sha256,
                replacements=0,
                timestamp=time.time(),
                status="failure",
                error_code=error_code,
            )
        )

    def get_all(self) -> List[AuditEntry]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT username, filename, file_sha256, replacements, timestamp, status, error_code FROM anonymization_events ORDER BY timestamp DESC"
            ).fetchall()
        return [AuditEntry(*row) for row in rows]