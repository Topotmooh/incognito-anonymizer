"""Анонимизация PDF."""
from __future__ import annotations

import base64
import hashlib
from typing import List, Optional, Set, Tuple

import fitz

from anonlex.categories import by_code, default_enabled, get_color
from anonlex.finder import find_spans
from anonlex.mapping import Mapping, MappingEntity

PROCESS_LOG: List[str] = []

def anonymize_pdf(
    pdf_bytes: bytes,
    mapping: Optional[Mapping] = None,
    enabled: Optional[Set[str]] = None,
) -> Tuple[bytes, Mapping, int, str, str]:
    PROCESS_LOG.clear()
    if enabled is None:
        enabled = default_enabled()
    
    doc_hash = hashlib.sha256(pdf_bytes).hexdigest()
    
    try:
        doc_check = fitz.open(stream=pdf_bytes, filetype="pdf")
        full_text = "\n".join(page.get_text() for page in doc_check)
        doc_check.close()
        if not full_text or not full_text.strip():
            empty_mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
            return pdf_bytes, empty_mapping, 0, "", ""
    except Exception:
        empty_mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
        return pdf_bytes, empty_mapping, 0, "", ""

    if mapping is None:
        mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
        spans = find_spans(full_text, enabled_categories=enabled)
        for span in spans:
            existing = next((e for e in mapping.entities if e.category == span.category and e.original_value == span.value), None)
            if existing:
                existing.occurrences += 1
            else:
                index = sum(1 for e in mapping.entities if e.category == span.category) + 1
                cat = by_code(span.category)
                placeholder = f"[{cat.placeholder_prefix}_{index}]"
                entity = MappingEntity(
                    category=span.category,
                    original_value=span.value,
                    placeholder=placeholder,
                    occurrences=1,
                    color=get_color(span.category),
                )
                mapping.add(entity)

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_spans = 0

    for page in doc:
        for entity in mapping.entities:
            if entity.category not in enabled:
                continue
            needle = entity.original_value
            if not needle or not needle.strip():
                continue
            try:
                rects = page.search_for(needle)
                for rect in rects:
                    page.add_redact_annot(
                        rect,
                        text=entity.placeholder,
                        fill=(0, 0, 0),
                        text_color=(1, 1, 1),
                        fontsize=10,
                    )
                    total_spans += 1
            except Exception:
                pass
        try:
            page.apply_redactions()
        except Exception:
            pass

    output_bytes = doc.tobytes(garbage=4, deflate=True)
    doc.close()
    
    preview_text = full_text
    for entity in mapping.entities:
        preview_text = preview_text.replace(entity.original_value, entity.placeholder)
    
    page_image = ""
    try:
        doc_img = fitz.open(stream=output_bytes, filetype="pdf")
        if len(doc_img) > 0:
            pix = doc_img[0].get_pixmap(dpi=150)
            page_image = f"data:image/png;base64,{base64.b64encode(pix.tobytes('png')).decode('ascii')}"
        doc_img.close()
    except Exception:
        pass
    
    return output_bytes, mapping, total_spans, preview_text, page_image

def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        return text
    except Exception:
        return ""