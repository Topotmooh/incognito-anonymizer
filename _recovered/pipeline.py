"""Основной пайплайн анонимизации документов."""
from __future__ import annotations

import hashlib
import zipfile
import xml.etree.ElementTree as ET
import io
from dataclasses import dataclass
from typing import Optional, Set

from anonlex.categories import by_code, default_enabled, get_color
from anonlex.finder import find_spans
from anonlex.knowledge import extract_entities_full_text, forms_of
from anonlex.mapping import Mapping, MappingEntity
from anonlex.parser import (
    MAIN_PART,
    Edit,
    apply_edits,
    iter_paragraphs,
    read_part,
    rebuild_zip,
    serialize_part,
)

@dataclass
class AnonymizeResult:
    docx: bytes
    mapping: Mapping
    spans: int
    preview: str = ""

def _scrub_metadata(docx_bytes: bytes, mapping: Mapping) -> bytes:
    replacements = {}
    try:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            if "docProps/core.xml" in zf.namelist():
                raw = zf.read("docProps/core.xml")
                root = ET.fromstring(raw)
                ns = {"dc": "http://purl.org/dc/elements/1.1/", "cp": "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"}
                for tag in ("dc:creator", "cp:lastModifiedBy"):
                    el = root.find(f".//{tag}", ns)
                    if el is not None and el.text:
                        for entity in mapping.entities:
                            if entity.original_value in el.text:
                                el.text = el.text.replace(entity.original_value, entity.placeholder)
                                break
                        else:
                            el.text = "Anonymized"
                replacements["docProps/core.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                
            if "docProps/app.xml" in zf.namelist():
                raw = zf.read("docProps/app.xml")
                root = ET.fromstring(raw)
                ns_ext = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
                for tag in ("Company", "Manager"):
                    el = root.find(f".//{{{ns_ext}}}{tag}")
                    if el is not None and el.text:
                        for entity in mapping.entities:
                            if entity.original_value in el.text:
                                el.text = el.text.replace(entity.original_value, entity.placeholder)
                                break
                        else:
                            el.text = "Anonymized"
                replacements["docProps/app.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                
        if replacements:
            return rebuild_zip(docx_bytes, replacements)
    except Exception:
        pass
    return docx_bytes

def _anonymize_extra_xml_parts(docx_bytes: bytes, mapping: Mapping, enabled: Set[str]) -> bytes:
    replacements = {}
    try:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            for part_name in zf.namelist():
                if not part_name.endswith(".xml"):
                    continue
                if part_name in ("word/document.xml",):
                    continue
                    
                raw = zf.read(part_name)
                try:
                    root = ET.fromstring(raw)
                except Exception:
                    continue
                    
                modified = False
                for elem in root.iter():
                    tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                    if tag in ('t', 'delText') and elem.text:
                        for entity in mapping.entities:
                            if entity.category not in enabled:
                                continue
                            if entity.original_value in elem.text:
                                elem.text = elem.text.replace(entity.original_value, entity.placeholder)
                                modified = True
                    if tag == 'docPr' and elem.get('descr'):
                        descr = elem.get('descr', '')
                        for entity in mapping.entities:
                            if entity.category not in enabled:
                                continue
                            if entity.original_value in descr:
                                descr = descr.replace(entity.original_value, entity.placeholder)
                                modified = True
                        if modified:
                            elem.set('descr', descr)
                    if tag == 'ins' and elem.get('author'):
                        author = elem.get('author', '')
                        for entity in mapping.entities:
                            if entity.category not in enabled:
                                continue
                            if entity.original_value in author:
                                author = author.replace(entity.original_value, entity.placeholder)
                                modified = True
                        if modified:
                            elem.set('author', author)
                if modified:
                    replacements[part_name] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        if replacements:
            return rebuild_zip(docx_bytes, replacements)
    except Exception:
        pass
    return docx_bytes

def anonymize_docx(
    docx_bytes: bytes,
    enabled: Optional[Set[str]] = None,
    redaction_mode: str = "placeholder",
) -> AnonymizeResult:
    if enabled is None:
        enabled = default_enabled()
    
    root = read_part(docx_bytes)
    paragraphs = iter_paragraphs(root)
    full_text = "\n".join(p.virtual_text for p in paragraphs)
    
    doc_hash = hashlib.sha256(docx_bytes).hexdigest()
    
    if not full_text or not full_text.strip():
        empty_mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
        result_bytes = _scrub_metadata(docx_bytes, empty_mapping)
        return AnonymizeResult(docx=result_bytes, mapping=empty_mapping, spans=0, preview="")
    
    spans = find_spans(full_text, enabled_categories=enabled)
    
    if not spans:
        empty_mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
        result_bytes = _scrub_metadata(docx_bytes, empty_mapping)
        return AnonymizeResult(docx=result_bytes, mapping=empty_mapping, spans=0, preview=full_text)
    
    mapping = Mapping(file_sha256=doc_hash, engine_version="1.0.0")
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
    
    paragraph_offsets = []
    current_offset = 0
    for p in paragraphs:
        paragraph_offsets.append((current_offset, current_offset + len(p.virtual_text)))
        current_offset += len(p.virtual_text) + 1
    
    total_replacements = 0
    for p_idx, paragraph in enumerate(paragraphs):
        p_start, p_end = paragraph_offsets[p_idx]
        p_edits = []
        for span in spans:
            if span.start >= p_start and span.end <= p_end:
                entity = next((e for e in mapping.entities if e.category == span.category and e.original_value == span.value), None)
                if entity:
                    if redaction_mode in ("mask", "black_blocks"):
                        replacement = "█" * len(entity.original_value)
                    else:
                        replacement = entity.placeholder
                else:
                    replacement = f"[{span.category}_?]"
                
                local_start = span.start - p_start
                local_end = span.end - p_start
                p_edits.append(Edit(start=local_start, end=local_end, new_text=replacement))
                total_replacements += 1
        if p_edits:
            apply_edits(paragraph, p_edits)
    
    new_xml = serialize_part(root)
    result_bytes = rebuild_zip(docx_bytes, {MAIN_PART: new_xml})
    
    result_bytes = _scrub_metadata(result_bytes, mapping)
    result_bytes = _anonymize_extra_xml_parts(result_bytes, mapping, enabled)
    
    preview = full_text
    for entity in mapping.entities:
        preview = preview.replace(entity.original_value, entity.placeholder)
        
    return AnonymizeResult(docx=result_bytes, mapping=mapping, spans=total_replacements, preview=preview)

def anonymize_file(
    content: bytes,
    filename: str,
    enabled: Optional[Set[str]] = None,
    redaction_mode: str = "placeholder",
) -> AnonymizeResult:
    lower_name = filename.lower()
    if lower_name.endswith(".docx"):
        return anonymize_docx(content, enabled=enabled, redaction_mode=redaction_mode)
    elif lower_name.endswith(".doc"):
        from anonlex.doc_converter import doc_to_docx
        docx_bytes = doc_to_docx(content)
        return anonymize_docx(docx_bytes, enabled=enabled, redaction_mode=redaction_mode)
    elif lower_name.endswith(".pdf"):
        from anonlex.pdf_anonymizer import anonymize_pdf
        out_bytes, out_mapping, out_spans, out_preview, _ = anonymize_pdf(content, enabled=enabled)
        return AnonymizeResult(docx=out_bytes, mapping=out_mapping, spans=out_spans, preview=out_preview)
    elif lower_name.endswith(".xlsx"):
        from anonlex.xlsx_anonymizer import anonymize_xlsx
        result = anonymize_xlsx(content, enabled=enabled)
        return AnonymizeResult(docx=result.docx, mapping=result.mapping, spans=result.spans, preview=result.preview)
    else:
        raise ValueError(f"Неподдерживаемый формат: {filename}")