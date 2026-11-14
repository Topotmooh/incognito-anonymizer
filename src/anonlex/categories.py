"""Каталог категорий сущностей AnonLex.

Спринт 11.8: реестр расширен до 37 категорий.
10 категорий зарегистрированы поверх уже существующих детекторов finder.py
(CARD, VIN, PTS, EGRN, COR_ACCOUNT, LICENSE, NICKNAME, IP, MAC, DATE),
3 получили новые детекторы с лейбл-гейтом (DRIVERS_LIC, CRYPTO, TOUR_OP).
Все новые категории default_on=False — дефолтный профиль остаётся из 12.

Единый источник правды о категориях: лейблы RU/EN, префиксы плейсхолдеров,
приоритеты пересечений, флаги включения и нулевой терпимости.
Модуль не зависит от UI, транспорта и хранилища.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Dict, Set, Tuple


class Priority(IntEnum):
    """Приоритет категории при разрешении пересечений сущностей."""

    TEXTUAL = 10    # эвристики: PERSON, COMPANY, ADDRESS
    LABELED = 20    # требуют контекстного лейбла: SWIFT, IBAN, TAXID, CONTRACT
    CHECKSUM = 30   # строгие контрольные суммы: INN, BIK, IBAN...
    MANUAL = 40     # добавлено пользователем вручную — выше всех


@dataclass(frozen=True)
class Category:
    """Описание категории сущности."""

    code: str
    label_ru: str
    label_en: str
    placeholder_prefix: str
    default_on: bool
    priority: Priority
    zero_tolerance: bool = False    # пропуск недопустим (Recall = 100%)
    needs_label: bool = False       # срабатывает только рядом с лейблом


CATALOG: Tuple[Category, ...] = (
    # --- Люди и организации ---
    Category("PERSON", "ФИО", "Person name", "ФИО", True, Priority.TEXTUAL),
    Category("COMPANY", "Организация", "Company", "КОМПАНИЯ", True, Priority.TEXTUAL),
    # --- Государственные идентификаторы ---
    Category("INN", "ИНН", "Taxpayer ID", "ИНН", True, Priority.CHECKSUM, zero_tolerance=True),
    Category("KPP", "КПП", "KPP", "КПП", True, Priority.CHECKSUM),
    Category("OGRN", "ОГРН", "OGRN", "ОГРН", True, Priority.CHECKSUM, zero_tolerance=True),
    Category("BIK", "БИК", "BIC", "БИК", True, Priority.CHECKSUM, zero_tolerance=True),
    Category("ACCOUNT", "Банковский счёт", "Bank account", "СЧЁТ", True, Priority.CHECKSUM, zero_tolerance=True),
    Category("PASSPORT", "Паспорт РФ", "RF passport", "ПАСПОРТ", True, Priority.CHECKSUM, zero_tolerance=True),
    Category("SSN", "SSN", "SSN", "SSN", False, Priority.CHECKSUM, zero_tolerance=True),
    Category("TAXID", "Tax ID", "Tax ID", "TAXID", False, Priority.LABELED, needs_label=True),
    # --- Банковские реквизиты ---
    Category("SWIFT", "SWIFT", "SWIFT", "SWIFT", True, Priority.LABELED, needs_label=True),
    Category("IBAN", "IBAN", "IBAN", "IBAN", True, Priority.LABELED, needs_label=True, zero_tolerance=True),
    Category("COR_ACCOUNT", "Корр. счёт", "Correspondent account", "КОРСЧЁТ", False, Priority.LABELED, needs_label=True, zero_tolerance=True),
    Category("CARD", "Номер карты", "Card number", "КАРТА", False, Priority.CHECKSUM, zero_tolerance=True),
    # --- Контакты ---
    Category("EMAIL", "E-mail", "Email", "EMAIL", True, Priority.CHECKSUM),
    Category("PHONE", "Телефон", "Phone", "ТЕЛ", True, Priority.TEXTUAL),
    Category("URL", "URL", "URL", "URL", False, Priority.TEXTUAL),
    Category("NICKNAME", "Никнейм", "Nickname", "НИК", False, Priority.TEXTUAL),
    # --- Адреса и суммы ---
    Category("ADDRESS", "Адрес", "Address", "АДРЕС", False, Priority.TEXTUAL),
    Category("CONTRACT", "Номер договора", "Contract No.", "ДОГОВОР", False, Priority.LABELED, needs_label=True),
    Category("AMOUNT", "Денежная сумма", "Amount", "СУММА", False, Priority.LABELED, needs_label=True),
    Category("DATE", "Дата", "Date", "ДАТА", False, Priority.TEXTUAL),
    # --- Социальные и медицинские ---
    Category("SNILS", "СНИЛС", "SNILS", "СНИЛС", False, Priority.CHECKSUM, zero_tolerance=True),
    Category("POLIS_OMS", "Полис ОМС", "OMS polis", "ПОЛИС", False, Priority.TEXTUAL),
    Category("DIAGNOSIS", "Диагноз", "Diagnosis", "ДИАГНОЗ", False, Priority.TEXTUAL),
    Category("BIOMETRIC", "Биометрия", "Biometric", "БИОМЕТРИЯ", False, Priority.CHECKSUM, zero_tolerance=True),
    Category("BIRTH_CERT", "Свидет. о рожд.", "Birth cert", "СВИДЕТ", False, Priority.TEXTUAL),
    # --- Транспорт и документы ---
    Category("DRIVERS_LIC", "Вод. удостоверение", "Driver license", "ВОДУД", False, Priority.LABELED, needs_label=True),
    Category("PLATE", "Номер авто", "Plate", "АВТО", False, Priority.TEXTUAL),
    Category("VIN", "VIN", "VIN", "VIN", False, Priority.TEXTUAL),
    Category("PTS", "ПТС/СТС", "Vehicle title", "ПТС", False, Priority.TEXTUAL),
    Category("LICENSE", "Номер лицензии", "License number", "ЛИЦЕНЗ", False, Priority.LABELED, needs_label=True),
    Category("TOUR_OP", "Реестр туроператоров", "Tour operator reg.", "ТУРОП", False, Priority.LABELED, needs_label=True),
    # --- Недвижимость ---
    Category("EGRN", "Кадастровый номер", "Cadastral number", "ЕГРН", False, Priority.TEXTUAL),
    # --- Сетевые и прочие ---
    Category("IP", "IP-адрес", "IP address", "IP", False, Priority.TEXTUAL),
    Category("MAC", "MAC-адрес", "MAC address", "MAC", False, Priority.TEXTUAL),
    Category("CRYPTO", "Криптокошелёк", "Crypto wallet", "КРИПТО", False, Priority.LABELED, needs_label=True),
)


def by_code(code: str) -> Category:
    """Возвращает категорию по коду.

    Raises:
        KeyError: если код отсутствует в каталоге.
    """
    index: Dict[str, Category] = {c.code: c for c in CATALOG}
    return index[code]


def default_enabled() -> Tuple[Category, ...]:
    """Категории, включённые по умолчанию."""
    return tuple(c for c in CATALOG if c.default_on)


def default_enabled_codes() -> Set[str]:
    """Коды категорий по умолчанию — удобно движкам (DOCX/PDF/XLSX)."""
    return {c.code for c in CATALOG if c.default_on}


# --------------------------------------------------------------------------
# Цветовая схема категорий (спринт 6, FR-23; спринт 11.8: новые коды)
# --------------------------------------------------------------------------

CATEGORY_COLORS: Dict[str, str] = {
    "INN": "#dc2626",        # красный (критично)
    "OGRN": "#dc2626",
    "BIK": "#dc2626",
    "ACCOUNT": "#dc2626",
    "COR_ACCOUNT": "#dc2626",
    "PASSPORT": "#dc2626",
    "CARD": "#dc2626",
    "SNILS": "#dc2626",
    "KPP": "#ea580c",        # оранжевый
    "PERSON": "#2563eb",     # синий (люди)
    "COMPANY": "#16a34a",    # зелёный (организации)
    "EMAIL": "#9333ea",      # фиолетовый
    "PHONE": "#ea580c",      # оранжевый
    "URL": "#64748b",        # серый
    "ADDRESS": "#0891b2",    # бирюзовый
    "AMOUNT": "#ca8a04",     # жёлтый
    "CONTRACT": "#7c3aed",   # фиолетовый
    "SWIFT": "#059669",      # изумрудный
    "IBAN": "#059669",
    "TAXID": "#059669",
    "SSN": "#059669",
    "PLATE": "#4f46e5",
    "VIN": "#4f46e5",
    "PTS": "#4f46e5",
    "DRIVERS_LIC": "#4f46e5",
    "POLIS_OMS": "#db2777",
    "DIAGNOSIS": "#db2777",
    "BIOMETRIC": "#db2777",
    "BIRTH_CERT": "#db2777",
    "LICENSE": "#a16207",
    "TOUR_OP": "#a16207",
    "DATE": "#a16207",
    "IP": "#475569",
    "MAC": "#475569",
    "CRYPTO": "#475569",
    "NICKNAME": "#64748b",
    "EGRN": "#0891b2",
    "DEFAULT": "#64748b",    # серый по умолчанию
}


def get_color(category: str) -> str:
    """Возвращает цвет категории (или DEFAULT, если категория неизвестна)."""
    return CATEGORY_COLORS.get(category, CATEGORY_COLORS["DEFAULT"])