"""Категории сущностей для анонимизации."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, FrozenSet, Set, List, Tuple

class Priority(Enum):
    HIGH = 1
    NORMAL = 2
    LOW = 3

@dataclass(frozen=True)
class Category:
    code: str
    name: str
    placeholder_prefix: str
    color: str
    zero_tolerance: bool = False
    needs_label: bool = False
    priority: Priority = Priority.NORMAL

_CATEGORIES: Dict[str, Category] = {
    "PERSON": Category("PERSON", "Персональные данные (ФИО)", "ФИО", "#2563eb"),
    "COMPANY": Category("COMPANY", "Организации", "ОРГ", "#059669"),
    "INN": Category("INN", "ИНН", "ИНН", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "OGRN": Category("OGRN", "ОГРН", "ОГРН", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "KPP": Category("KPP", "КПП", "КПП", "#ea580c"),
    "BIK": Category("BIK", "БИК", "БИК", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "ACCOUNT": Category("ACCOUNT", "Расчетный счет", "СЧЕТ", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "PASSPORT": Category("PASSPORT", "Паспорт", "ПАСПОРТ", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "SNILS": Category("SNILS", "СНИЛС", "СНИЛС", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "PHONE": Category("PHONE", "Телефон", "ТЕЛ", "#d97706"),
    "EMAIL": Category("EMAIL", "Email", "EMAIL", "#d97706"),
    "ADDRESS": Category("ADDRESS", "Адрес", "АДРЕС", "#7c3aed"),
    "CONTRACT": Category("CONTRACT", "Номер договора", "ДОГОВОР", "#0891b2"),
    "AMOUNT": Category("AMOUNT", "Сумма", "СУММА", "#4f46e5"),
    "DATE": Category("DATE", "Дата", "ДАТА", "#be185d"),
    "IBAN": Category("IBAN", "IBAN", "IBAN", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "SWIFT": Category("SWIFT", "SWIFT", "SWIFT", "#ea580c", needs_label=True),
    "CARD": Category("CARD", "Номер карты", "КАРТА", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "SSN": Category("SSN", "SSN", "SSN", "#dc2626", zero_tolerance=True, priority=Priority.HIGH),
    "PLATE": Category("PLATE", "Номер авто", "АВТО", "#475569"),
    "VIN": Category("VIN", "VIN", "VIN", "#475569"),
}

# Экспортируем как CATALOG для тестов
CATALOG: Tuple[Category, ...] = tuple(_CATEGORIES.values())

_PRIORITY_LIST: List[str] = [
    "PASSPORT", "SNILS", "INN", "OGRN", "BIK", "ACCOUNT", "IBAN", "CARD", "SSN",
    "EMAIL", "PHONE", "SWIFT", "PERSON", "COMPANY", "KPP", "ADDRESS", "CONTRACT", 
    "AMOUNT", "DATE", "PLATE", "VIN"
]

def by_code(code: str) -> Category:
    if code not in _CATEGORIES:
        return Category(code, code, code.upper()[:10], "#64748b")
    return _CATEGORIES[code]

def default_enabled() -> Set[str]:
    return {
        "PERSON", "COMPANY", "INN", "OGRN", "KPP", "BIK", 
        "ACCOUNT", "PASSPORT", "SNILS", "PHONE", "EMAIL", 
        "ADDRESS", "CONTRACT"
    }

def get_color(code: str) -> str:
    return by_code(code).color

def valid_codes() -> FrozenSet[str]:
    return frozenset(_CATEGORIES.keys())

def zero_tolerance_categories() -> FrozenSet[str]:
    return frozenset(c.code for c in _CATEGORIES.values() if c.zero_tolerance)

def needs_label_categories() -> FrozenSet[str]:
    return frozenset(c.code for c in _CATEGORIES.values() if c.needs_label)

def priority_order() -> List[str]:
    return _PRIORITY_LIST