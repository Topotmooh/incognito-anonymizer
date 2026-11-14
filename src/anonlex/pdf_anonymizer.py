"""PDF анонимизатор с OCR-координатами для redaction на сканах (спринт 9.5)."""
from __future__ import annotations

import base64
import hashlib
import io
import re
from pathlib import Path
from typing import List, Set, Tuple

import pymupdf
from PIL import Image
import pytesseract

from anonlex import __version__
from anonlex.categories import by_code, default_enabled_codes, get_color
from anonlex.finder import Span, find_spans
from anonlex.knowledge import extract_entities_full_text, forms_of
from anonlex.mapping import Mapping, MappingEntity

PROCESS_LOG: List[str] = []

_BL = r"(?<![А-Яа-яЁёA-Za-z0-9_])"
_BR = r"(?![А-Яа-яЁёA-Za-z0-9_])"

# Пути к Tesseract
TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]
TESSERACT_CMD = None
for _p in TESSERACT_PATHS:
    if Path(_p).exists():
        TESSERACT_CMD = _p
        break

if TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
    PROCESS_LOG.append(f"✅ Tesseract найден: {TESSERACT_CMD}")
else:
    PROCESS_LOG.append("⚠️ Tesseract не найден. OCR будет недоступен.")


def _log(msg: str) -> None:
    print(msg)
    PROCESS_LOG.append(msg)


# ---------------------------------------------------------------------------
# Извлечение текста + координат
# ---------------------------------------------------------------------------
def _extract_text_pymupdf(data: bytes) -> str:
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return "".join(page.get_text() for page in doc)
    except Exception:
        return ""


def _ocr_page_with_coords(page: pymupdf.Page, dpi: int = 150):
    """OCR страницы с возвратом (текст, список word-координат).
    Координаты в формате Tesseract: (left, top, width, height) в пикселях изображения.
    """
    pix = page.get_pixmap(dpi=dpi)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    
    # image_to_data возвращает DataFrame-подобный dict с координатами каждого слова
    data = pytesseract.image_to_data(img, lang="rus+eng", output_type=pytesseract.Output.DICT)
    
    words = []
    n = len(data["text"])
    for i in range(n):
        text = data["text"][i].strip()
        if text and data["conf"][i] > 30:  # фильтр по уверенности
            words.append({
                "text": text,
                "left": data["left"][i],
                "top": data["top"][i],
                "width": data["width"][i],
                "height": data["height"][i],
                "block_num": data["block_num"][i],
                "par_num": data["par_num"][i],
                "line_num": data["line_num"][i],
                "word_num": data["word_num"][i],
            })
    
    # Собираем текст построчно
    text = pytesseract.image_to_string(img, lang="rus+eng")
    return text, words, pix.width, pix.height


def extract_text_from_pdf(data: bytes) -> str:
    """Многоуровневое извлечение текста."""
    if not data or data[:5] != b"%PDF-":
        return ""

    # Уровень 1: PyMuPDF
    text = _extract_text_pymupdf(data)
    if text.strip():
        _log("✅ Текст извлечён через PyMuPDF (текстовый слой)")
        return text

    # Уровень 2: Tesseract OCR
    if TESSERACT_CMD:
        try:
            _log("⏳ Текстовый слой не найден. Запуск OCR через Tesseract...")
            text_parts = []
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                total_pages = len(doc)
                for page_num in range(total_pages):
                    page = doc[page_num]
                    page_text, _, _, _ = _ocr_page_with_coords(page, dpi=150)
                    if page_text.strip():
                        text_parts.append(page_text)
                    _log(f"📄 Страница {page_num + 1}/{total_pages}: OCR завершён")
            text = "\n".join(text_parts)
            if text.strip():
                _log("✅ Текст успешно извлечён через Tesseract OCR")
                return text
        except Exception as e:
            _log(f"❌ OCR ошибка: {e}")

    _log("❌ Текст не удалось извлечь из PDF")
    return ""


