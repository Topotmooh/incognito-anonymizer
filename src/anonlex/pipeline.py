"""Сквозной пайплайн анонимизации: файл → файл + маппинг (спринты 3b + 5c + 5e).

Поддерживает .docx (stdlib-парсер), .pdf с текстовым слоем (PyMuPDF, ADR-011)
и legacy .doc (конвертация во .docx внешним бэкендом, спринт 5e).
Функция anonymize_file определяет формат по расширению и делегирует.
"""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from anonlex import __version__
from anonlex.categories import by_code, default_enabled
from anonlex.finder import Span, find_spans
from anonlex.knowledge import extract_entities, find_requisites_block, forms_of
from anonlex.mapping import Mapping, MappingEntity
from anonlex.parser import (
    Edit,
    apply_edits,
    iter_paragraphs,
    read_part,
    rebuild_zip,
    serialize_part,
)

MAIN_PART = "word/document.xml"
CORE_PROPS = "docProps/core.xml"
_METADATA_FIELDS = ("dc:creator", "cp:lastModifiedBy")
_KNOWLEDGE_CATEGORIES = frozenset({"PERSON", "COMPANY"})


@dataclass
class AnonymizeResult:
    """Результат сквозной анонимизации."""

    docx: bytes
    mapping: Mapping
    spans: int


def _resolve(spans: List[Span]) -> List[Span]:
    """Оставляет непересекающиеся спаны: раньше начавшийся, при равном начале — длиннее."""
    ordered = sorted(spans, key=lambda s: (s.start, -(s.end - s.start)))
    kept: List[Span] = []
    last_end = -1
    for span in ordered:
        if span.start >= last_end:
            kept.append(span)
            last_end = span.end
    return kept


def anonymize_docx(data: bytes, enabled: Optional[Set[str]] = None) -> AnonymizeResult:
    """Анонимизирует .docx и возвращает новый файл плюс маппинг замен."""
    enabled_set = (
        set(enabled) if enabled is not None else {c.code for c in default_enabled()}
    )

    root = read_part(data)
    paragraphs = iter_paragraphs(root)
    texts = [p.virtual_text for p in paragraphs]

    start, end = find_requisites_block(texts)
    knowledge = extract_entities(texts[start:end])
    lookup: Dict[Tuple[str, str], str] = {}
    for entity in knowledge:
        for form in forms_of(entity):
            lookup[(entity.category, form.casefold())] = entity.key

    registry: Dict[Tuple[str, str], List] = {}  # (category, key) -> [placeholder, canonical, occurrences]
    total_spans = 0

    for paragraph, text in zip(paragraphs, texts):
        spans = list(find_spans(text, enabled_set))
        for entity in knowledge:
            if entity.category not in enabled_set:
                continue
            for form in forms_of(entity):
                for match in re.finditer(re.escape(form), text, re.IGNORECASE):
                    spans.append(Span(match.start(), match.end(), entity.category, match.group(0)))
        spans = _resolve(spans)
        if not spans:
            continue

        edits: List[Edit] = []
        for span in spans:
            if span.category in _KNOWLEDGE_CATEGORIES:
                key = lookup.get(
                    (span.category, span.value.casefold()), span.value.casefold()
                )
            else:
                key = span.value.casefold()
            token = (span.category, key)
            if token not in registry:
                index = sum(1 for cat, _ in registry if cat == span.category) + 1
                placeholder = f"[{by_code(span.category).placeholder_prefix}_{index}]"
                registry[token] = [placeholder, span.value, 0]
            registry[token][2] += 1
            edits.append(Edit(span.start, span.end, registry[token][0]))

        apply_edits(paragraph, edits)
        total_spans += len(edits)

    mapping = Mapping(
        file_sha256=hashlib.sha256(data).hexdigest(),
        engine_version=__version__,
    )
    for (category, _key), (placeholder, canonical, occurrences) in registry.items():
        mapping.add(
            MappingEntity(
                category=category,
                original_value=canonical,
                placeholder=placeholder,
                occurrences=occurrences,
            )
        )

    replaced = {MAIN_PART: serialize_part(root)}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        if CORE_PROPS in zf.namelist():
            raw = zf.read(CORE_PROPS).decode("utf-8")
            for field in _METADATA_FIELDS:
                raw = re.sub(
                    rf"<{field}>.*?</{field}>",
                    f"<{field}>Anonymized</{field}>",
                    raw,
                    flags=re.S,
                )
            replaced[CORE_PROPS] = raw.encode("utf-8")

    return AnonymizeResult(rebuild_zip(data, replaced), mapping, total_spans)


def anonymize_file(data: bytes, filename: str = "document.docx") -> AnonymizeResult:
    """Анонимизирует файл (.docx, .doc или .pdf) и возвращает результат.

    .doc сначала конвертируется в .docx внешним бэкендом (LibreOffice
    или Word через COM, спринт 5e). Результат для .doc отдаётся как .docx.
    """
    lower = filename.lower()
    if lower.endswith(".pdf"):
        from anonlex.pdf_anonymizer import anonymize_pdf

        pdf_bytes, mapping, spans = anonymize_pdf(data)
        return AnonymizeResult(pdf_bytes, mapping, spans)
    if lower.endswith(".doc"):
        from anonlex.doc_converter import doc_to_docx

        data = doc_to_docx(data)
    return anonymize_docx(data)