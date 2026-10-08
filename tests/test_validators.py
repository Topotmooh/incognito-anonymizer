"""Тесты валидаторов ядра AnonLex."""

import pytest

from anonlex.categories import CATALOG, by_code, default_enabled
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


@pytest.mark.parametrize("value", ["7707083893", "7736050003"])
def test_inn_valid(value: str) -> None:
    assert validate_inn(value) is True


@pytest.mark.parametrize("value", ["1234567890", "7707083894", "123", ""])
def test_inn_invalid(value: str) -> None:
    assert validate_inn(value) is False


def test_iban_iso13616() -> None:
    assert validate_iban("DE89370400440532013000") is True
    assert validate_iban("DE89370400440532013001") is False


@pytest.mark.parametrize(
    "func,value,expected",
    [
        (validate_bik, "044525225", True),
        (validate_bik, "044525000", False),
        (validate_kpp, "773601001", True),
        (validate_account, "40702810400000000000", True),
        (validate_account, "99902810400000000000", False),
        (validate_ogrn, "1027700132195", True),
        (validate_ogrn, "3027700132195", False),
        (validate_passport_rf, "1234 567890", True),
        (validate_passport_rf, "123456789", False),
        (validate_swift, "SABRRUMM", True),
        (validate_swift, "SABRRUMM123", True),
        (validate_swift, "12345678", False),
    ],
)
def test_structural(func, value: str, expected: bool) -> None:
    assert func(value) is expected


def test_catalog_integrity() -> None:
    codes = [c.code for c in CATALOG]
    assert len(codes) == len(set(codes)) == 18
    assert "PASSPORT" in codes  # наше отличие: паспорт с дня 1
    assert by_code("INN").zero_tolerance is True


def test_default_enabled_excludes_opt_in() -> None:
    enabled = {c.code for c in default_enabled()}
    assert "AMOUNT" not in enabled and "CONTRACT" not in enabled
    assert "INN" in enabled