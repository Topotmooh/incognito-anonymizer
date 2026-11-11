"""Дела (кейсы): сквозной маппинг по документам (спринт 8.0, хотфикс B-003)."""

from __future__ import annotations

import io
import json
import os
import sqlite3
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

DB_PATH = Path(os.getenv("AUDIT_DB_PATH", str(Path(__file__).parent / "audit.db")))
_LOCK = threading.Lock()


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS cases (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            owner TEXT NOT NULL,
            created_at REAL NOT NULL,
            mapping TEXT NOT NULL DEFAULT '{}'
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS case_files (
            case_id TEXT NOT NULL,
            result_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            added_at REAL NOT NULL
        )"""
    )
    return conn


def create_case(name: str, username: str) -> dict:
    case = {"id": uuid.uuid4().hex[:12], "name": name, "owner": username, "created_at": time.time()}
    with _LOCK, _conn() as conn:
        conn.execute(
            "INSERT INTO cases (id, name, owner, created_at, mapping) VALUES (?,?,?,?,?)",
            (case["id"], case["name"], case["owner"], case["created_at"], "{}"),
        )
        conn.commit()
    return case


def list_cases() -> List[dict]:
    with _conn() as conn:
        rows = conn.execute("SELECT id, name, owner, created_at FROM cases ORDER BY created_at DESC").fetchall()
    return [{"id": r[0], "name": r[1], "owner": r[2], "created_at": r[3]} for r in rows]


def get_case_mapping(case_id: str) -> Dict:
    with _conn() as conn:
        row = conn.execute("SELECT mapping FROM cases WHERE id = ?", (case_id,)).fetchone()
    return json.loads(row[0]) if row else {}


def _save_case_mapping(case_id: str, mapping: Dict) -> None:
    with _LOCK, _conn() as conn:
        conn.execute("UPDATE cases SET mapping = ? WHERE id = ?", (json.dumps(mapping, ensure_ascii=False), case_id))
        conn.commit()


def link_result(case_id: str, result_id: str, filename: str) -> None:
    with _LOCK, _conn() as conn:
        conn.execute(
            "INSERT INTO case_files (case_id, result_id, filename, added_at) VALUES (?,?,?,?)",
            (case_id, result_id, filename, time.time()),
        )
        conn.commit()


def case_files(case_id: str) -> List[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT result_id, filename, added_at FROM case_files WHERE case_id = ? ORDER BY added_at",
            (case_id,),
        ).fetchall()
    return [{"result_id": r[0], "filename": r[1], "added_at": r[2]} for r in rows]


def _two_phase(text: str, changes: List[Tuple[str, str]]) -> str:
    """Безопасные переименования плейсхолдеров (без коллизий при свопах)."""
    for i, (old, _new) in enumerate(changes):
        text = text.replace(old, f"\x00CASE{i}\x00")
    for i, (_old, new) in enumerate(changes):
        text = text.replace(f"\x00CASE{i}\x00", new)
    return text


def _two_phase_bytes(data: bytes, changes: List[Tuple[str, str]]) -> bytes:
    """То же самое, но на уровне байт (для PDF и не-zip входов)."""
    for i, (old, _new) in enumerate(changes):
        data = data.replace(old.encode("utf-8"), f"\x00CASE{i}\x00".encode("utf-8"))
    for i, (_old, new) in enumerate(changes):
        data = data.replace(f"\x00CASE{i}\x00".encode("utf-8"), new.encode("utf-8"))
    return data


def _remap_docx(data: bytes, changes: List[Tuple[str, str]]) -> bytes:
    """
    Переименование плейсхолдеров в документе.
    - DOCX (ZIP): ремэп только xml/rels-частей.
    - PDF / не-zip / пусто: литеральная замена на байтах
      (для PDF это обычно no-op: плейсхолдеры живут в превью, а не в файле).
    Хотфикс B-003: больше нет BadZipFile на пустом/PDF-входе.
    """
    if not changes:
        return data
    if data[:2] == b"PK":
        try:
            zin = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            return _two_phase_bytes(data, changes)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.namelist():
                raw = zin.read(item)
                if item.endswith((".xml", ".rels")):
                    raw = _two_phase(raw.decode("utf-8", errors="ignore"), changes).encode("utf-8")
                zout.writestr(item, raw)
        zin.close()
        return out.getvalue()
    return _two_phase_bytes(data, changes)


def apply_case_mapping(case_id: str, mapping_list: List[dict], docx_bytes: bytes, preview_text: str):
    """
    Сквозной маппинг дела: одинаковые (category, original) получают ОДИН плейсхолдер
    во всех документах дела. Возвращает (mapping_list, docx_bytes, preview_text).
    """
    case_map = get_case_mapping(case_id)  # {category: {original: placeholder}}
    changes: List[Tuple[str, str]] = []

    for e in mapping_list:
        bucket = case_map.setdefault(e["category"], {})
        orig = e["original_value"]
        if orig in bucket:
            new_ph = bucket[orig]
        else:
            prefix = e["placeholder"].strip("[]").rsplit("_", 1)[0]
            new_ph = f"[{prefix}_{len(bucket) + 1}]"
            bucket[orig] = new_ph
        if new_ph != e["placeholder"]:
            changes.append((e["placeholder"], new_ph))
        e["placeholder"] = new_ph
        e["case_shared"] = True

    _save_case_mapping(case_id, case_map)

    docx_bytes = _remap_docx(docx_bytes, changes)
    if preview_text and changes:
        preview_text = _two_phase(preview_text, changes)

    return mapping_list, docx_bytes, preview_text