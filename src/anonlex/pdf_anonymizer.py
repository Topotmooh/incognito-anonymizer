"""Анонимизация PDF: настоящая redaction через PyMuPDF.

Контракты:
- enabled по умолчанию = default_enabled_codes() (КОДЫ, не объекты Category)
- возврат кортежа из 5 значений: (bytes, Mapping, spans, preview, page_image)
- поиск всех форм ФИО, а не только канонического значения
- «голые» 10 цифр, валидные как ИНН, относятся к ИНН (метки в PDF теряются)
"""
from __future__ import annotations

import base64
import hashlib
import re
from typing import Dict, List, Optional, Set, Tuple

import fitz

from anonlex.categories import by_code, default_enabled_codes, get_color
from anonlex.finder import find_spans
from anonlex.mapping import Mapping, MappingEntity

PROCESS_LOG: List[str] = []

_BL = r"(?<![А-Яа-яЁёA-Za-z0-9_])"
_BR = r"(?![А-Яа-яЁёA-Za-z0-9_])"

# (start, end, category, canonical_value, surface_text)
Detected = Tuple[int, int, str, str, str]


def _person_key(value: str) -> str:
    try:
        from anonlex.knowledge import normalize_person
        return normalize_person(value)
    except Exception:
        return " ".join(value.lower().split())


def _normalize_codes(enabled) -> Set[str]:
    return {c if isinstance(c, str) else getattr(c, "code", str(c)) for c in enabled}


def _detect(text: str, enabled: Set[str]) -> List[Detected]:
    """Все источники: словарь → knowledge (все формы) → finder."""
    out: List[Detected] = []
    if not text or not text.strip():
        return out

    # 1. Словарь организации — высший приоритет
    try:
        from anonlex.org_dict import find_org_spans
        for s in find_org_spans(text, enabled):
            out.append((s.start, s.end, s.category, s.value, s.value))
    except Exception as exc:
        PROCESS_LOG.append(f"org_dict: {exc}")

    # 2. База знаний: каноническое значение + все поверхностные формы
    try:
        from anonlex.knowledge import extract_entities_full_text, forms_of
        for ent in extract_entities_full_text(text):
            if ent.category not in enabled:
                continue
            for form in forms_of(ent):
                if not form or len(form) < 3:
                    continue
                for m in re.compile(_BL + re.escape(form) + _BR).finditer(text):
                    out.append((m.start(), m.end(), ent.category, ent.value, form))
    except Exception as exc:
        PROCESS_LOG.append(f"knowledge: {exc}")

    # 3. Регулярный finder
    try:
        for s in find_spans(text, enabled_categories=enabled):
            out.append((s.start, s.end, s.category, s.value, s.value))
    except Exception as exc:
        PROCESS_LOG.append(f"finder: {exc}")

    # PDF: кириллические метки часто теряются при извлечении (helv и др. шрифты).
    # «Голые» 10 цифр, валидные как ИНН, относим к ИНН, а не к паспорту.
    try:
        from anonlex.finder import _validate_inn
    except Exception:
        _validate_inn = None
    if _validate_inn is not None:
        fixed: List[Detected] = []
        for st, en, cat, canonical, surface in out:
            if (
                cat == "PASSPORT"
                and surface.isdigit()
                and len(surface) == 10
                and _validate_inn(surface)
            ):
                cat, canonical = "INN", surface
            fixed.append((st, en, cat, canonical, surface))
        out = fixed

    # Разрешение пересечений: раньше начался / длиннее — побеждает
    ordered = sorted(out, key=lambda s: (s[0], -(s[1] - s[0])))
    kept: List[Detected] = []
    last_end = -1
    for item in ordered:
        if item[0] >= last_end:
            kept.append(item)
            last_end = item[1]
    return kept


