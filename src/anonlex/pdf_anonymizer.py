"""Анонимизация PDF с текстовым слоем (спринт 5c, ADR-011).

Использует PyMuPDF (fitz) для поиска сущностей и замены через
redaction annotations (аннотации редактирования). Это корректный
API PyMuPDF для замены текста в PDF.

Ограничение: обрабатывает только PDF с текстовым слоем (не сканы).
Форматирование сохраняется приближённо — для MVP достаточно.
"""

from __future__ import annotations

import hashlib
import io
import re
from typing import Dict, List, Tuple

import fitz  # PyMuPDF

from anonlex.categories import default_enabled
from anonlex.finder import Span, find_spans
from anonlex.knowledge import extract_entities, find_requisites_block, forms_of
from anonlex.mapping import Mapping, MappingEntity

_PLACEHOLDER_PREFIXES = {
    "INN": "ИНН",
    "OGRN": "ОГРН",
    "BIK": "БИК",
    "ACCOUNT": "СЧЁТ",
    "PASSPORT": "ПАСПОРТ",
    "IBAN": "IBAN",
    "SWIFT": "SWIFT",
    "EMAIL": "EMAIL",
    "PHONE": "ТЕЛ",
    "URL": "URL",
    "PERSON": "ФИО",
    "COMPANY": "КОМПАНИЯ",
    "KPP": "КПП",
}


def anonymize_pdf(data: bytes) -> Tuple[bytes, Mapping, int]:
    """Анонимизирует PDF с текстовым слоем через redaction annotations.

    Возвращает: (новый PDF, маппинг, количество замен).
    """
    doc = fitz.open(stream=data, filetype="pdf")
    texts = [page.get_text() for page in doc]

    # Поиск блока реквизитов
    start, end = find_requisites_block(texts)
    knowledge = extract_entities(texts[start:end])

    # Регистр плейсхолдеров: (category, key) -> [placeholder, canonical, count]
    registry: Dict[Tuple[str, str], List] = {}
    total_spans = 0

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()

        # Поиск сущностей
        enabled = {c.code for c in default_enabled()}
        spans = list(find_spans(text, enabled))

        # Добавление сущностей из блока реквизитов (все формы ФИО)
        for entity in knowledge:
            if entity.category not in enabled:
                continue
            for form in forms_of(entity):
                for match in re.finditer(re.escape(form), text, re.IGNORECASE):
                    spans.append(
                        Span(match.start(), match.end(), entity.category, match.group(0))
                    )

        # Разрешение пересечений
        spans = sorted(spans, key=lambda s: (s.start, -(s.end - s.start)))
        kept: List[Span] = []
        last_end = -1
        for span in spans:
            if span.start >= last_end:
                kept.append(span)
                last_end = span.end

        if not kept:
            continue

        # Создание замен и redaction annotations
        edits: List[Tuple[int, int, str]] = []
        for span in kept:
            key = span.value.casefold()
            token = (span.category, key)
            if token not in registry:
                index = sum(1 for cat, _ in registry if cat == span.category) + 1
                prefix = _PLACEHOLDER_PREFIXES.get(span.category, "ТЕКСТ")
                placeholder = f"[{prefix}_{index}]"
                registry[token] = [placeholder, span.value, 0]

            registry[token][2] += 1
            edits.append((span.start, span.end, registry[token][0]))

        # Применяем замены через redaction annotations
        # Для каждой замены ищем bbox текста и создаём redaction
        redactions_applied = 0
        for start_pos, end_pos, replacement in sorted(edits, key=lambda x: x[0], reverse=True):
            original_text = text[start_pos:end_pos]
            # Ищем bounding box текста на странице
            bboxes = page.search_for(original_text)
            if bboxes:
                bbox = bboxes[0]  # берём первое вхождение
                # Создаём redaction annotation
                annot = page.add_redact_annot(bbox)
                # Устанавливаем текст замены
                annot.set_info(content=replacement)
                annot.update()
                redactions_applied += 1

        # Применяем все redactions (закрашивает области и вставляет новый текст)
        if redactions_applied > 0:
            page.apply_redactions()

        total_spans += len(edits)

    # Создание маппинга
    mapping = Mapping(
        file_sha256=hashlib.sha256(data).hexdigest(),
        engine_version="0.1.0",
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

    # Сохранение PDF
    output = io.BytesIO()
    doc.save(output)
    doc.close()

    return output.getvalue(), mapping, total_spans