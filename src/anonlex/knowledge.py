"""База знаний сторон: блок реквизитов и формы имён (спринт 3b).

Закрывает пробелы референса: ФИО в верхнем регистре и сокращённые формы
(«Иванов И.И.» ≡ «Иванова Ивана Ивановича» ≡ «ИВАНОВ ИВАН ИВАНОВИЧ»)
приводятся к единому ключу и получают один плейсхолдер.
Слова-должности удаляются из текста блока ДО поиска: позиции для базы
знаний не нужны, а матчинг с должности обрезал бы реальные ФИО.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Sequence, Tuple

_BLOCK_HEADINGS = ("реквизит", "signatures", "подписи сторон")

_TITLE_WORDS = frozenset(
    {"директор", "генеральный", "заместитель", "председатель",
     "представитель", "паспорт", "подпись", "стороны",
     "покупатель", "поставщик"}
)

_TITLES_RE = re.compile(
    r"\b(?:директор|генеральный|заместитель|председатель|представитель|"
    r"паспорт|подпись|стороны|покупатель|поставщик)\b\s*:?\s*",
    re.IGNORECASE,
)

_COMPANY_RE = re.compile(
    r"(?:ООО|АО|ЗАО|ПАО|ОАО)\s*(?:«[^»]+»|\"[^\"]+\"|[A-ZА-ЯЁ][A-Za-zА-Яа-яЁё]+)"
)
_PERSON_FULL_RE = re.compile(
    r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?\s+[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?\s+"
    r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?"
)
_PERSON_UPPER_RE = re.compile(
    r"[А-ЯЁ]{2,}(?:-[А-ЯЁ]{2,})?\s+[А-ЯЁ]{2,}(?:-[А-ЯЁ]{2,})?\s+[А-ЯЁ]{2,}(?:-[А-ЯЁ]{2,})?"
)
_PERSON_SHORT_RE = re.compile(r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.")


@dataclass(frozen=True)
class KnowledgeEntity:
    """Сущность из блока реквизитов с нормализованным ключом."""

    category: str
    value: str
    key: str


def find_requisites_block(texts: Sequence[str]) -> Tuple[int, int]:
    """Границы блока реквизитов: по заголовку либо последние 25% параграфов."""
    for idx, text in enumerate(texts):
        if text.strip().lower().startswith(_BLOCK_HEADINGS):
            return idx, len(texts)
    cut = max(0, len(texts) - max(1, len(texts) // 4))
    return cut, len(texts)


def normalize_person(value: str) -> str:
    """Ключ ФИО: фамилия + инициалы, без регистра и точек."""
    tokens = value.replace(".", " ").split()
    if len(tokens) >= 3:
        key = f"{tokens[0]} {tokens[1][0]}.{tokens[2][0]}."
    elif len(tokens) == 2:
        key = f"{tokens[0]} {tokens[1][0]}."
    else:
        key = tokens[0] if tokens else value
    return key.casefold()


def normalize_company(value: str) -> str:
    """Ключ организации: без кавычек и лишних пробелов, без регистра."""
    cleaned = value.replace("«", "").replace("»", "").replace('"', "")
    return re.sub(r"\s+", " ", cleaned).strip().casefold()


def _strip_titles(value: str) -> str:
    """Страховка: убирает ведущие слова-должности из уже найденного значения."""
    tokens = value.split()
    while tokens and tokens[0].casefold() in _TITLE_WORDS:
        tokens = tokens[1:]
    return " ".join(tokens)


def extract_entities(block_texts: Sequence[str]) -> List[KnowledgeEntity]:
    """Извлекает ФИО и компании из блока реквизитов без дублей по ключу."""
    entities: List[KnowledgeEntity] = []
    seen = set()
    rules = (
        (_COMPANY_RE, "COMPANY", normalize_company, False),
        (_PERSON_FULL_RE, "PERSON", normalize_person, True),
        (_PERSON_UPPER_RE, "PERSON", normalize_person, True),
        (_PERSON_SHORT_RE, "PERSON", normalize_person, True),
    )
    for text in block_texts:
        cleaned = _TITLES_RE.sub(" ", text)
        for regex, category, normalizer, strip in rules:
            for match in regex.finditer(cleaned):
                raw = re.sub(r"\s+", " ", match.group(0)).strip()
                value = _strip_titles(raw) if strip else raw
                if len(value.split()) < 2:
                    continue
                key = normalizer(value)
                if (category, key) in seen:
                    continue
                seen.add((category, key))
                entities.append(KnowledgeEntity(category=category, value=value, key=key))
    return entities


def forms_of(entity: KnowledgeEntity) -> List[str]:
    """Формы значения для поиска по документу (закрывает верхний регистр)."""
    forms = [entity.value]
    if entity.category == "PERSON":
        tokens = entity.value.replace(".", " ").split()
        if len(tokens) >= 3:
            forms.append(f"{tokens[0]} {tokens[1][0]}.{tokens[2][0]}.")
        forms.append(entity.value.upper())
    else:
        forms.append(entity.value.upper())
    return list(dict.fromkeys(forms))