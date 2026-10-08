"""Валидаторы идентификаторов: контрольные суммы и структурные проверки.

Правило проекта (ADR-007): в ядро попадают только алгоритмы, подтверждённые
первоисточниками. Формулы, в которых мы не уверены на 100%, остаются
структурными проверками до отдельного спринта верификации.
"""

from __future__ import annotations

import re

_INN10 = (2, 4, 10, 3, 5, 9, 4, 6, 8)
_INN12_A = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_INN12_B = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_ACCOUNT_PREFIXES = frozenset(
    {"301", "302", "303", "304", "306", "307", "308", "309",
     "401", "402", "403", "404", "405", "406", "407", "408"}
)
_SWIFT_RE = re.compile(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?")


def _mod11_10(digits: list[int], coefs: tuple[int, ...]) -> int:
    """Контрольное число по модулю 11 с остатком по модулю 10."""
    return sum(d * c for d, c in zip(digits, coefs)) % 11 % 10


def validate_inn(value: str) -> bool:
    """Проверяет ИНН юрлица (10) или физлица/ИП (12) по контрольным суммам.

    >>> validate_inn("7707083893")
    True
    >>> validate_inn("1234567890")
    False
    """
    if not value.isdigit() or len(value) not in (10, 12):
        return False
    d = [int(ch) for ch in value]
    if len(value) == 10:
        return _mod11_10(d[:9], _INN10) == d[9]
    return (
        _mod11_10(d[:10], _INN12_A) == d[10]
        and _mod11_10(d[:11], _INN12_B) == d[11]
    )


def validate_ogrn(value: str) -> bool:
    """Структурная проверка ОГРН (13) / ОГРНИП (15).

    Контрольная сумма верифицируется в спринте 2 по первоисточнику (ADR-007).
    """
    if not value.isdigit() or len(value) not in (13, 15):
        return False
    return value[0] in {"1", "2", "5"} and value[1:3].isdigit()


def validate_bik(value: str) -> bool:
    """Структурная проверка БИК: 9 цифр, префикс 04, ненулевой номер подразделения."""
    return (
        value.isdigit()
        and len(value) == 9
        and value[:2] == "04"
        and value[6:] != "000"
    )


def validate_kpp(value: str) -> bool:
    """Структурная проверка КПП: 9 символов, код региона и причина постановки."""
    return (
        len(value) == 9
        and value[:4].isdigit()
        and value[4:6].isalnum()
        and value[6:].isdigit()
    )


def validate_account(value: str) -> bool:
    """Структурная проверка счёта: 20 цифр, валидный префикс плана счетов."""
    return value.isdigit() and len(value) == 20 and value[:3] in _ACCOUNT_PREFIXES


def validate_passport_rf(value: str) -> bool:
    """Паспорт РФ: 4 цифры серии + 6 цифр номера, пробел опционален."""
    clean = value.replace(" ", "")
    return clean.isdigit() and len(clean) == 10


def validate_iban(value: str) -> bool:
    """Проверяет IBAN по модулю 97 (ISO 13616).

    >>> validate_iban("DE89370400440532013000")
    True
    """
    clean = value.replace(" ", "").upper()
    if len(clean) < 15 or not clean[:2].isalpha() or not clean[2:4].isdigit():
        return False
    rearranged = clean[4:] + clean[:4]
    if not rearranged.isalnum():
        return False
    digits = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(digits) % 97 == 1


def validate_swift(value: str) -> bool:
    """SWIFT/BIC (ISO 9362): 4 буквы банка, 2 буквы страны, 2 символа локации, опционально 3 символа ветки.

    >>> validate_swift("SABRRUMM")
    True
    >>> validate_swift("SABRRUMM123")
    True
    >>> validate_swift("12345678")
    False
    """
    return _SWIFT_RE.fullmatch(value.upper()) is not None