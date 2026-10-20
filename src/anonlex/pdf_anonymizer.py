"""PDF анонимизатор с Tesseract OCR + умный поиск ФИО (все падежи и части)."""

from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path
from typing import List, Tuple

from anonlex import __version__
from anonlex.categories import by_code, default_enabled, get_color
from anonlex.finder import Span, find_spans
from anonlex.knowledge import extract_entities_full_text, forms_of
from anonlex.mapping import Mapping, MappingEntity

TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]

TESSERACT_CMD = None
for path in TESSERACT_PATHS:
    if Path(path).exists():
        TESSERACT_CMD = path
        break

if TESSERACT_CMD:
    print(f"✅ Tesseract найден: {TESSERACT_CMD}")
else:
    print("⚠️ Tesseract не найден")


def extract_text_from_pdf(data: bytes) -> str:
    """Извлекает текст из PDF. Возвращает СТРОКУ."""
    if data[:5] != b"%PDF-":
        return ""
    
    # Уровень 1: PyMuPDF (текстовый слой)
    try:
        import pymupdf
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            text = "\n".join(p.get_text() for p in doc)
            if text.strip():
                print("✅ Текст извлечён через PyMuPDF")
                return text
    except Exception as e:
        print(f"⚠️ PyMuPDF: {e}")
    
    # Уровень 2: Tesseract OCR (сканы)
    if TESSERACT_CMD:
        try:
            import pytesseract
            from PIL import Image
            import pymupdf
            
            pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
            
            text_parts = []
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                for page_num in range(len(doc)):
                    page = doc[page_num]
                    pix = page.get_pixmap(dpi=100)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    page_text = pytesseract.image_to_string(img, lang='rus+eng')
                    if page_text.strip():
                        text_parts.append(page_text)
                    print(f"📄 Страница {page_num + 1}/{len(doc)}")
            
            text = "\n".join(text_parts)
            if text.strip():
                print("✅ Текст извлечён через Tesseract OCR")
                return text
        except Exception as e:
            print(f"❌ OCR ошибка: {e}")
    
    return ""


def _find_all_spans(text: str, enabled: set) -> Tuple[List[Span], dict]:
    """
    Находит ВСЕ сущности.
    Возвращает кортеж: (список Span, словарь token_to_canonical).
    Словарь нужен, чтобы "Натальи" и "Александровны" маппились на тот же плейсхолдер, что и "Стражковой".
    """
    spans = []
    
    # 1. Regex-поиск (ИНН, КПП, ОГРН, БИК, счета, email, телефоны)
    spans.extend(find_spans(text, enabled))
    
    # 2. Умный поиск ФИО и компаний
    token_to_canonical = {}
    
    if "PERSON" in enabled or "COMPANY" in enabled:
        entities = extract_entities_full_text(text)
        
        for entity in entities:
            if entity.category not in enabled:
                continue
            
            canonical = entity.value
            
            # Добавляем все сгенерированные формы в словарь маппинга
            for form in forms_of(entity):
                if len(form) >= 3:
                    token_to_canonical[form.casefold()] = canonical
            
            # Для ФИО: дополнительно маппим каждое слово отдельно, чтобы ловить любые падежи
            if entity.category == "PERSON":
                for token in canonical.split():
                    if len(token) >= 3:
                        token_to_canonical[token.casefold()] = canonical
                        
                        # Ищем это слово в тексте и добавляем как Span
                        pattern = r"(?<!\w)" + re.escape(token) + r"(?!\w)"
                        for match in re.finditer(pattern, text, re.IGNORECASE):
                            spans.append(Span(
                                match.start(), match.end(),
                                entity.category, match.group(0)
                            ))
            
            # Также ищем полные формы в тексте
            for form in forms_of(entity):
                if len(form) >= 3:
                    pattern = r"(?<!\w)" + re.escape(form) + r"(?!\w)"
                    for match in re.finditer(pattern, text, re.IGNORECASE):
                        spans.append(Span(
                            match.start(), match.end(),
                            entity.category, match.group(0)
                        ))
    
    return spans, token_to_canonical


def _resolve(spans: List[Span]) -> List[Span]:
    """Оставляет непересекающиеся спаны (приоритет: раньше начавшийся, затем более длинный)."""
    ordered = sorted(spans, key=lambda s: (s.start, -(s.end - s.start)))
    kept = []
    last_end = -1
    for span in ordered:
        if span.start >= last_end:
            kept.append(span)
            last_end = span.end
    return kept


def anonymize_pdf(data: bytes, enabled: set = None) -> Tuple[bytes, Mapping, int]:
    """Анонимизирует PDF. Возвращает (data, mapping, spans_count)."""
    if enabled is None:
        enabled = {c.code for c in default_enabled()}
        enabled.add("PERSON")    # Гарантированно включаем ФИО
        enabled.add("COMPANY")   # Гарантированно включаем компании
    
    if data[:5] != b"%PDF-":
        raise ValueError("Файл не является валидным PDF")
    
    text = extract_text_from_pdf(data)
    
    if not text.strip():
        mapping = Mapping(file_sha256=hashlib.sha256(data).hexdigest(), engine_version=__version__)
        return data, mapping, 0
    
    # Находим все сущности + получаем карту маппинга токенов к каноническим значениям
    spans, token_to_canonical = _find_all_spans(text, enabled)
    spans = _resolve(spans)
    
    print(f"🔍 Найдено {len(spans)} фрагментов для замены в PDF")
    
    mapping = Mapping(file_sha256=hashlib.sha256(data).hexdigest(), engine_version=__version__)
    registry = {}
    
    for span in spans:
        matched_lower = span.value.casefold()
        
        # КЛЮЧЕВОЙ МОМЕНТ: получаем каноническое значение (например, "Стражкова Наталья Александровна")
        # даже если совпало только слово "Натальи"
        canonical = token_to_canonical.get(matched_lower, matched_lower)
        key = canonical.casefold()
        
        if key not in registry:
            index = sum(1 for item in registry.values() if item[0] == span.category) + 1
            placeholder = f"[{by_code(span.category).placeholder_prefix}_{index}]"
            registry[key] = (span.category, placeholder, canonical, 0)
        
        cat, placeholder, original, count = registry[key]
        registry[key] = (cat, placeholder, original, count + 1)
    
    for key, (category, placeholder, original, occurrences) in registry.items():
        mapping.add(MappingEntity(
            category=category,
            original_value=original,
            placeholder=placeholder,
            occurrences=occurrences,
            color=get_color(category),
        ))
    
    return data, mapping, len(spans)