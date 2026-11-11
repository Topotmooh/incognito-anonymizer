"""База знаний сторон."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Sequence, Tuple

_BLOCK_HEADINGS = ("реквизит", "signatures", "подписи сторон")

_COMPANY_RE = re.compile(
    r"\b(?:ООО|АО|ЗАО|ПАО|ОАО|"
    r"Общество\s+с\s+ограниченной\s+ответственностью|"
    r"Акционерное\s+общество|"
    r"Закрытое\s+акционерное\s+общество|"
    r"Открытое\s+акционерное\s+общество|"
    r"Публичное\s+акционерное\s+общество)\s+"
    r"(?:[А-ЯЁ][А-Яа-яё-]+\s+)?"
    r"[«\"][^»\"]+[»\"]\b",
    re.IGNORECASE,
)

_PERSON_FULL_RE = re.compile(r"\b[А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+\b")
_PERSON_UPPER_RE = re.compile(r"\b[А-ЯЁ]{2,}\s+[А-ЯЁ]{2,}\s+[А-ЯЁ]{2,}\b")
_PERSON_SHORT_RE = re.compile(r"\b[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.[А-ЯЁ]\.\b")
_PERSON_INITIALS_FIRST_RE = re.compile(r"\b[А-ЯЁ]\.[А-ЯЁ]\.\s+[А-ЯЁ][а-яё]+\b")

_PERSON_CONTEXT_RE = re.compile(
    r"(?:в\s+лице|действующ(?:его|ий)|подписавш(?:его|ий))"
    r"\s+(?:[А-ЯЁа-яё]+\s+)+?"
    r"([А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+){2,})",
    re.IGNORECASE,
)

_PERSON_STOP_WORDS = frozenset({
    "реквизиты", "сторон", "предмет", "договора", "порядок", "сроки",
    "проведения", "оценки", "исполнитель", "оценщики", "стоимость",
    "услуг", "расчетов", "ответственность", "заказчика", "права",
    "обязанности", "конфиденциальная", "информация", "приложения",
    "настоящему", "договору", "подписи", "адрес", "местоположение",
    "банковские", "электронный", "сторона", "заказчик", "исполнитель",
    "оценщик", "комиссия", "закон", "федеральный", "российской",
    "федерации", "деятельности", "должность", "первого", "президента",
    "управление", "сведения", "делам", "образования", "оценщиках",
})

_TITLE_WORDS = frozenset({
    "директор", "директора", "директору", "директором",
    "генеральный", "генерального", "генеральному", "генеральным",
    "заместитель", "заместителя", "заместителю", "заместителем",
    "председатель", "председателя", "председателю", "председателем",
    "представитель", "представителя", "представителю", "представителем",
    "покупатель", "покупателя", "поставщик", "поставщика",
    "заказчик", "заказчика", "исполнитель", "исполнителя",
    "действующего", "действующий", "подписавшего", "подписавший",
})

@dataclass(frozen=True)
class KnowledgeEntity:
    category: str
    value: str
    key: str

def _normalize_person(value: str) -> str:
    tokens = value.replace(".", " ").split()
    if len(tokens) >= 3:
        return f"{tokens[0].lower()} {tokens[1][0].lower()}.{tokens[2][0].lower()}."
    return value.lower()

def _normalize_company(value: str) -> str:
    return value.lower().replace("«", "").replace("»", "").replace('"', '').replace("'", "")

def _strip_titles(text: str) -> str:
    text = re.sub(r"\b(?:паспорт|инн|снилс|адрес|телефон|email)\b.*", "", text, flags=re.IGNORECASE)
    return re.sub(
        r"^\s*(?:директор|генеральный\s+директор|заместитель|председатель|представитель|"
        r"покупатель|поставщик|заказчик|исполнитель)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()

def _is_person_stop_word(word: str) -> bool:
    return word.lower() in _PERSON_STOP_WORDS

def _contains_title_word(value: str) -> bool:
    words = value.lower().split()
    return any(w in _TITLE_WORDS for w in words)

def find_requisites_block(texts: Sequence[str]) -> Tuple[int, int]:
    for idx, text in enumerate(texts):
        if text.strip().lower().startswith(_BLOCK_HEADINGS):
            return idx, len(texts)
    start = max(0, len(texts) * 3 // 4)
    return start, len(texts)

def extract_entities(block_texts: Sequence[str]) -> List[KnowledgeEntity]:
    entities: List[KnowledgeEntity] = []
    seen = set()
    for text in block_texts:
        for regex in (_PERSON_FULL_RE, _PERSON_UPPER_RE, _PERSON_SHORT_RE, _PERSON_INITIALS_FIRST_RE):
            for match in regex.finditer(text):
                raw = re.sub(r"\s+", " ", match.group(0)).strip()
                value = _strip_titles(raw)
                if len(value.split()) < 2:
                    continue
                if _is_person_stop_word(value.split()[0]):
                    continue
                if _contains_title_word(value):
                    continue
                key = _normalize_person(value)
                if ("PERSON", key) not in seen:
                    seen.add(("PERSON", key))
                    entities.append(KnowledgeEntity(category="PERSON", value=value, key=key))
        
        for match in _COMPANY_RE.finditer(text):
            raw = re.sub(r"\s+", " ", match.group(0)).strip()
            key = _normalize_company(raw)
            if ("COMPANY", key) not in seen:
                seen.add(("COMPANY", key))
                entities.append(KnowledgeEntity(category="COMPANY", value=raw, key=key))
    return entities

def extract_entities_full_text(full_text: str) -> List[KnowledgeEntity]:
    entities: List[KnowledgeEntity] = []
    seen = set()
    for match in _PERSON_CONTEXT_RE.finditer(full_text):
        raw = match.group(1).strip()
        value = _strip_titles(raw)
        if len(value.split()) >= 2:
            if _is_person_stop_word(value.split()[0]):
                continue
            if _contains_title_word(value):
                continue
            key = _normalize_person(value)
            if ("PERSON", key) not in seen:
                seen.add(("PERSON", key))
                entities.append(KnowledgeEntity(category="PERSON", value=value, key=key))
                
    for regex in (_PERSON_FULL_RE, _PERSON_UPPER_RE, _PERSON_SHORT_RE, _PERSON_INITIALS_FIRST_RE):
        for match in regex.finditer(full_text):
            raw = re.sub(r"\s+", " ", match.group(0)).strip()
            value = _strip_titles(raw)
            if len(value.split()) < 2:
                continue
            if _is_person_stop_word(value.split()[0]):
                continue
            if _contains_title_word(value):
                continue
            key = _normalize_person(value)
            if ("PERSON", key) not in seen:
                seen.add(("PERSON", key))
                entities.append(KnowledgeEntity(category="PERSON", value=value, key=key))
                
    for match in _COMPANY_RE.finditer(full_text):
        raw = re.sub(r"\s+", " ", match.group(0)).strip()
        key = _normalize_company(raw)
        if ("COMPANY", key) not in seen:
            seen.add(("COMPANY", key))
            entities.append(KnowledgeEntity(category="COMPANY", value=raw, key=key))
    return entities

def forms_of(entity: KnowledgeEntity) -> List[str]:
    forms = [entity.value]
    if entity.category == "PERSON":
        tokens = entity.value.replace(".", " ").split()
        if len(tokens) >= 3:
            surname, name, patronymic = tokens[0], tokens[1], tokens[2]
            forms.append(f"{surname} {name[0]}.{patronymic[0]}.")
            forms.append(surname)
            forms.append(f"{surname} {name} {patronymic}")
            forms.append(entity.value.upper())
    elif entity.category == "COMPANY":
        val_upper = entity.value.upper()
        quoted_match = re.search(r'[«"]([^»"]+)[»"]', entity.value)
        quoted_part = quoted_match.group(1) if quoted_match else ""
        opf_abbrev = None
        opf_full = None
        if "ООО" in val_upper or "ОБЩЕСТВО С ОГРАНИЧЕННОЙ ОТВЕТСТВЕННОСТЬЮ" in val_upper:
            opf_abbrev, opf_full = "ООО", "Общество с ограниченной ответственностью"
        elif "ПАО" in val_upper or "ПУБЛИЧНОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО" in val_upper:
            opf_abbrev, opf_full = "ПАО", "Публичное акционерное общество"
        elif "ЗАО" in val_upper or "ЗАКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО" in val_upper:
            opf_abbrev, opf_full = "ЗАО", "Закрытое акционерное общество"
        elif "ОАО" in val_upper or "ОТКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО" in val_upper:
            opf_abbrev, opf_full = "ОАО", "Открытое акционерное общество"
        elif "АО" in val_upper or "АКЦИОНЕРНОЕ ОБЩЕСТВО" in val_upper:
            opf_abbrev, opf_full = "АО", "Акционерное общество"
            
        forms.append(entity.value)
        forms.append(entity.value.upper())
        if opf_abbrev and opf_full and quoted_part:
            forms.append(f"{opf_abbrev} «{quoted_part}»")
            forms.append(f"{opf_abbrev.upper()} «{quoted_part}»")
            forms.append(f"{opf_full} «{quoted_part}»")
            forms.append(f"{opf_full.upper()} «{quoted_part}»")
        if quoted_part:
            forms.append(f"«{quoted_part}»")
            
    return [f for f in dict.fromkeys(forms) if len(f) >= 2]

normalize_company = _normalize_company
normalize_person = _normalize_person