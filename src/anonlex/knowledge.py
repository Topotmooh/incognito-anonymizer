"""База знаний сторон: блок реквизитов и формы имён."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Sequence, Tuple


_BLOCK_HEADINGS = ("реквизит", "signatures", "подписи сторон")

_COMPANY_RE = re.compile(
    r"(?:ООО|АО|ЗАО|ПАО|ОАО)\s*(?:«[^»]+»|\"[^\"]+\"|'[^\']+'|[А-ЯЁ][А-Яа-яё\-]+)"
)

_PERSON_FULL_RE = re.compile(r"[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+){2,}")
_PERSON_UPPER_RE = re.compile(r"[А-ЯЁ]{2,}(?:\s+[А-ЯЁ]{2,}){2,}")
_PERSON_SHORT_RE = re.compile(r"[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ]\.){2}")


@dataclass(frozen=True)
class KnowledgeEntity:
    category: str
    value: str
    key: str


def _normalize_person(value: str) -> str:
    return " ".join(value.lower().split())


def _normalize_company(value: str) -> str:
    return value.lower().replace("«", "").replace("»", "").replace('"', '').replace("'", "")


def _strip_titles(text: str) -> str:
    """Удаляет слова-должности из начала строки (даже без двоеточия)."""
    return re.sub(
        r"^\s*(?:директор|генеральный\s+директор|заместитель|председатель|представитель|покупатель|поставщик|заказчик|исполнитель)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()


def find_requisites_block(texts: Sequence[str]) -> Tuple[int, int]:
    for idx, text in enumerate(texts):
        if text.strip().lower().startswith(_BLOCK_HEADINGS):
            return idx, len(texts)
    start = max(0, len(texts) * 3 // 4)
    return start, len(texts)


def extract_entities(block_texts: Sequence[str]) -> List[KnowledgeEntity]:
    entities: List[KnowledgeEntity] = []
    seen = set()
    rules = (
        (_COMPANY_RE, "COMPANY", _normalize_company, False),
        (_PERSON_FULL_RE, "PERSON", _normalize_person, True),
        (_PERSON_UPPER_RE, "PERSON", _normalize_person, True),
        (_PERSON_SHORT_RE, "PERSON", _normalize_person, True),
    )
    for text in block_texts:
        for regex, category, normalizer, strip in rules:
            for match in regex.finditer(text):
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


# --- Склонения (упрощённые правила для русского языка) ---

def _genitive_surname(s: str) -> str:
    if s.endswith(("ов", "ев", "ин")): return s + "а"
    if s.endswith(("ой", "ый")): return s[:-2] + "ого"
    if s.endswith("а"): return s[:-1] + "ы"
    if s.endswith("я"): return s[:-1] + "и"
    return s + "а"

def _genitive_name(n: str) -> str:
    if n.endswith(("ан", "он", "ен")): return n + "а"
    if n.endswith("й"): return n[:-1] + "я"
    if n.endswith("а"): return n[:-1] + "ы"
    if n.endswith("я"): return n[:-1] + "и"
    return n + "а"

def _genitive_patronymic(p: str) -> str:
    if p.endswith(("ич", "ыч")): return p + "а"
    if p.endswith("на"): return p[:-1] + "ы"
    if p.endswith("ня"): return p[:-1] + "и"
    return p + "а"

def _dative_name(n: str) -> str:
    if n.endswith(("ан", "он", "ен")): return n + "у"
    if n.endswith("й"): return n[:-1] + "ю"
    return n + "у"

def _dative_patronymic(p: str) -> str:
    return p + "у" if p.endswith(("ич", "ыч")) else p + "у"

def _instrumental_name(n: str) -> str:
    if n.endswith(("ан", "он", "ен")): return n + "ом"
    if n.endswith("й"): return n[:-1] + "ем"
    return n + "ом"

def _instrumental_patronymic(p: str) -> str:
    return p + "ем" if p.endswith(("ич", "ыч")) else p + "ем"


def forms_of(entity: KnowledgeEntity) -> List[str]:
    """Генерирует все формы для поиска по документу."""
    forms = [entity.value]
    
    if entity.category == "PERSON":
        tokens = entity.value.replace(".", " ").split()
        if len(tokens) >= 3:
            surname, name, patronymic = tokens[0], tokens[1], tokens[2]
            
            # 1. Сокращённая: Иванов И.И.
            forms.append(f"{surname} {name[0]}.{patronymic[0]}.")
            # 2. Только фамилия (для "далее - Иванов")
            forms.append(surname)
            forms.append(surname.upper())
            # 3. Родительный: Иванова Ивана Ивановича
            forms.append(f"{_genitive_surname(surname)} {_genitive_name(name)} {_genitive_patronymic(patronymic)}")
            # 4. Дательный: Иванову Ивану Ивановичу
            forms.append(f"{surname} {_dative_name(name)} {_dative_patronymic(patronymic)}")
            # 5. Творительный: Ивановым Иваном Ивановичем
            forms.append(f"{surname} {_instrumental_name(name)} {_instrumental_patronymic(patronymic)}")
            
        forms.append(entity.value.upper())
        
    elif entity.category == "COMPANY":
        val_upper = entity.value.upper()
        if "ООО" in val_upper:
            forms.extend([entity.value.replace("ООО", "Общество с ограниченной ответственностью"),
                          entity.value.replace("ООО", "ОБЩЕСТВО С ОГРАНИЧЕННОЙ ОТВЕТСТВЕННОСТЬЮ")])
        elif "АО" in val_upper and not any(x in val_upper for x in ("ЗАО", "ПАО", "ОАО")):
            forms.extend([entity.value.replace("АО", "Акционерное общество"),
                          entity.value.replace("АО", "АКЦИОНЕРНОЕ ОБЩЕСТВО")])
        elif "ЗАО" in val_upper:
            forms.extend([entity.value.replace("ЗАО", "Закрытое акционерное общество"),
                          entity.value.replace("ЗАО", "ЗАКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО")])
        elif "ОАО" in val_upper:
            forms.extend([entity.value.replace("ОАО", "Открытое акционерное общество"),
                          entity.value.replace("ОАО", "ОТКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО")])
        elif "ПАО" in val_upper:
            forms.extend([entity.value.replace("ПАО", "Публичное акционерное общество"),
                          entity.value.replace("ПАО", "ПУБЛИЧНОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО")])
        forms.append(entity.value.upper())
    else:
        forms.append(entity.value.upper())
    
    return list(dict.fromkeys(forms))


# Алиасы для обратной совместимости
normalize_company = _normalize_company
normalize_person = _normalize_person