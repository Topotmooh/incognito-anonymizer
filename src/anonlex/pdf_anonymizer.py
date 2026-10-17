"""Анонимизация PDF с текстовым слоем (спринт 5c, ADR-011).

Подход MVP: страница пересобирается целиком — старое содержимое
закрашивается redaction-аннотацией, новый текст с плейсхолдерами
вставляется кириллическим CJK-шрифтом. Форматирование сохраняется
приближённо; скан-PDF не поддерживаются.

Используется pymupdf (fitz API deprecated в PyMuPDF >= 1.24).
"""

from __future__ import annotations

import hashlib
import io
import re
from typing import Dict, List, Tuple

import pymupdf  # PyMuPDF (fitz API deprecated)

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

_FONT = "china-s"  # встроенный CJK-шрифт PyMuPDF: покрывает кириллицу без файлов шрифтов


def anonymize_pdf(data: bytes) -> Tuple[bytes, Mapping, int]:
    """Анонимизирует PDF с текстовым слоем.

    Возвращает: (новый PDF, маппинг, количество замен).
    """
    doc = pymupdf.open(stream=data, filetype="pdf")
    texts = [page.get_text() for page in doc]

    # Поиск блока реквизитов и сущностей-знаний
    start, end = find_requisites_block(texts)
    knowledge = extract_entities(texts[start:end])

    # Регистр плейсхолдеров: (category, key) -> [placeholder, canonical, count]
    registry: Dict[Tuple[str, str], List] = {}
    total_spans = 0

    for page in doc:
        text = page.get_text()

        enabled = {c.code for c in default_enabled()}
        spans = list(find_spans(text, enabled))
        for entity in knowledge:
            if entity.category not in enabled:
                continue
            for form in forms_of(entity):
                for match in re.finditer(re.escape(form), text, re.IGNORECASE):
                    spans.append(Span(match.start(), match.end(), entity.category, match.group(0)))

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

        # Создание замен
        edits: List[Tuple[int, int, str]] = []
        for span in kept:
            token = (span.category, span.value.casefold())
            if token not in registry:
                index = sum(1 for cat, _ in registry if cat == span.category) + 1
                prefix = _PLACEHOLDER_PREFIXES.get(span.category, "ТЕКСТ")
                registry[token] = [f"[{prefix}_{index}]", span.value, 0]
            registry[token][2] += 1
            edits.append((span.start, span.end, registry[token][0]))

        # Текст страницы с заменами
        new_text = text
        for start_pos, end_pos, replacement in sorted(edits, key=lambda x: x[0], reverse=True):
            new_text = new_text[:start_pos] + replacement + new_text[end_pos:]

        # Пересборка страницы: закрашиваем всё старое содержимое
        page.add_redact_annot(page.rect, fill=(1, 1, 1))
        page.apply_redactions()

        # Вставляем новый текст построчно кириллическим шрифтом
        y = 72.0
        for line in new_text.splitlines():
            if y > page.rect.height - 36:
                break  # переполнение страницы: для MVP обрезаем
            if line.strip():
                page.insert_text((72, y), line, fontname=_FONT, fontsize=10)
            y += 14

        total_spans += len(edits)

    # Маппинг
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

    output = io.BytesIO()
    doc.save(output)
    doc.close()
    return output.getvalue(), mapping, total_spans