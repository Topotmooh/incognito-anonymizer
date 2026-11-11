"""Основной пайплайн анонимизации документов.

Ключевые контракты:
- enabled по умолчанию = default_enabled_codes() (КОДЫ, не объекты Category)
- словарь организации применяется через org_dict.find_org_spans()
- замена = плейсхолдер + █-добивка (минимум 1 блок) — визуальная метка redaction
- обходятся ВСЕ XML-части: header/footer, delText, w:ins/@author, docPr, core/app.xml
"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from anonlex.categories import by_code, default_enabled_codes, get_color
from anonlex.finder import find_spans
from anonlex.mapping import Mapping, MappingEntity
from anonlex.parser import (
    MAIN_PART,
    Edit,
    apply_edits,
    iter_paragraphs,
    read_part,
    rebuild_zip,
    register_namespaces,
    serialize_part,
)

_VALID_MODES = ("placeholder", "mask", "delete", "black_blocks")
_BL = r"(?<![А-Яа-яЁёA-Za-z0-9_])"
_BR = r"(?![А-Яа-яЁёA-Za-z0-9_])"
_BLOCK = "█"
_META_TAGS = frozenset({"creator", "lastModifiedBy", "Company", "Manager"})

_COMPANY_FALLBACK = re.compile(
    _BL + r"(?:ООО|ОАО|ЗАО|ПАО|АО|ИП)\s*"
    r"(?:[«\"][^»\"]+[»\"]|[А-ЯЁA-Z][А-Яа-яёA-Za-z0-9\-]*)"
)

Span4 = Tuple[int, int, str, str]


@dataclass
class AnonymizeResult:
    docx: bytes
    mapping: Mapping
    spans: int
    preview: str = ""
    page_image: str = ""


# --------------------------------------------------------------------------
# Вспомогательные
# --------------------------------------------------------------------------
def _bounded_find(text: str, form: str):
    if not form or len(form) < 3:
        return
    pat = re.compile(_BL + re.escape(form) + _BR)
    for m in pat.finditer(text):
        yield m.start(), m.end()


def _resolve_overlaps(spans: List[Span4]) -> List[Span4]:
    """Стабильная сортировка: при равных (start, -len) побеждает добавленный раньше."""
    ordered = sorted(spans, key=lambda s: (s[0], -(s[1] - s[0])))
    kept: List[Span4] = []
    last_end = -1
    for s in ordered:
        if s[0] >= last_end:
            kept.append(s)
            last_end = s[1]
    return kept


def _person_key(value: str) -> str:
    try:
        from anonlex.knowledge import normalize_person
        return normalize_person(value)
    except Exception:
        return " ".join(value.lower().split())


def _ensure_entity(mapping: Mapping, counters: Dict[str, int],
                   category: str, value: str) -> MappingEntity:
    for e in mapping.entities:
        if e.category != category:
            continue
        if e.original_value == value:
            return e
        if category == "PERSON" and _person_key(e.original_value) == _person_key(value):
            return e
    counters[category] = counters.get(category, 0) + 1
    ent = MappingEntity(
        category=category,
        original_value=value,
        placeholder=f"[{by_code(category).placeholder_prefix}_{counters[category]}]",
        occurrences=1,
        color=get_color(category),
    )
    mapping.add(ent)
    return ent


def _replacement(ent: MappingEntity, length: int, mode: str, pad: bool = True) -> str:
    if mode == "delete":
        return ""
    if mode == "mask":
        return "***"
    if mode == "black_blocks":
        return _BLOCK * max(1, length)
    if not pad:
        return ent.placeholder
    return ent.placeholder + _BLOCK * max(1, length - len(ent.placeholder))


def _detect(text: str, enabled: Set[str]) -> List[Span4]:
    """Все источники: словарь → knowledge → finder → COMPANY-фолбэк."""
    if not text or not text.strip():
        return []
    out: List[Span4] = []

    # 1. Словарь организации (высший приоритет — добавляем первым)
    try:
        from anonlex.org_dict import find_org_spans
        for s in find_org_spans(text, enabled):
            out.append((s.start, s.end, s.category, s.value))
    except Exception:
        pass

    # 2. База знаний: каноническое значение + все формы
    try:
        from anonlex.knowledge import extract_entities_full_text, forms_of
        for ent in extract_entities_full_text(text):
            if ent.category not in enabled:
                continue
            for form in forms_of(ent):
                for a, b in _bounded_find(text, form):
                    out.append((a, b, ent.category, ent.value))
    except Exception:
        pass

    # 3. Регулярный finder
    try:
        for s in find_spans(text, enabled_categories=enabled):
            out.append((s.start, s.end, s.category, s.value))
    except Exception:
        pass

    # 4. Фолбэк COMPANY (в т.ч. без кавычек)
    if "COMPANY" in enabled:
        for m in _COMPANY_FALLBACK.finditer(text):
            out.append((m.start(), m.end(), "COMPANY", m.group(0)))

    return _resolve_overlaps(out)


def _scrub(text: str, mapping: Mapping, counters: Dict[str, int],
           enabled: Set[str], mode: str, pad: bool = True) -> Tuple[str, bool]:
    spans = _detect(text, enabled)
    if not spans:
        return text, False
    result = text
    for st, en, cat, val in sorted(spans, key=lambda s: -s[0]):
        ent = _ensure_entity(mapping, counters, cat, val)
        result = result[:st] + _replacement(ent, en - st, mode, pad) + result[en:]
    return result, True


def _harden_parts(docx_bytes: bytes, mapping: Mapping, counters: Dict[str, int],
                  enabled: Set[str], mode: str) -> bytes:
    """FR-06…FR-10: колонтитулы, delText, авторы правок, alt-text, метаданные."""
    replaced: Dict[str, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        for name in zf.namelist():
            if not name.lower().endswith(".xml"):
                continue
            raw = zf.read(name)
            try:
                register_namespaces(raw)
                root = ET.fromstring(raw)
            except Exception:
                continue

            changed = False
            for el in root.iter():
                tag = el.tag.rsplit("}", 1)[-1]

                # FR-07: удалённый текст рецензирования
                if tag == "delText":
                    if el.text:
                        el.text = ""
                        changed = True
                    continue

                # FR-10: авторы правок и комментариев
                if tag in ("ins", "del", "comment"):
                    for attr in list(el.attrib):
                        if attr.rsplit("}", 1)[-1] in ("author", "initials") and el.attrib[attr]:
                            el.set(attr, "Anonymized")
                            changed = True

                # FR-09: alt-text изображений
                if tag in ("docPr", "cNvPr"):
                    for attr in ("descr", "title"):
                        val = el.get(attr)
                        if val:
                            new, ch = _scrub(val, mapping, counters, enabled, mode)
                            if ch:
                                el.set(attr, new)
                                changed = True

                # FR-06: текст колонтитулов и остаточный текст
                if tag in ("t", "instrText") and el.text:
                    new, ch = _scrub(el.text, mapping, counters, enabled, mode)
                    if ch:
                        el.text = new
                        changed = True

                                # FR-08: метаданные — всегда Anonymized, без детекции
                if tag in _META_TAGS and el.text:
                    el.text = "Anonymized"
                    changed = True

            if changed:
                replaced[name] = serialize_part(root)

    if replaced:
        docx_bytes = rebuild_zip(docx_bytes, replaced)
    return docx_bytes


# --------------------------------------------------------------------------
# Публичный API
# --------------------------------------------------------------------------
def anonymize_docx(
    docx_bytes: bytes,
    enabled: Optional[Set[str]] = None,
    redaction_mode: str = "placeholder",
) -> AnonymizeResult:
    if redaction_mode not in _VALID_MODES:
        raise ValueError(f"Неизвестный режим redaction: {redaction_mode}")
    if enabled is None:
        enabled = default_enabled_codes()
    enabled = {c if isinstance(c, str) else c.code for c in enabled}

    doc_hash = hashlib.sha256(docx_bytes).hexdigest()
    mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
    counters: Dict[str, int] = {}

    root = read_part(docx_bytes)
    paragraphs = iter_paragraphs(root)
    full_text = "\n".join(p.virtual_text for p in paragraphs)

    if not full_text.strip():
        cleaned = _harden_parts(docx_bytes, mapping, counters, enabled, redaction_mode)
        return AnonymizeResult(docx=cleaned, mapping=mapping, spans=0, preview="")

    spans = _detect(full_text, enabled)

    lookup: Dict[Tuple[str, str], MappingEntity] = {}
    for (_st, _en, cat, val) in spans:
        lookup[(cat, val)] = _ensure_entity(mapping, counters, cat, val)

    for ent in mapping.entities:
        ent.occurrences = sum(
            1 for (_a, _b, c, v) in spans
            if (c, v) == (ent.category, ent.original_value)
        ) or 1

    total = 0
    if spans:
        offsets: List[Tuple[int, int]] = []
        cur = 0
        for p in paragraphs:
            offsets.append((cur, cur + len(p.virtual_text)))
            cur += len(p.virtual_text) + 1

        for idx, paragraph in enumerate(paragraphs):
            p_start, p_end = offsets[idx]
            edits: List[Edit] = []
            for (st, en, cat, val) in spans:
                if st >= p_start and en <= p_end:
                    ent = lookup[(cat, val)]
                    edits.append(Edit(
                        start=st - p_start,
                        end=en - p_start,
                        new_text=_replacement(ent, en - st, redaction_mode),
                    ))
                    total += 1
            if edits:
                apply_edits(paragraph, edits)

        docx_bytes = rebuild_zip(docx_bytes, {MAIN_PART: serialize_part(root)})

    docx_bytes = _harden_parts(docx_bytes, mapping, counters, enabled, redaction_mode)

    preview = full_text
    for ent in sorted(mapping.entities, key=lambda e: -len(e.original_value)):
        preview = preview.replace(ent.original_value, ent.placeholder)

    return AnonymizeResult(
        docx=docx_bytes, mapping=mapping, spans=total, preview=preview
    )


def anonymize_file(
    content: bytes,
    filename: str,
    enabled: Optional[Set[str]] = None,
    redaction_mode: str = "placeholder",
) -> AnonymizeResult:
    lower = filename.lower()

    if lower.endswith(".docx"):
        return anonymize_docx(content, enabled=enabled, redaction_mode=redaction_mode)

    if lower.endswith(".doc"):
        from anonlex.doc_converter import doc_to_docx
        return anonymize_docx(
            doc_to_docx(content), enabled=enabled, redaction_mode=redaction_mode
        )

    if lower.endswith(".pdf"):
        from anonlex.pdf_anonymizer import anonymize_pdf
        out, m, sp, prev, img = anonymize_pdf(content, enabled=enabled)
        return AnonymizeResult(docx=out, mapping=m, spans=sp, preview=prev, page_image=img)

    if lower.endswith(".xlsx"):
        from anonlex.xlsx_anonymizer import anonymize_xlsx
        r = anonymize_xlsx(content, enabled=enabled)
        return AnonymizeResult(docx=r.docx, mapping=r.mapping, spans=r.spans, preview=r.preview)

    raise ValueError(f"Неподдерживаемый формат: {filename}")