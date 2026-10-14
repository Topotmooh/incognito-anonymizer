"""Единые коды ошибок API (трассировка ТЗ UC-4, docs/11)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile

from anonlex.doc_converter import DocConversionError

INVALID_FORMAT = "INVALID_FORMAT"
FILE_TOO_LARGE = "FILE_TOO_LARGE"
UNSUPPORTED_TYPE = "UNSUPPORTED_TYPE"
CONVERSION_FAILED = "CONVERSION_FAILED"
UNAUTHORIZED = "UNAUTHORIZED"
INTERNAL_ERROR = "INTERNAL_ERROR"

_MESSAGES = {
    INVALID_FORMAT: "Файл повреждён или защищён паролем: чтение невозможно.",
    FILE_TOO_LARGE: "Файл больше 20 МБ. Лимит будет поднят до 50 МБ после perf-тестов.",
    UNSUPPORTED_TYPE: "Формат не поддерживается: нужны .docx, .doc или .pdf с текстовым слоем.",
    CONVERSION_FAILED: "Не удалось конвертировать .doc: на сервере нужны LibreOffice или MS Word.",
    UNAUTHORIZED: "Сессия истекла: войдите заново.",
    INTERNAL_ERROR: "Внутренняя ошибка обработки: смотрите журнал сервера.",
}


def message_for(code: str) -> str:
    """Человекочитаемое сообщение по коду (для юриста, по-русски)."""
    return _MESSAGES.get(code, _MESSAGES[INTERNAL_ERROR])


def classify(exc: Exception) -> str:
    """Сопоставляет исключение коду ошибки (ТЗ UC-4)."""
    if isinstance(exc, DocConversionError):
        return CONVERSION_FAILED
    if isinstance(exc, (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError)):
        return INVALID_FORMAT
    return INTERNAL_ERROR