# ---------------------------------------------------------------------------
# Поиск сущностей
# ---------------------------------------------------------------------------
def _find_all_spans(text: str, enabled: Set[str]) -> List[Span]:
    spans = list(find_spans(text, enabled_categories=enabled))

    if "PERSON" in enabled or "COMPANY" in enabled:
        try:
            entities = extract_entities_full_text(text)
            for ent in entities:
                if ent.category not in enabled:
                    continue
                forms = forms_of(ent) if ent.category == "PERSON" else [ent.value]
                for form in forms:
                    if not form or len(form) < 3:
                        continue
                    pat = re.compile(_BL + re.escape(form) + _BR, re.IGNORECASE)
                    for m in pat.finditer(text):
                        spans.append(Span(m.start(), m.end(), ent.category, form))
        except Exception as e:
            _log(f"⚠️ Ошибка в knowledge.py: {e}")

    # Разрешение пересечений
    ordered = sorted(spans, key=lambda s: (s.start, -(s.end - s.start), getattr(s, "priority", 5)))
    kept = []
    last_end = -1
    for span in ordered:
        if span.start >= last_end:
            kept.append(span)
            last_end = span.end

    # PDF: голые 10 цифр → INN
    try:
        from anonlex.finder import _validate_inn
    except Exception:
        _validate_inn = None
    if _validate_inn is not None:
        fixed = []
        for s in kept:
            if s.category == "PASSPORT" and s.value.isdigit() and len(s.value) == 10 and _validate_inn(s.value):
                s = Span(s.start, s.end, "INN", s.value)
            fixed.append(s)
        kept = fixed

    return kept


# ---------------------------------------------------------------------------
# Redaction с OCR-координатами (спринт 9.5)
# ---------------------------------------------------------------------------
def _redact_with_ocr_coords(
    data: bytes,
    entities: List[MappingEntity],
    dpi: int = 150,
) -> Tuple[bytes, int]:
    """Накладывает чёрные плашки на скан-PDF по OCR-координатам."""
    doc = pymupdf.open(stream=data, filetype="pdf")
    total_spans = 0

    for page_num in range(len(doc)):
        page = doc[page_num]
        page_text, words, img_w, img_h = _ocr_page_with_coords(page, dpi=dpi)
        
        # Коэффициенты масштабирования: OCR-координаты в пикселях изображения,
        # а PyMuPDF работает в пунктах (1 пункт = 1/72 дюйма)
        # pix.width/height — в пикселях, page.rect.width/height — в пунктах
        scale_x = page.rect.width / img_w
        scale_y = page.rect.height / img_h

        for ent in entities:
            # Ищем все вхождения original_value в OCR-словах страницы
            target = ent.original_value
            target_words = target.split()
            
            # Скользящее окно по словам
            for i in range(len(words) - len(target_words) + 1):
                candidate_words = [words[i + j]["text"] for j in range(len(target_words))]
                candidate_text = " ".join(candidate_words)
                
                # Нечёткое сравнение (OCR может ошибаться)
                if _fuzzy_match(target, candidate_text, threshold=0.7):
                    # Вычисляем bounding box всей фразы
                    first = words[i]
                    last = words[i + len(target_words) - 1]
                    
                    left = first["left"]
                    top = first["top"]
                    right = last["left"] + last["width"]
                    bottom = max(w["top"] + w["height"] for w in words[i:i + len(target_words)])
                    
                    # Конвертируем в координаты PyMuPDF
                    rect = pymupdf.Rect(
                        left * scale_x,
                        top * scale_y,
                        right * scale_x,
                        bottom * scale_y,
                    )
                    
                    # Добавляем небольшой padding
                    rect = rect + pymupdf.Rect(-2, -2, 2, 2)
                    
                    page.add_redact_annot(
                        rect,
                        text=ent.placeholder,
                        fill=(0, 0, 0),
                        text_color=(1, 1, 1),
                        fontsize=8,
                    )
                    total_spans += 1

        try:
            page.apply_redactions()
        except Exception as e:
            _log(f"⚠️ Redaction страница {page_num + 1}: {e}")

    output_bytes = doc.tobytes(garbage=4, deflate=True)
    doc.close()
    return output_bytes, total_spans


def _fuzzy_match(s1: str, s2: str, threshold: float = 0.7) -> bool:
    """Нечёткое сравнение строк (для OCR-ошибок)."""
    s1, s2 = s1.lower().strip(), s2.lower().strip()
    if s1 == s2:
        return True
    if len(s1) < 3 or len(s2) < 3:
        return False
    # Простое сравнение по первым символам + длина
    common = sum(1 for a, b in zip(s1, s2) if a == b)
    max_len = max(len(s1), len(s2))
    return common / max_len >= threshold


