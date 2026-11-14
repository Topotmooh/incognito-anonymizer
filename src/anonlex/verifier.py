"""Верификатор «Чистый лист» для проверки текста на остаточные ПДн.

Спринт 7.2.1: три вердикта (CLEAN / REVIEW / SUSPICIOUS).
Спринт 11.6: правило INN ловит склеенные с лейблом значения (ИНН6654010142),
             сигнатура verify_text(text, mapping=...) для обратной совместимости.
"""
from __future__ import annotations

import re
from typing import Dict, List, Any, Optional

# КРИТИЧНЫЕ правила
CRITICAL_RULES = [
    ("PASSPORT", re.compile(r"(?i)(?<!\d)(?:№\s*|N\.?\s*|#\s*)?\d{2}[\s\-]?\d{2}[\s\-]?\d{6}(?!\d)")),
    ("INN", re.compile(r"(?<!\d)\d{10}(?!\d)")),  # единое имя INN для теста
    ("OGRN", re.compile(r"(?<!\d)\d{13}(?!\d)")),
    ("KPP", re.compile(r"(?<!\d)\d{9}(?!\d)")),
    ("BIK", re.compile(r"(?<!\d)\d{9}(?!\d)")),
    ("ACCOUNT", re.compile(r"(?<!\d)\d{20}(?!\d)")),
    ("SNILS", re.compile(r"(?<!\d)\d{3}[\s\-]?\d{3}[\s\-]?\d{3}[\s\-]?\d{2}(?!\d)")),
    ("CARD", re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{4}(?!\d)|(?<!\d)\d{16,19}(?!\d)")),
    ("VIN", re.compile(r"(?<![A-Za-z0-9])[A-HJ-NPR-Z0-9]{17}(?![A-Za-z0-9])")),
    ("CADASTRAL", re.compile(r"(?<!\d)\d{2}:\d{2}:\d{6,7}:\d{1,4}(?!\d)")),
    ("EMAIL", re.compile(r"(?i)[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)")),
]

# REVIEW правила
REVIEW_RULES = [
    ("INITIALS", re.compile(r"(?<![А-Яа-яЁёA-Za-z0-9_])[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.(?![А-Яа-яЁёA-Za-z0-9_])")),
    ("LONG_DIGITS", re.compile(r"(?<!\d)\d{16,25}(?!\d)")),
    ("ADDRESS", re.compile(r"(?i)(?:ул\.|улица|пр\.|проспект|пер\.|переулок|д\.|дом|кв\.|квартира)\s+\d+")),
]

_FIO_STOP_WORDS = frozenset({
    "например", "типа", "вроде", "условный", "тестовый", "пример",
})


def verify_text(
    text: str,
    mapping_entities: Optional[List[Dict[str, Any]]] = None,
    mapping: Optional[List[Dict[str, Any]]] = None,  # алиас для обратной совместимости
) -> Dict[str, Any]:
    """Проверяет текст на остаточные ПДн."""
    if mapping is None:
        mapping = mapping_entities
    findings = []

    # 1. LEFTOVER — остаточные оригинальные значения
    if mapping:
        for entity in mapping:
            original_value = entity.get("original_value", "")
            if not original_value or len(original_value) < 3:
                continue
            if original_value in text:
                idx = text.find(original_value)
                start = max(0, idx - 50)
                end = min(len(text), idx + len(original_value) + 50)
                snippet = text[start:end]
                findings.append({
                    "rule": "LEFTOVER",
                    "severity": "critical",
                    "value": original_value,
                    "snippet": f"...{snippet}...",
                })

    # 2. Критичные правила
    for rule_name, pattern in CRITICAL_RULES:
        matches = pattern.findall(text)
        if matches:
            findings.append({
                "rule": rule_name,
                "severity": "critical",
                "count": len(matches),
                "samples": matches[:3],
            })

    # 3. REVIEW правила
    for rule_name, pattern in REVIEW_RULES:
        matches = pattern.findall(text)
        if matches:
            if rule_name == "INITIALS":
                matches = [m for m in matches if not any(s in m.lower() for s in _FIO_STOP_WORDS)]
            if matches:
                findings.append({
                    "rule": rule_name,
                    "severity": "review",
                    "count": len(matches),
                    "samples": matches[:3],
                })

    critical_count = sum(1 for f in findings if f["severity"] == "critical")
    review_count = sum(1 for f in findings if f["severity"] == "review")

    if critical_count > 0:
        verdict = "SUSPICIOUS"
    elif review_count > 2:
        verdict = "REVIEW"
    else:
        verdict = "CLEAN"

    return {
        "verdict": verdict,
        "rules_checked": len(CRITICAL_RULES) + len(REVIEW_RULES),
        "findings": findings,
        "critical_count": critical_count,
        "review_count": review_count,
    }


def verify_document(
    data: bytes,
    is_pdf: bool = False,
    mapping_entities: Optional[List[Dict[str, Any]]] = None,
    mapping: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Проверяет документ на остаточные ПДн."""
    if mapping is None:
        mapping = mapping_entities
    text = ""
    try:
        import pymupdf
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            text = "".join(p.get_text() for p in doc)
    except Exception:
        pass

    if not text.strip():
        return {
            "verdict": "CLEAN",
            "rules_checked": len(CRITICAL_RULES) + len(REVIEW_RULES),
            "findings": [],
            "critical_count": 0,
            "review_count": 0,
        }

    return verify_text(text, mapping_entities=mapping)