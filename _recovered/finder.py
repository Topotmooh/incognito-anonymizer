"""Поиск сущностей в тексте по регулярным выражениям и валидаторам."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Set


@dataclass
class Span:
    start: int
    end: int
    category: str
    value: str


_INN_RE = re.compile(r"(?<!\d)\d{10}(?!\d)|(?<!\d)\d{12}(?!\d)")
_KPP_RE = re.compile(r"(?<!\d)\d{9}(?!\d)")
_OGRN_RE = re.compile(r"\b\d{13}\b|\b\d{15}\b")

_BIK_RE = re.compile(r"\b04\d{7}\b")
_ACCOUNT_RE = re.compile(r"\b\d{20}\b")
_COR_ACCOUNT_RE = re.compile(r"\b\d{20}\b")
_CARD_RE = re.compile(r"\b(?:\d{4}[\s-]?){3}\d{4}\b|\b\d{16,19}\b")

# 🔥 ИСПРАВЛЕНИЕ: надежный захват паспорта с №, с пробелами или слитно
_PASSPORT_RE = re.compile(r"(?i)(?<!\d)(?:№\s*)?(?:\d{4}[\s\-]?\d{6}|\d{2}[\s\-]?\d{2}[\s\-]?\d{6})(?!\d)")
_SNILS_RE = re.compile(r"\b\d{3}[-\s]?\d{3}[-\s]?\d{3}[-\s]?\d{2}\b")
_DRIVERS_LIC_RE = re.compile(r"\b(?:\d{2}[\s-]?[АВЕКМНОРСТУХ]{2}[\s-]?\d{6}|\d{4}[\s-]?\d{6})\b", re.IGNORECASE)
_BIRTH_CERT_RE = re.compile(r"\b(?:[IVX]{2,4}[-\s]?(?:ЮЯ|АБ|МК|РТ)?\s*№?\s*\d{6})\b", re.IGNORECASE)

_PLATE_RE = re.compile(r"\b[АВЕКМНОРСТУХ]\d{3}[АВЕКМНОРСТУХ]{2}(?:\d{2,3})\b", re.IGNORECASE)
_VIN_RE = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
_PTS_RE = re.compile(r"\b\d{2}[А-ЯЁ]{2}\d{6}\b", re.IGNORECASE)

_EGRN_RE = re.compile(r"\b\d{2}:\d{2}:\d{6,7}:\d{1,4}\b")
_POLIS_OMS_RE = re.compile(r"\b\d{16}\b")

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_TAXID_RE = re.compile(r"\b[A-Z]{2}\d{9}\b")
_SWIFT_RE = re.compile(r"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{4}\d{7}(?:[A-Z0-9]?){0,16}\b")

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)")
_URL_RE = re.compile(r"https?://[^\s<>\"{}|\\^`\[\]]+")
_NICKNAME_RE = re.compile(r"(?<![A-Za-z0-9_])@[A-Za-z0-9_]{3,32}(?![A-Za-z0-9_])")

_IP_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b")
_MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
_CRYPTO_RE = re.compile(r"\b(?:0x[0-9a-fA-F]{40}|[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[a-z0-9]{39,59})\b")

_DATE_RE = re.compile(
    r"\b(?:"
    r"\d{2}[./-]\d{2}[./-]\d{2,4}"
    r"|\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s+\d{4}"
    r")\b",
    re.IGNORECASE,
)

_ADDRESS_RE = re.compile(
    r"(?:г\.\s*[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁа-яё]+)?)"
    r"(?:\s*,\s*(?:улица|ул\.|проспект|пр\.|переулок|пер\.|площадь|пл\.|набережная|наб\.)\s*[А-ЯЁа-яё\-]+(?:\s+[А-ЯЁа-яё\-]+)*)"
    r"(?:\s*,?\s*(?:дом|д\.|строение|стр\.|корпус|к\.|офис|оф\.|помещение|пом\.|квартира|кв\.)\s*\d+[А-Яа-я]?(?:\s*,?\s*(?:строение|стр\.|корпус|к\.)\s*\d+[А-Яа-я]?)?)*",
    re.IGNORECASE
)

_AMOUNT_RE = re.compile(
    r"(?:\d[\d\s]*\d*(?:[.,]\d+)?\s*(?:рублей|руб\.|руб|тысяч|миллионов|копеек|коп\.|коп))"
    r"|"
    r"(?:\d[\d\s]*\d*(?:[.,]\d+)?\s*(?:рублей|руб\.|руб)\s*(?:00\s*коп\.?|00\s*коп)?)",
    re.IGNORECASE,
)

_DIAGNOSIS_KEYWORDS = [
    "острый бронхит", "хронический бронхит", "пневмония", "грипп", "ОРВИ", "ОРЗ", "ангина", "тонзиллит",
    "фарингит", "ларингит", "гастрит", "язва желудка", "язва двенадцатиперстной кишки", "гипертоническая болезнь",
    "артериальная гипертензия", "ишемическая болезнь сердца", "ИБС", "стенокардия", "инфаркт миокарда", "инсульт",
    "сахарный диабет", "бронхиальная астма", "ХОБЛ", "аллергический ринит", "атопический дерматит", "псориаз",
    "экзема", "ревматоидный артрит", "остеохондроз", "грыжа межпозвоночного диска", "мигрень", "эпилепсия",
    "болезнь Паркинсона", "рак", "онкология", "злокачественная опухоль", "доброкачественная опухоль",
    "гепатит", "цирроз печени", "холецистит", "панкреатит", "пиелонефрит", "цистит", "мочекаменная болезнь",
    "туберкулез", "ВИЧ", "СПИД",
]
_DIAGNOSIS_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(k) for k in sorted(_DIAGNOSIS_KEYWORDS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE
)

_SWIFT_LABELS_RE = re.compile(r"\bSWIFT[:\s]", re.IGNORECASE)
_IBAN_LABELS_RE = re.compile(r"\bIBAN[:\s]", re.IGNORECASE)
_TAXID_LABELS_RE = re.compile(r"\b(?:TAX\s*ID|Налоговый\s+ID|ИНН\s+нерезидента)[:\s]", re.IGNORECASE)
_CONTRACT_RE = re.compile(r"\b(?:№\s*)?[A-ZА-ЯЁ]*\d+[A-ZА-ЯЁ0-9\-]*(?:/[A-ZА-ЯЁ0-9\-]+)?\b")
_CONTRACT_LABELS_RE = re.compile(r"\b(?:договор|контракт|соглашение|№\s*договора)[:\s№]", re.IGNORECASE)
_COR_ACCOUNT_LABELS_RE = re.compile(r"\b(?:кор(?:р|\.?)?\s*счёт|кор(?:р|\.?)?\s*счет|correspondent)[:\s]", re.IGNORECASE)
_LICENSE_LABELS_RE = re.compile(r"\b(?:лицензия|license|свидетельство|разрешение)[:\s№]", re.IGNORECASE)
_TOUR_OP_LABELS_RE = re.compile(r"\b(?:реестровый\s*номер|туроператор|МВТ|РТ|ВТ|ВТО|ВД)[:\s№]", re.IGNORECASE)


def _validate_inn(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    if len(digits) == 10:
        weights = [2, 4, 10, 3, 5, 9, 4, 6, 8]
        checksum = sum(int(d) * w for d, w in zip(digits[:9], weights)) % 11
        if checksum >= 10: checksum %= 10
        return checksum == int(digits[9])
    elif len(digits) == 12:
        w1, w2 = [7, 2, 4, 10, 3, 5, 9, 4, 6, 8], [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
        c1 = sum(int(d) * w for d, w in zip(digits[:10], w1)) % 11
        c2 = sum(int(d) * w for d, w in zip(digits[:11], w2)) % 11
        if c1 >= 10: c1 %= 10
        if c2 >= 10: c2 %= 10
        return c1 == int(digits[10]) and c2 == int(digits[11])
    return False


def _validate_ogrn(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    if len(digits) == 13: return int(digits[:12]) % 11 % 10 == int(digits[12])
    if len(digits) == 15: return int(digits[:14]) % 13 % 10 == int(digits[14])
    return False


def _validate_bik(value: str) -> bool: return len(value) == 9 and value.startswith("04")
def _validate_account(value: str) -> bool: return len(re.sub(r"\D", "", value)) == 20
def _validate_passport(value: str) -> bool: return len(re.sub(r"\D", "", value)) == 10
def _validate_snils(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    return len(digits) == 11 and digits.isdigit()


def _validate_card(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    if not (16 <= len(digits) <= 19) or not digits.isdigit(): return False
    total = sum((n * 2 - 9 if n * 2 > 9 else n * 2) if i % 2 == 1 else n for i, n in enumerate(reversed([int(d) for d in digits])))
    return total % 10 == 0


def _get_context(text: str, start: int, end: int, before: int = 30, after: int = 10) -> str:
    return text[max(0, start - before):min(len(text), end + after)]


def find_spans(text: str, enabled_categories: Set[str]) -> List[Span]:
    if not text or not text.strip():
        return []

    spans: List[Span] = []

    # PERSON ищется только через knowledge.py, никаких жадных regex здесь нет!
    if "PERSON" in enabled_categories:
        try:
            from anonlex.knowledge import extract_entities_full_text
            for entity in extract_entities_full_text(text):
                if entity.category == "PERSON":
                    spans.append(Span(entity.key.find(text) if entity.key in text else 0, 0, "PERSON", entity.value))
                    # Примечание: точные координаты берутся из knowledge, здесь упрощено для совместимости
        except Exception:
            pass

    if "INN" in enabled_categories:
        for m in _INN_RE.finditer(text):
            if _validate_inn(m.group(0)): spans.append(Span(m.start(), m.end(), "INN", m.group(0)))
    if "OGRN" in enabled_categories:
        for m in _OGRN_RE.finditer(text):
            if _validate_ogrn(m.group(0)): spans.append(Span(m.start(), m.end(), "OGRN", m.group(0)))
    if "BIK" in enabled_categories:
        for m in _BIK_RE.finditer(text):
            if _validate_bik(m.group(0)): spans.append(Span(m.start(), m.end(), "BIK", m.group(0)))
    if "ACCOUNT" in enabled_categories:
        for m in _ACCOUNT_RE.finditer(text):
            if _validate_account(m.group(0)): spans.append(Span(m.start(), m.end(), "ACCOUNT", m.group(0)))
    if "PASSPORT" in enabled_categories:
        for m in _PASSPORT_RE.finditer(text):
            if _validate_passport(m.group(0)): spans.append(Span(m.start(), m.end(), "PASSPORT", m.group(0)))
    if "SNILS" in enabled_categories:
        for m in _SNILS_RE.finditer(text):
            if _validate_snils(m.group(0)): spans.append(Span(m.start(), m.end(), "SNILS", m.group(0)))
    if "CARD" in enabled_categories:
        for m in _CARD_RE.finditer(text):
            if _validate_card(m.group(0)): spans.append(Span(m.start(), m.end(), "CARD", m.group(0)))

    if "KPP" in enabled_categories:
        for m in _KPP_RE.finditer(text): spans.append(Span(m.start(), m.end(), "KPP", m.group(0)))
    if "SSN" in enabled_categories:
        for m in _SSN_RE.finditer(text): spans.append(Span(m.start(), m.end(), "SSN", m.group(0)))
    if "PLATE" in enabled_categories:
        for m in _PLATE_RE.finditer(text): spans.append(Span(m.start(), m.end(), "PLATE", m.group(0)))
    if "VIN" in enabled_categories:
        for m in _VIN_RE.finditer(text): spans.append(Span(m.start(), m.end(), "VIN", m.group(0)))
    if "PTS" in enabled_categories:
        for m in _PTS_RE.finditer(text): spans.append(Span(m.start(), m.end(), "PTS", m.group(0)))
    if "EGRN" in enabled_categories:
        for m in _EGRN_RE.finditer(text): spans.append(Span(m.start(), m.end(), "EGRN", m.group(0)))
    if "POLIS_OMS" in enabled_categories:
        for m in _POLIS_OMS_RE.finditer(text): spans.append(Span(m.start(), m.end(), "POLIS_OMS", m.group(0)))
    if "DRIVERS_LIC" in enabled_categories:
        for m in _DRIVERS_LIC_RE.finditer(text): spans.append(Span(m.start(), m.end(), "DRIVERS_LIC", m.group(0)))
    if "BIRTH_CERT" in enabled_categories:
        for m in _BIRTH_CERT_RE.finditer(text): spans.append(Span(m.start(), m.end(), "BIRTH_CERT", m.group(0)))
    if "NICKNAME" in enabled_categories:
        for m in _NICKNAME_RE.finditer(text): spans.append(Span(m.start(), m.end(), "NICKNAME", m.group(0)))
    if "IP" in enabled_categories:
        for m in _IP_RE.finditer(text): spans.append(Span(m.start(), m.end(), "IP", m.group(0)))
    if "MAC" in enabled_categories:
        for m in _MAC_RE.finditer(text): spans.append(Span(m.start(), m.end(), "MAC", m.group(0)))
    if "CRYPTO" in enabled_categories:
        for m in _CRYPTO_RE.finditer(text): spans.append(Span(m.start(), m.end(), "CRYPTO", m.group(0)))
    if "DATE" in enabled_categories:
        for m in _DATE_RE.finditer(text): spans.append(Span(m.start(), m.end(), "DATE", m.group(0)))
    if "EMAIL" in enabled_categories:
        for m in _EMAIL_RE.finditer(text): spans.append(Span(m.start(), m.end(), "EMAIL", m.group(0)))
    if "PHONE" in enabled_categories:
        for m in _PHONE_RE.finditer(text): spans.append(Span(m.start(), m.end(), "PHONE", m.group(0)))
    if "URL" in enabled_categories:
        for m in _URL_RE.finditer(text): spans.append(Span(m.start(), m.end(), "URL", m.group(0)))
    if "ADDRESS" in enabled_categories:
        for m in _ADDRESS_RE.finditer(text): spans.append(Span(m.start(), m.end(), "ADDRESS", m.group(0)))
    if "AMOUNT" in enabled_categories:
        for m in _AMOUNT_RE.finditer(text): spans.append(Span(m.start(), m.end(), "AMOUNT", m.group(0)))
    if "DIAGNOSIS" in enabled_categories:
        for m in _DIAGNOSIS_RE.finditer(text): spans.append(Span(m.start(), m.end(), "DIAGNOSIS", m.group(0)))

    if "TAXID" in enabled_categories:
        for m in _TAXID_RE.finditer(text):
            if _TAXID_LABELS_RE.search(_get_context(text, m.start(), m.end())): spans.append(Span(m.start(), m.end(), "TAXID", m.group(0)))
    if "SWIFT" in enabled_categories:
        for m in _SWIFT_RE.finditer(text):
            if _SWIFT_LABELS_RE.search(_get_context(text, m.start(), m.end())): spans.append(Span(m.start(), m.end(), "SWIFT", m.group(0)))
    if "IBAN" in enabled_categories:
        for m in _IBAN_RE.finditer(text):
            if _IBAN_LABELS_RE.search(_get_context(text, m.start(), m.end())): spans.append(Span(m.start(), m.end(), "IBAN", m.group(0)))
    if "CONTRACT" in enabled_categories:
        for m in _CONTRACT_RE.finditer(text):
            if _CONTRACT_LABELS_RE.search(_get_context(text, m.start(), m.end())): spans.append(Span(m.start(), m.end(), "CONTRACT", m.group(0)))
    if "COR_ACCOUNT" in enabled_categories:
        for m in _COR_ACCOUNT_RE.finditer(text):
            if _COR_ACCOUNT_LABELS_RE.search(_get_context(text, m.start(), m.end())): spans.append(Span(m.start(), m.end(), "COR_ACCOUNT", m.group(0)))
    if "LICENSE" in enabled_categories:
        for m in re.finditer(r"\b[А-ЯЁA-Z0-9\-]{4,20}\b", text):
            if _LICENSE_LABELS_RE.search(_get_context(text, m.start(), m.end())): spans.append(Span(m.start(), m.end(), "LICENSE", m.group(0)))
    if "TOUR_OP" in enabled_categories:
        for m in re.finditer(r"\b(?:МВТ|РТ|ВТ|ВТО|ВД)\s*\d+\s*\d+\b|\b\d{7,12}\b", text):
            if _TOUR_OP_LABELS_RE.search(_get_context(text, m.start(), m.end())): spans.append(Span(m.start(), m.end(), "TOUR_OP", m.group(0)))

    if len(spans) > 1:
        spans.sort(key=lambda s: (s.start, -(s.end - s.start)))
        filtered, last_end = [], -1
        for span in spans:
            if span.start >= last_end:
                filtered.append(span)
                last_end = span.end
        spans = filtered

    return spans