def anonymize_pdf(
    pdf_bytes: bytes,
    mapping: Optional[Mapping] = None,
    enabled: Optional[Set[str]] = None,
) -> Tuple[bytes, Mapping, int, str, str]:
    """Анонимизирует PDF. Возвращает (bytes, mapping, spans, preview, page_image)."""
    PROCESS_LOG.clear()

    if enabled is None:
        enabled = default_enabled_codes()
    enabled = _normalize_codes(enabled)

    doc_hash = hashlib.sha256(pdf_bytes).hexdigest()
    if mapping is None:
        mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
    elif not mapping.file_sha256:
        mapping.file_sha256 = doc_hash

    # --- Извлечение текста -------------------------------------------------
    try:
        probe = fitz.open(stream=pdf_bytes, filetype="pdf")
        full_text = "\n".join(page.get_text() for page in probe)
        probe.close()
    except Exception as exc:
        PROCESS_LOG.append(f"open failed: {exc}")
        return pdf_bytes, mapping, 0, "", ""

    # --- Детекция и построение маппинга ------------------------------------
    counters: Dict[str, int] = {}
    for e in mapping.entities:
        counters[e.category] = counters.get(e.category, 0) + 1

    # (category, canonical) -> множество поверхностных форм для поиска
    surfaces: Dict[Tuple[str, str], Set[str]] = {}

    for _st, _en, cat, canonical, surface in _detect(full_text, enabled):
        hit = None
        for e in mapping.entities:
            if e.category != cat:
                continue
            if e.original_value == canonical or (
                cat == "PERSON"
                and _person_key(e.original_value) == _person_key(canonical)
            ):
                hit = e
                break

        if hit is None:
            counters[cat] = counters.get(cat, 0) + 1
            try:
                prefix = by_code(cat).placeholder_prefix
            except KeyError:
                PROCESS_LOG.append(f"unknown category: {cat}")
                continue
            hit = MappingEntity(
                category=cat,
                original_value=canonical,
                placeholder=f"[{prefix}_{counters[cat]}]",
                occurrences=1,
                color=get_color(cat),
            )
            mapping.add(hit)
        else:
            hit.occurrences += 1

        key = (hit.category, hit.original_value)
        surfaces.setdefault(key, set()).add(surface)
        surfaces[key].add(hit.original_value)

    if not mapping.entities:
        return pdf_bytes, mapping, 0, full_text, ""

    # --- Настоящая redaction ----------------------------------------------
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total = 0

    for page in doc:
        claimed: Set[Tuple[int, int, int, int]] = set()

        for ent in mapping.entities:
            if ent.category not in enabled:
                continue

            terms = surfaces.get((ent.category, ent.original_value), {ent.original_value})
            # длинные формы первыми, чтобы не резать ФИО по частям
            for term in sorted(terms, key=len, reverse=True):
                if not term or not term.strip():
                    continue
                try:
                    rects = page.search_for(term)
                except Exception as exc:
                    PROCESS_LOG.append(f"search_for({term!r}): {exc}")
                    continue

                for rect in rects:
                    key = (
                        round(rect.x0, 1), round(rect.y0, 1),
                        round(rect.x1, 1), round(rect.y1, 1),
                    )
                    if key in claimed:
                        continue
                    claimed.add(key)
                    page.add_redact_annot(
                        rect,
                        text=ent.placeholder,
                        fill=(0, 0, 0),
                        text_color=(1, 1, 1),
                        fontsize=9,
                    )
                    total += 1

        try:
            page.apply_redactions()
        except Exception as exc:
            PROCESS_LOG.append(f"apply_redactions: {exc}")

    output_bytes = doc.tobytes(garbage=4, deflate=True)
    doc.close()

    # --- Preview и превью-картинка ----------------------------------------
    preview = full_text
    page_image = ""
    try:
        out_doc = fitz.open(stream=output_bytes, filetype="pdf")
        preview = "\n".join(page.get_text() for page in out_doc)
        if len(out_doc) > 0:
            pix = out_doc[0].get_pixmap(dpi=120)
            page_image = "data:image/png;base64," + base64.b64encode(
                pix.tobytes("png")
            ).decode("ascii")
        out_doc.close()
    except Exception as exc:
        PROCESS_LOG.append(f"preview: {exc}")

    return output_bytes, mapping, total, preview, page_image


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Извлекает текст из PDF. При ошибке — пустая строка."""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        return text
    except Exception:
        return ""