"""Спринт 11.8: каталог 37 категорий + новые детекторы с лейблами."""
from __future__ import annotations

from anonlex.categories import CATALOG, by_code, default_enabled_codes
from anonlex.finder import find_spans


def test_catalog_has_37_categories() -> None:
    assert len(CATALOG) == 37


def test_all_codes_resolvable() -> None:
    for c in CATALOG:
        assert by_code(c.code) is c


def test_defaults_unchanged() -> None:
    enabled = default_enabled_codes()
    assert len(enabled) == 12
    for code in ("CARD", "VIN", "DATE", "CRYPTO", "DRIVERS_LIC", "TOUR_OP"):
        assert code not in enabled


def test_drivers_lic_with_label() -> None:
    spans = find_spans("Водительское удостоверение 99 12 345678", {"DRIVERS_LIC"})
    assert any(s.category == "DRIVERS_LIC" for s in spans)


def test_drivers_lic_without_label_silent() -> None:
    spans = find_spans("Номер 99 12 345678", {"DRIVERS_LIC"})
    assert not any(s.category == "DRIVERS_LIC" for s in spans)


def test_crypto_with_label() -> None:
    spans = find_spans("Кошелёк bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", {"CRYPTO"})
    assert any(s.category == "CRYPTO" for s in spans)


def test_crypto_without_label_silent() -> None:
    spans = find_spans("Хеш bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", {"CRYPTO"})
    assert not any(s.category == "CRYPTO" for s in spans)


def test_tour_op_with_label() -> None:
    spans = find_spans("Туроператор РТО0123456 в реестре", {"TOUR_OP"})
    assert any(s.category == "TOUR_OP" for s in spans)


def test_new_categories_do_not_fire_by_default() -> None:
    text = "Договор: карта 4111 1111 1111 1111, VIN XW8ZZZ11ZKG000000, 01.02.2026"
    spans = find_spans(text, default_enabled_codes())
    cats = {s.category for s in spans}
    assert not (cats & {"CARD", "VIN", "DATE", "CRYPTO", "DRIVERS_LIC", "TOUR_OP"})