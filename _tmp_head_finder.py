"""Поиск сущностей в тексте по регулярным выражениям и валидаторам.

Поддерживает категории из categories.py с учётом флагов:
- zero_tolerance: категории с контрольными суммами (INN, OGRN, BIK, ACCOUNT, PASSPORT)
- needs_label: категории, требующие контекстного лейбла (SWIFT, IBAN, TAXID, CONTRACT)

В конце find_spans() выполняется разрешение пересечений:
если спаны пересекаются, оставляем тот, что начался раньше;
при равном начале — более длинный.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Set


@dataclass
class Span:
    """Найденная сущность: позиция, категория, значение."""

    start: int
    end: int
    category: str
    value: str


# --------------------------------------------------------------------------
# Регулярные выражения для категорий
# --------------------------------------------------------------------------

_INN_RE = re.compile(r"\b\d{10}\b|\b\d{12}\b")
_KPP_RE = re.compile(r"\b\d{9}\b")
_OGRN_RE = re.compile(r"\b\d{13}\b|\b\d{15}\b")
_BIK_RE = re.compile(r"\b04\d{7}\b")
_ACCOUNT_RE = re.compile(r"\b\d{20}\b")
_PASSPORT_RE = re.compile(r"\b\d{4}[\s\-]?\d{6}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_TAXID_RE = re.compile(r"\b[A-Z]{2}\d{9}\b")
_SWIFT_RE = re.compile(r"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{4}\d{7}(?:[A-Z0-9]?){0,16}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)")
_URL_RE = re.compile(r"https?://[^\s<>\"{}|\\^`\[\]]+")

# ADDRESS: адреса в различных форматах (включается вручную)
_ADDRESS_RE = re.compile(
    r"(?:г\.\s*[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁа-яё]+)?)"
    r"(?:\s*,\s*(?:улица|ул\.|проспект|пр\.|переулок|пер\.|площадь|пл\.|набережная|наб\.)\s*[А-ЯЁа-яё\-]+(?:\s+[А-ЯЁа-яё\-]+)*)"
    r"(?:\s*,?\s*(?:дом|д\.|строение|стр\.|корпус|к\.|офис|оф\.|помещение|пом\.|квартира|кв\.)\s*\d+[А-Яа-я]?(?:\s*,?\s*(?:строение|стр\.|корпус|к\.)\s*\d+[А-Яа-я]?)?)"
    r"|"
    r"(?:\d{6}\s*,\s*[А-ЯЁа-яё\s]+?(?:область|обл\.|край|республика|респ\.))"
    r"(?:\s*,\s*(?:городской округ|г\.)\s*[А-ЯЁа-яё]+)"
    r"(?:\s*,\s*(?:улица|ул\.|проспект|пр\.|переулок|пер\.|площадь|пл\.|набережная|наб\.)\s*[А-ЯЁа-яё\-]+(?:\s+[А-ЯЁа-яё\-]+)*)"
    r"(?:\s*,?\s*(?:дом|д\.|строение|стр\.|корпус|к\.|офис|оф\.|помещение|пом\.)\s*\d+[А-Яа-я]?(?:\s*,?\s*(?:строение|стр\.|корпус|к\.)\s*\d+[А-Яа-я]?)?)"
)

# AMOUNT: денежные суммы (включается вручную)
_AMOUNT_RE = re.compile(
    r"(?:\d[\d\s]*\d*(?:[.,]\d+)?\s*(?:рублей|руб\.|руб|тысяч|миллионов|копеек|коп\.|коп))"
    r"|"
    r"(?:\d[\d\s]*\d*(?:[.,]\d+)?\s*(?:рублей|руб\.|руб)\s*(?:00\s*коп\.?|00\s*коп)?)",
    re.IGNORECASE,
)

# Лейблы для категорий needs_label
_SWIFT_LABELS_RE = re.compile(r"\bSWIFT[:\s]", re.IGNORECASE)
_IBAN_LABELS_RE = re.compile(r"\bIBAN[:\s]", re.IGNORECASE)
_TAXID_LABELS_RE = re.compile(r"\b(?:TAX\s*ID|Налоговый\s+ID|ИНН\s+нерезидента)[:\s]", re.IGNORECASE)
_CONTRACT_LABELS_RE = re.compile(r"\b(?:договор|контракт|соглашение|№\s*договора)[:\s№]", re.IGNORECASE)


# --------------------------------------------------------------------------
# Валидаторы контрольных сумм
# --------------------------------------------------------------------------

def _validate_inn(value: str) -> bool:
    """Валидация ИНН (10 или 12 цифр)."""
    if len(value) == 10:
        weights = [2, 4, 10, 3, 5, 9, 4, 6, 8]
        checksum = sum(int(d) * w for d, w in zip(value[:9], weights)) % 11 % 10
        return checksum == int(value[9])
    elif len(value) == 12:
        weights1 = [7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
        weights2 = [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
        checksum1 = sum(int(d) * w for d, w in zip(value[:10], weights1)) % 11 % 10
        checksum2 = sum(int(d) * w for d, w in zip(value[:11], weights2)) % 11 % 10
        return checksum1 == int(value[10]) and checksum2 == int(value[11])
    return False


def _validate_ogrn(value: str) -> bool:
    """Валидация ОГРН (13 или 15 цифр)."""
    if len(value) == 13:
        return int(value[:12]) % 11 % 10 == int(value[12])
    elif len(value) == 15:
        return int(value[:14]) % 13 % 10 == int(value[14])
    return False


def _validate_bik(value: str) -> bool:
    """Валидация БИК (9 цифр, начинается с 04)."""
    return len(value) == 9 and value.startswith("04")


def _validate_account(value: str) -> bool:
    """Валидация банковского счёта (20 цифр)."""
    return len(value) == 20


def _validate_passport(value: str) -> bool:
    """Валидация паспорта РФ (4+6 цифр)."""
    digits = value.replace(" ", "").replace("-", "")
    return len(digits) == 10 and digits.isdigit()


# --------------------------------------------------------------------------
# Основная функция поиска
# --------------------------------------------------------------------------

def find_spans(text: str, enabled_categories: Set[str]) -> List[Span]:
    """Находит все сущности в тексте с учётом флагов категорий.

    В конце выполняется разрешение пересечений: если спаны пересекаются,
    оставляем тот, что начался раньше; при равном начале — более длинный.
    """
    spans: List[Span] = []

    # Категории с контрольными суммами
    if "INN" in enabled_categories:
        for match in _INN_RE.finditer(text):
            if _validate_inn(match.group(0)):
                spans.append(Span(match.start(), match.end(), "INN", match.group(0)))

    if "OGRN" in enabled_categories:
        for match in _OGRN_RE.finditer(text):
            if _validate_ogrn(match.group(0)):
                spans.append(Span(match.start(), match.end(), "OGRN", match.group(0)))

    if "BIK" in enabled_categories:
        for match in _BIK_RE.finditer(text):
            if _validate_bik(match.group(0)):
                spans.append(Span(match.start(), match.end(), "BIK", match.group(0)))

    if "ACCOUNT" in enabled_categories:
        for match in _ACCOUNT_RE.finditer(text):
            if _validate_account(match.group(0)):
                spans.append(Span(match.start(), match.end(), "ACCOUNT", match.group(0)))

    if "PASSPORT" in enabled_categories:
        for match in _PASSPORT_RE.finditer(text):
            if _validate_passport(match.group(0)):
                spans.append(Span(match.start(), match.end(), "PASSPORT", match.group(0)))

    # Категории без валидаторов и без требования лейбла
    if "KPP" in enabled_categories:
        for match in _KPP_RE.finditer(text):
            spans.append(Span(match.start(), match.end(), "KPP", match.group(0)))

    if "SSN" in enabled_categories:
        for match in _SSN_RE.finditer(text):
            spans.append(Span(match.start(), match.end(), "SSN", match.group(0)))

    # Категории с требованием лейбла
    if "TAXID" in enabled_categories:
        for match in _TAXID_RE.finditer(text):
            start = max(0, match.start() - 30)
            end = min(len(text), match.end() + 10)
            context = text[start:end]
            if _TAXID_LABELS_RE.search(context):
                spans.append(Span(match.start(), match.end(), "TAXID", match.group(0)))

    if "SWIFT" in enabled_categories:
        for match in _SWIFT_RE.finditer(text):
            start = max(0, match.start() - 30)
            end = min(len(text), match.end() + 10)
            context = text[start:end]
            if _SWIFT_LABELS_RE.search(context):
                spans.append(Span(match.start(), match.end(), "SWIFT", match.group(0)))

    if "IBAN" in enabled_categories:
        for match in _IBAN_RE.finditer(text):
            start = max(0, match.start() - 30)
            end = min(len(text), match.end() + 10)
            context = text[start:end]
            if _IBAN_LABELS_RE.search(context):
                spans.append(Span(match.start(), match.end(), "IBAN", match.group(0)))

    if "CONTRACT" in enabled_categories:
        for match in re.finditer(r"\b№?\s*[A-ZА-ЯЁ0-9\-]+\/?[A-ZА-ЯЁ0-9\-]*\b", text):
            start = max(0, match.start() - 30)
            end = min(len(text), match.end() + 10)
            context = text[start:end]
            if _CONTRACT_LABELS_RE.search(context):
                spans.append(Span(match.start(), match.end(), "CONTRACT", match.group(0)))

    if "EMAIL" in enabled_categories:
        for match in _EMAIL_RE.finditer(text):
            spans.append(Span(match.start(), match.end(), "EMAIL", match.group(0)))

    if "PHONE" in enabled_categories:
        for match in _PHONE_RE.finditer(text):
            spans.append(Span(match.start(), match.end(), "PHONE", match.group(0)))

    if "URL" in enabled_categories:
        for match in _URL_RE.finditer(text):
            spans.append(Span(match.start(), match.end(), "URL", match.group(0)))

    if "ADDRESS" in enabled_categories:
        for match in _ADDRESS_RE.finditer(text):
            spans.append(Span(match.start(), match.end(), "ADDRESS", match.group(0)))

    if "AMOUNT" in enabled_categories:
        for match in _AMOUNT_RE.finditer(text):
            spans.append(Span(match.start(), match.end(), "AMOUNT", match.group(0)))

    # ------------------------------------------------------------------
    # Разрешение пересечений
    # ------------------------------------------------------------------
    if len(spans) > 1:
        # Сортируем: раньше начавшийся — первый; при равном start — более длинный
        spans.sort(key=lambda s: (s.start, -(s.end - s.start)))
        filtered: List[Span] = []
        last_end = -1
        for span in spans:
            if span.start >= last_end:
                filtered.append(span)
                last_end = span.end
        spans = filtered

    return spans