# ---------------------------------------------------------------------------
# Главная функция
# ---------------------------------------------------------------------------
def anonymize_pdf(
    data: bytes,
    enabled: Set[str] = None,
) -> Tuple[bytes, Mapping, int, str, str]:
    PROCESS_LOG.clear()
    if enabled is None:
        enabled = default_enabled_codes()

    file_hash = hashlib.sha256(data).hexdigest()
    mapping = Mapping(file_sha256=file_hash, engine_version=__version__)

    # 1. Извлекаем текст
    text = extract_text_from_pdf(data)
    preview_text = text[:100_000]

    if not text.strip():
        _log("⚠️ Текст пуст. Возвращаем исходный файл.")
        return data, mapping, 0, preview_text, ""

    # 2. Находим сущности
    spans = _find_all_spans(text, enabled)
    _log(f"🔍 Найдено {len(spans)} потенциальных сущностей")

    # 3. Формируем маппинг
    counters: dict = {}
    for span in spans:
        cat, val = span.category, span.value
        exists = any(e.category == cat and e.original_value == val for e in mapping.entities)
        if not exists:
            counters[cat] = counters.get(cat, 0) + 1
            try:
                prefix = by_code(cat).placeholder_prefix
            except KeyError:
                prefix = cat
            mapping.add(MappingEntity(
                category=cat,
                original_value=val,
                placeholder=f"[{prefix}_{counters[cat]}]",
                occurrences=1,
                color=get_color(cat),
            ))

    for ent in mapping.entities:
        ent.occurrences = sum(
            1 for s in spans if s.category == ent.category and s.value == ent.original_value
        ) or 1

    if not mapping.entities:
        _log("✅ Сущности не найдены.")
        return data, mapping, 0, preview_text, ""

    # 4. Redaction
    is_text_layer = bool(_extract_text_pymupdf(data).strip())
    
    if is_text_layer:
        # Текстовый PDF — обычный search_for
        _log("🔒 Применяется redaction по текстовому слою...")
        doc = pymupdf.open(stream=data, filetype="pdf")
        total_spans = 0
        for ent in mapping.entities:
            for page in doc:
                try:
                    rects = page.search_for(ent.original_value)
                    for rect in rects:
                        page.add_redact_annot(rect, text=ent.placeholder, fill=(0, 0, 0), text_color=(1, 1, 1), fontsize=9)
                        total_spans += 1
                except Exception:
                    pass
            try:
                page.apply_redactions()
            except Exception:
                pass
        output_bytes = doc.tobytes(garbage=4, deflate=True)
        doc.close()
    else:
        # Скан-PDF — redaction по OCR-координатам
        _log("🔒 Применяется redaction по OCR-координатам (скан)...")
        output_bytes, total_spans = _redact_with_ocr_coords(data, list(mapping.entities), dpi=150)

    _log(f"✅ Redaction завершена. Заменено фрагментов: {total_spans}")

    # 5. Превью первой страницы
    page_image = ""
    try:
        temp_doc = pymupdf.open(stream=output_bytes, filetype="pdf")
        if len(temp_doc) > 0:
            pix = temp_doc[0].get_pixmap(dpi=100)
            page_image = "data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode("ascii")
        temp_doc.close()
    except Exception:
        pass

    return output_bytes, mapping, total_spans, preview_text, page_image


def extract_text_from_pdf_safe(data: bytes) -> str:
    try:
        return extract_text_from_pdf(data)
    except Exception:
        return ""

# === LASTIK_PORTABLE_TESSERACT: portable copy has priority ===
def _find_tesseract():
    import os as _os, shutil as _sh, sys as _sys
    from pathlib import Path as _P
    c = []
    if getattr(_sys, "frozen", False):
        c.append(_P(_sys._MEIPASS) / "tesseract" / "tesseract.exe")
        c.append(_P(_sys.executable).parent / "tesseract" / "tesseract.exe")
    c.append(_P(__file__).resolve().parents[2] / "vendor" / "tesseract" / "tesseract.exe")
    c += [
        _P(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        _P(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        _P(_os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ]
    for x in c:
        try:
            if x.is_file():
                return str(x)
        except Exception:
            pass
    return _sh.which("tesseract")


TESSERACT_CMD = _find_tesseract()
if TESSERACT_CMD:
    try:
        import os as _os
        from pathlib import Path as _P
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
        _td = _P(TESSERACT_CMD).parent / "tessdata"
        if _td.is_dir():
            _os.environ["TESSDATA_PREFIX"] = str(_td)
        PROCESS_LOG.append("Tesseract (portable-first): " + TESSERACT_CMD)
    except Exception:
        pass
