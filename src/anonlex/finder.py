"""Поиск сущностей в virtualText по правилам (спринт 3a).

Структурные категории (контрольные суммы и форматы) и лейбл-зависимые
(SWIFT, IBAN, TAXID, KPP, PASSPORT, CONTRACT, AMOUNT). Текстовые категории
(PERSON, COMPANY, ADDRESS) появятся в спринте 3b через knowledge.py.

Защита от ложных срабатываний:
- контекстный лейбл в окне LABEL_WINDOW для категорий из _LABELS (ADR-010);
- контрольные суммы и структурные валидаторы из спринта 1;
- цифровые границы (?<!\\d)/(?!\\d) у PHONE: телефон не может быть
  подстрокой более длинного числа (IBAN, счёт).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterable, List

from anonlex.validators import (
    validate_account,
    validate_bik,
    validate_iban,
    validate_inn,
    validate_kpp,
    validate_ogrn,
    validate_passport_rf,
    validate_swift,
)

LABEL_WINDOW = 24

_LABELS = {
    "SWIFT": ("SWIFT", "BIC"),
    "IBAN": ("IBAN", "ИБАН"),
    "TAXID": ("TAX ID", "TIN", "EIN"),
    "KPP": ("КПП", "KPP"),
    "PASSPORT": ("ПАСПОРТ", "PASSPORT", "СЕРИЯ"),
    "CONTRACT": ("ДОГОВОР", "CONTRACT", "№"),
    "AMOUNT": ("РУБ", "RUB", "₽", "СУММА", "TOTAL"),
}

_PATTERNS = {
    "INN": re.compile(r"(?<!\d)(?:\d{12}|\d{10})(?!\d)"),
    "OGRN": re.compile(r"(?<!\d)(?:\d{15}|\d{13})(?!\d)"),
    "BIK": re.compile(r"(?<!\d)04\d{7}(?!\d)"),
    "KPP": re.compile(r"(?<!\d)\d{9}(?!\d)"),
    "ACCOUNT": re.compile(r"(?<!\d)\d{20}(?!\d)"),
    "PASSPORT": re.compile(r"(?<!\d)\d{2}\s?\d{2}\s?\d{6}(?!\d)"),
    "IBAN": re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),
    "SWIFT": re.compile(r"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b"),
    "EMAIL": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "PHONE": re.compile(
        r"(?<!\d)(?:\+7|8)[\s(.-]?\d{3}[\s).-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\d)"
    ),
    "URL": re.compile(r"https?://[^\s<>\"']+"),
}

_VALIDATORS: dict[str, Callable[[str], bool]] = {
    "INN": validate_inn,
    "OGRN": validate_ogrn,
    "BIK": validate_bik,
    "KPP": validate_kpp,
    "ACCOUNT": validate_account,
    "PASSPORT": validate_passport_rf,
    "IBAN": validate_iban,
    "SWIFT": validate_swift,
}


@dataclass(frozen=True)
class Span:
    """Найденная сущность: интервал [start, end) в virtualText."""

    start: int
    end: int
    category: str
    value: str


def _has_label(text: str, start: int, category: str) -> bool:
    """Проверяет наличие контекстного лейбла перед кандидатом.

    Категории без записи в _LABELS считаются безлейбельными
    и проходят всегда (их защищают валидаторы и границы).
    """
    labels = _LABELS.get(category, ())
    if not labels:
        return True
    window = text[max(0, start - LABEL_WINDOW):start].upper()
    return any(label in window for label in labels)


def find_spans(text: str, enabled: Iterable[str]) -> List[Span]:
    """Ищет сущности включённых категорий и разрешает пересечения.

    Правило пересечений: раньше начавшийся выигрывает; при равном начале —
    более длинный. Оставленные спаны не пересекаются.
    """
    enabled_set = set(enabled)
    candidates: List[Span] = []

    for category in sorted(enabled_set & set(_PATTERNS)):
        for match in _PATTERNS[category].finditer(text):
            value = match.group(0)
            if not _has_label(text, match.start(), category):
                continue
            validator = _VALIDATORS.get(category)
            if validator is not None and not validator(value.replace(" ", "")):
                continue
            candidates.append(Span(match.start(), match.end(), category, value))

    candidates.sort(key=lambda s: (s.start, -(s.end - s.start)))
    kept: List[Span] = []
    last_end = -1
    for span in candidates:
        if span.start >= last_end:
            kept.append(span)
            last_end = span.end
    return kept