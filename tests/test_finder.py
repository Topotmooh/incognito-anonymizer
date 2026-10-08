"""Тесты поиска сущностей: лейблы, валидаторы, границы, пересечения."""

from anonlex.categories import default_enabled
from anonlex.finder import find_spans

ENABLED = {c.code for c in default_enabled()} | {"SWIFT", "IBAN", "KPP", "TAXID", "URL"}


def test_inn_found_and_invalid_skipped() -> None:
    spans = find_spans("ИНН 7707083893 и мусор 1234567890", ENABLED)
    values = [(s.category, s.value) for s in spans]
    assert ("INN", "7707083893") in values
    assert all(v != "1234567890" for _, v in values)


def test_ogrn_longer_wins_over_inner_candidates() -> None:
    spans = find_spans("ОГРН 1027700132195", ENABLED)
    assert [s.category for s in spans] == ["OGRN"]


def test_swift_requires_label() -> None:
    assert find_spans("SABRRUMM", ENABLED) == []
    spans = find_spans("SWIFT: SABRRUMM", ENABLED)
    assert [s.category for s in spans] == ["SWIFT"]


def test_iban_requires_label() -> None:
    assert find_spans("DE89370400440532013000", ENABLED) == []
    spans = find_spans("IBAN DE89370400440532013000", ENABLED)
    assert [s.category for s in spans] == ["IBAN"]


def test_passport_requires_label() -> None:
    """Регрессия: любые 10 цифр без лейбла не являются паспортом (ADR-010)."""
    assert find_spans("1234567890", ENABLED) == []
    spans = find_spans("паспорт 1234 567890", ENABLED)
    assert [s.category for s in spans] == ["PASSPORT"]


def test_phone_not_inside_long_numbers() -> None:
    """Регрессия: PHONE не матчится подстрокой внутри IBAN/счёта."""
    assert find_spans("DE89370400440532013000", ENABLED) == []
    spans = find_spans("счёт 40702810400000000000", ENABLED)
    assert [s.category for s in spans] == ["ACCOUNT"]


def test_email_phone_url() -> None:
    text = "почта ivanov@company.ru, тел +7 916 024-62-18, сайт https://anonlex.ru/x"
    cats = {s.category for s in find_spans(text, ENABLED)}
    assert {"EMAIL", "PHONE", "URL"} <= cats


def test_account_and_passport() -> None:
    text = "счёт 40702810400000000000 паспорт 1234 567890"
    cats = {s.category for s in find_spans(text, ENABLED)}
    assert {"ACCOUNT", "PASSPORT"} <= cats


def test_spans_sorted_and_disjoint() -> None:
    text = "ИНН 7707083893 SWIFT: SABRRUMM ivanov@company.ru"
    spans = find_spans(text, ENABLED)
    assert spans == sorted(spans, key=lambda s: s.start)
    assert all(a.end <= b.start for a, b in zip(spans, spans[1:]))