r"""База знаний сторон: блок реквизитов и формы имён.

Спринт 6: извлечение ФИО и компаний из блока реквизитов.
Спринт 11.5: расширенные стоп-слова для OCR-мусора.
Спринт 11.6: формат "И.И. Фамилия", UPPER-формы, org-лейблы.
Спринт 11.7 (фикс 12 тестов):
  - титул блокируется В НАЧАЛЕ матча (иначе "Директор Иванов Иван"
    захватывается как ФИО и после strip остаётся огрызок из 2 слов);
  - слово = Title-case ИЛИ ALL-CAPS (распознавание "ИВАНОВ ИВАН ИВАНОВИЧ");
  - разделитель [ \t]+ вместо \s+ (ФИО не пересекает границу абзаца);
  - forms_of даёт регистровые варианты и детерминированный порядок.

API:
- KnowledgeEntity(category, value, key)
- extract_entities(block_texts) -> List[KnowledgeEntity]
- extract_entities_full_text(text) -> List[KnowledgeEntity]
- forms_of(entity) -> List[str]
- find_requisites_block(lines) -> Tuple[int, int]
- normalize_person(name) -> str
- normalize_company(name) -> str
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Sequence, Tuple

_BLOCK_HEADINGS = ("реквизит", "signatures", "подписи сторон")

# Паттерн компании: ОПФ + название в кавычках
_COMPANY_RE = re.compile(
    r"(?:"
    r"(?:ООО|АО|ЗАО|ПАО|ОАО)"
    r"|"
    r"(?:Общество\s+с\s+ограниченной\s+ответственностью)"
    r"|"
    r"(?:Акционерное\s+общество)"
    r"|"
    r"(?:Закрытое\s+акционерное\s+общество)"
    r"|"
    r"(?:Открытое\s+акционерное\s+общество)"
    r")"
    r"\s+"
    r"(?:«[^»]+»|\"[^\"]+\"|'[^']+')"
    r"(?:\s*\(?(?:ИНН|КПП|ОГРН)[\s\d]*)?",
    re.IGNORECASE,
)

# Должности / org-лейблы
_TITLES = frozenset({
    "директор", "генеральный", "генеральный директор", "руководитель",
    "представитель", "уполномоченный", "действующий", "действующая",
    "на основании", "доверенности", "устава",
    "оценщик", "оценщики", "заказчик", "исполнитель", "подрядчик",
    "арендодатель", "арендатор", "продавец", "покупатель",
})

# Стоп-слова для PERSON (включая OCR-мусор)
_PERSON_STOP_WORDS = frozenset({
    "реквизиты", "сторон", "предмет", "договора", "порядок", "сроки",
    "проведения", "оценки", "оценщики", "оценщиках", "оценщик",
    "стоимость", "услуг", "расчетов", "ответственность",
    "заказчика", "права", "обязанности", "конфиденциальная", "информация",
    "приложения", "настоящему", "договору", "подписи", "адрес",
    "местоположение", "банковские", "электронный", "сторона", "заказчик",
    "комиссия", "закон", "федеральный", "российской", "федерации",
    "деятельности", "должность", "первого", "президента", "управление",
    "сведения", "делам", "образования",
    "предоставления", "предоставление", "любой", "любая", "любое",
    "документов", "документ", "настоящего", "является", "имеет",
    "право", "праве", "основании", "устав", "уставе", "лицо",
    "действует", "действующ", "доверенности", "доверенность",
    "именованный", "именуемый", "далее", "именуемое",
    "стороны", "сторону", "стороне", "стороной",
    "заключили", "настоящий", "настоящей",
    "нижеподписавшиеся", "именуемая",
    "простой", "текст", "без", "содержит",
    "индивидуальный", "предприниматель", "федеральная", "учреждение",
    "администрация", "комитет", "департамент", "службы", "агентство",
})

_COMPANY_STOP_WORDS = frozenset({
    "управление", "по", "делам", "образования", "науки",
    "министерство", "федеральное", "агентство", "служба",
    "российской", "федерации", "правительство",
})

# ---------------------------------------------------------------------------
# Паттерны ФИО
# ---------------------------------------------------------------------------
_BL = r"(?<![А-Яа-яЁёA-Za-z0-9_])"
_BR = r"(?![А-Яа-яЁёA-Za-z0-9_])"
_S = r"[ \t]+"          # только горизонтальные пробелы: ФИО не пересекает \n
_WORD = r"(?:[А-ЯЁ][а-яё]+|[А-ЯЁ]{2,})"   # Title-case ИЛИ ALL-CAPS

# Титул не может быть первым словом матча (регистронезависимо, scoped flag)
_TITLE_ALT = "|".join(sorted((re.escape(t) for t in _TITLES), key=len, reverse=True))
_NOT_TITLE = rf"(?!(?i:{_TITLE_ALT})[ \t])"

_PERSON_ANY_RE = re.compile(
    _BL + _NOT_TITLE + _WORD + _S + _WORD + _S + _WORD + _BR
)
_PERSON_INITIALS_RE = re.compile(
    _BL + _NOT_TITLE + r"[А-ЯЁ][а-яё]+" + _S + r"[А-ЯЁ]\.[ \t]*[А-ЯЁ]\." + _BR
)
_PERSON_INITIALS_FIRST_RE = re.compile(
    _BL + r"[А-ЯЁ]\.[ \t]*[А-ЯЁ]\." + _S + r"[А-ЯЁ][а-яё]+" + _BR
)

# алиас для обратной совместимости
_PERSON_FULL_RE = _PERSON_ANY_RE


@dataclass
class KnowledgeEntity:
    """Сущность из базы знаний."""
    category: str
    value: str
    key: str = ""


def _strip_titles(text: str) -> str:
    """Удаляет должности/org-лейблы в начале строки."""
    text = text.strip()
    for title in sorted(_TITLES, key=len, reverse=True):
        if text.lower().startswith(title):
            text = text[len(title):].strip()
            text = re.sub(r"^[:\-–—\s]+", "", text).strip()
            break
    return text


def normalize_person(name: str) -> str:
    """'Иванов Иван Иванович' -> 'иванов и.и.'; 'И.И. Иванов' -> 'иванов и.и.'"""
    name = name.strip()
    tokens = name.replace(".", " ").split()
    if len(tokens) >= 3:
        if len(tokens[0]) == 1:
            surname = tokens[-1]
            return f"{surname.lower()} {tokens[0].lower()}.{tokens[1].lower()}."
        return f"{tokens[0].lower()} {tokens[1][0].lower()}.{tokens[2][0].lower()}."
    if len(tokens) == 2:
        if len(tokens[0]) == 1:
            return f"{tokens[1].lower()} {tokens[0].lower()}."
        return f"{tokens[0].lower()} {tokens[1][0].lower()}."
    return name.lower()


def normalize_company(name: str) -> str:
    """Нормализует название компании."""
    name = name.strip()
    name = re.sub(r"[«»\"']", "", name)
    name = re.sub(
        r"^(?:ООО|АО|ЗАО|ПАО|ОАО|Общество\s+с\s+ограниченной\s+ответственностью|"
        r"Акционерное\s+общество|Закрытое\s+акционерное\s+общество)\s*",
        "",
        name,
        flags=re.IGNORECASE,
    )
    return name.strip().lower()


def find_requisites_block(lines: Sequence[str]) -> Tuple[int, int]:
    """Находит блок реквизитов по заголовкам."""
    start = -1
    end = -1
    for i, line in enumerate(lines):
        lower = line.lower()
        if any(h in lower for h in _BLOCK_HEADINGS):
            if start == -1:
                start = i
            end = i
    if start == -1:
        return (0, len(lines))
    return (start, end)


def _extract_persons(text: str) -> List[str]:
    """Извлекает ФИО во всех трёх формах."""
    persons: List[str] = []
    for rx in (_PERSON_ANY_RE, _PERSON_INITIALS_RE, _PERSON_INITIALS_FIRST_RE):
        for m in rx.finditer(text):
            persons.append(m.group(0).strip())
    return persons


def _is_clean_person(name: str) -> bool:
    return bool(name) and not any(s in name.lower() for s in _PERSON_STOP_WORDS)


def extract_entities(block_texts: Sequence[str]) -> List[KnowledgeEntity]:
    """Извлекает сущности из блока реквизитов."""
    entities: List[KnowledgeEntity] = []
    text = "\n".join(block_texts)

    for m in _COMPANY_RE.finditer(text):
        name = m.group(0).strip()
        if not any(s in name.lower() for s in _COMPANY_STOP_WORDS):
            entities.append(KnowledgeEntity(
                category="COMPANY", value=name, key=normalize_company(name),
            ))

    for name in _extract_persons(text):
        name = _strip_titles(name)
        if _is_clean_person(name):
            entities.append(KnowledgeEntity(
                category="PERSON", value=name, key=normalize_person(name),
            ))

    return entities


def extract_entities_full_text(text: str) -> List[KnowledgeEntity]:
    """Извлекает сущности из всего текста документа (с дедупликацией по ключу)."""
    entities: List[KnowledgeEntity] = []
    seen = set()

    for m in _COMPANY_RE.finditer(text):
        name = m.group(0).strip()
        key = normalize_company(name)
        if key and key not in seen and not any(s in name.lower() for s in _COMPANY_STOP_WORDS):
            entities.append(KnowledgeEntity(category="COMPANY", value=name, key=key))
            seen.add(key)

    for name in _extract_persons(text):
        name = _strip_titles(name)
        key = normalize_person(name)
        if key and key not in seen and _is_clean_person(name):
            entities.append(KnowledgeEntity(category="PERSON", value=name, key=key))
            seen.add(key)

    return entities


def forms_of(entity: KnowledgeEntity) -> List[str]:
    """Все формы значения для поиска по документу.

    Для PERSON "Иванов Иван Иванович":
      "Иванов Иван Иванович", "Иванов И.И.", "Иванов", "Иванов Иван"
      + UPPER и Title варианты каждой (поиск в pipeline регистрозависимый).
    Порядок детерминирован — влияет на стабильность разрешения пересечений.
    """
    forms: List[str] = [entity.value]

    if entity.category == "PERSON":
        tokens = entity.value.replace(".", " ").split()
        if len(tokens) >= 2:
            initials = "".join(t[0] + "." for t in tokens[1:])
            forms.append(f"{tokens[0]} {initials}")
            forms.append(tokens[0])
            forms.append(" ".join(tokens[:2]))
        for f in list(forms):
            forms.append(f.upper())
            forms.append(f.title())

    if entity.category == "COMPANY":
        no_quotes = re.sub(r"[«»\"']", "", entity.value)
        if no_quotes != entity.value:
            forms.append(no_quotes)
        short = re.sub(
            r"^(?:ООО|АО|ЗАО|ПАО|ОАО)\s*", "", entity.value, flags=re.IGNORECASE,
        )
        if short != entity.value:
            forms.append(short)

    return list(dict.fromkeys(f for f in forms if f))


# Публичные алиасы
_normalize_person = normalize_person
_normalize_company = normalize_company