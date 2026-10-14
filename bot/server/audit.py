"""Журнал аудита: SQLite, таблица anonymization_events."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass
class AuditEntry:
    """Запись в журнале аудита."""

    username: str
    filename: str
    file_sha256: str
    replacements: int
    timestamp: float

    def to_dict(self) -> dict:
        return {
            "username": self.username,
            "filename": self.filename,
            "file_sha256": self.file_sha256,
            "replacements": self.replacements,
            "timestamp": self.timestamp,
        }


class AuditLog:
    """Журнал аудита на SQLite."""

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
                    timestamp REAL NOT NULL
                )
                """
            )

    def add(self, entry: AuditEntry):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO anonymization_events (username, filename, file_sha256, replacements, timestamp) VALUES (?, ?, ?, ?, ?)",
                (entry.username, entry.filename, entry.file_sha256, entry.replacements, entry.timestamp),
            )

    def get_all(self) -> List[AuditEntry]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT username, filename, file_sha256, replacements, timestamp FROM anonymization_events ORDER BY timestamp DESC"
            ).fetchall()
        return [AuditEntry(*row) for row in rows]