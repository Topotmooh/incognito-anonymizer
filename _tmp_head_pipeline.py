"""Сквозной пайплайн анонимизации: файл → файл + маппинг."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from anonlex import __version__
from anonlex.categories import by_code, default_enabled, get_color
from anonlex.finder import Span, find_spans
from anonlex.knowledge import (
    extract_entities,
    extract_entities_full_text,
    find_requisites_block,
    forms_of,
)
from anonlex.mapping import Mapping, MappingEntity
from anonlex.parser import (
    Edit,
    apply_edits,
    iter_paragraphs,
    read_part,
    rebuild_zip,
    serialize_part,
)

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_DELTEXT = f"{{{W_NS}}}delText"
_AUTHOR = f"{{{W_NS}}}author"

MAIN_PART = "word/document.xml"
CORE_PROPS = "docProps/core.xml"
APP_PROPS = "docProps/app.xml"
_METADATA_FIELDS = ("dc:creator", "cp:lastModifiedBy")
_KNOWLEDGE_CATEGORIES = frozenset({"PERSON", "COMPANY"})
_PROCESS_PARTS = re.compile(r"^word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$")


@dataclass
class AnonymizeResult:
    docx: bytes
    mapping: Mapping
    spans: int


def _resolve(spans: List[Span]) -> List[Span]:
    ordered = sorted(spans, key=lambda s: (s.start, -(s.end - s.start)))
    kept: List[Span] = []
    last_end = -1
    for span in ordered:
        if span.start >= last_end:
            kept.append(span)
            last_end = span.end
    return kept


def _placeholder_for(registry: Dict[Tuple[str, str], List], category: str, key: str) -> Tuple[str, str]:
    token = (category, key)
    if token not in registry:
        index = sum(1 for cat, _ in registry if cat == category) + 1
        placeholder = f"[{by_code(category).placeholder_prefix}_{index}]"
        registry[token] = [placeholder, key, 0]
    return token


def _strip_deltext(root: ET.Element) -> None:
    for parent in root.iter():
        for child in list(parent):
            if child.tag == _DELTEXT:
                parent.remove(child)


def _anonymize_authors(root: ET.Element) -> None:
    for el in root.iter():
        if _AUTHOR in el.attrib:
            el.set(_AUTHOR, "Anonymized")


def _anonymize_alttext(
    root: ET.Element,
    enabled_set: Set[str],
    registry: Dict[Tuple[str, str], List],
) -> int:
    replaced = 0
    for el in root.iter():
        descr = el.get("descr")
        if not descr:
            continue
        spans = _resolve(list(find_spans(descr, enabled_set)))
        if not spans:
            continue
        new_text = descr
        for span in sorted(spans, key=lambda s: s.start, reverse=True):
            key = span.value.casefold()
            token = _placeholder_for(registry, span.category, key)
            registry[token][2] += 1
            new_text = new_text[: span.start] + registry[token][0] + new_text[span.end :]
            replaced += 1
        el.set("descr", new_text)
    return replaced


def anonymize_docx(data: bytes, enabled: Optional[Set[str]] = None) -> AnonymizeResult:
    enabled_set = (
        set(enabled) if enabled is not None else {c.code for c in default_enabled()}
    )

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        part_names = [n for n in names if _PROCESS_PARTS.match(n)]
        roots: Dict[str, ET.Element] = {n: ET.fromstring(zf.read(n)) for n in part_names}
        if MAIN_PART not in roots:
            roots[MAIN_PART] = read_part(data)

    for root in roots.values():
        _strip_deltext(root)
        _anonymize_authors(root)

    main_paragraphs = iter_paragraphs(roots[MAIN_PART])
    main_texts = [p.virtual_text for p in main_paragraphs]
    start, end = find_requisites_block(main_texts)
    
    knowledge = extract_entities(main_texts[start:end])
    
    full_text = "\n".join(main_texts)
    full_text_entities = extract_entities_full_text(full_text)
    
    seen_keys = {(e.category, e.key) for e in knowledge}
    for entity in full_text_entities:
        if (entity.category, entity.key) not in seen_keys:
            knowledge.append(entity)
            seen_keys.add((entity.category, entity.key))

    lookup: Dict[Tuple[str, str], str] = {}
    for entity in knowledge:
        for form in forms_of(entity):
            lookup[(entity.category, form.casefold())] = entity.key

    registry: Dict[Tuple[str, str], List] = {}
    total_spans = 0

    for root in roots.values():
        for paragraph in iter_paragraphs(root):
            text = paragraph.virtual_text
            spans = list(find_spans(text, enabled_set))
            
            for entity in knowledge:
                if entity.category not in enabled_set:
                    continue
                for form in forms_of(entity):
                    pattern = r"(?<!\w)" + re.escape(form) + r"(?!\w)"
                    for match in re.finditer(pattern, text, re.IGNORECASE):
                        spans.append(Span(match.start(), match.end(), entity.category, match.group(0)))
            
            spans = _resolve(spans)
            if not spans:
                continue

            edits: List[Edit] = []
            for span in spans:
                if span.category in _KNOWLEDGE_CATEGORIES:
                    key = lookup.get((span.category, span.value.casefold()), span.value.casefold())
                else:
                    key = span.value.casefold()
                
                token = _placeholder_for(registry, span.category, key)
                
                if registry[token][1] == key:
                    registry[token][1] = span.value
                    
                registry[token][2] += 1
                edits.append(Edit(span.start, span.end, registry[token][0]))

            apply_edits(paragraph, edits)
            total_spans += len(edits)

        total_spans += _anonymize_alttext(root, enabled_set, registry)

    mapping = Mapping(file_sha256=hashlib.sha256(data).hexdigest(), engine_version=__version__)
    for (category, _key), (placeholder, canonical, occurrences) in registry.items():
        mapping.add(MappingEntity(
            category=category,
            original_value=canonical,
            placeholder=placeholder,
            occurrences=occurrences,
            color=get_color(category),
        ))

    replaced = {part: serialize_part(root) for part, root in roots.items()}

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        if CORE_PROPS in zf.namelist():
            raw = zf.read(CORE_PROPS).decode("utf-8")
            for field in _METADATA_FIELDS:
                raw = re.sub(rf"<{field}>.*?</{field}>", f"<{field}>Anonymized</{field}>", raw, flags=re.S)
            replaced[CORE_PROPS] = raw.encode("utf-8")
        if APP_PROPS in zf.namelist():
            raw = zf.read(APP_PROPS).decode("utf-8")
            raw = re.sub(r"<Company>.*?</Company>", "<Company>Anonymized</Company>", raw, flags=re.S)
            replaced[APP_PROPS] = raw.encode("utf-8")

    return AnonymizeResult(rebuild_zip(data, replaced), mapping, total_spans)


def anonymize_file(data: bytes, filename: str = "document.docx") -> AnonymizeResult:
    """Анонимизирует файл (.docx, .doc или .pdf)."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        try:
            from anonlex.pdf_anonymizer import anonymize_pdf
            # anonymize_pdf возвращает 3 значения: (data, mapping, spans)
            pdf_bytes, mapping, spans = anonymize_pdf(data)
            return AnonymizeResult(pdf_bytes, mapping, spans)
        except ValueError as e:
            raise ValueError(str(e))
        except Exception as e:
            print(f"❌ Ошибка обработки PDF: {e}")
            import traceback
            traceback.print_exc()
            raise RuntimeError(f"Не удалось обработать PDF: {e}")
    if lower.endswith(".doc"):
        from anonlex.doc_converter import doc_to_docx
        data = doc_to_docx(data)
    return anonymize_docx(data)
