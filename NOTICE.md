# NOTICE — зависимости и их лицензии

| Слой | Зависимость | Лицензия |
|---|---|---|
| core | — (только стандартная библиотека Python) | — |
| docx-layer | — (zipfile, xml.etree.ElementTree: stdlib, ADR-008) | — |
| pdf-layer | pymupdf (PyMuPDF) | MIT |
| server-layer | fastapi, starlette | MIT |
| server-layer | uvicorn | BSD-3-Clause |
| server-layer | python-multipart | Apache-2.0 |
| bot | aiogram | MIT |
| dev | pytest | MIT |
| doc-конвертация | внешние программы: LibreOffice (MPL-2.0) или MS Word; опционально pywin32 (PSF) для COM | вызов через CLI/COM, без линковки: ядро остаётся чистым (ADR-006) |

Правило проекта (ADR-006): зависимости с лицензиями GPL / LGPL / AGPL
в любом слое продукта запрещены.
Клиентские слои (bot, pdf, server) могут иметь permissive-зависимости,
ядро и docx-layer остаются на stdlib (ADR-002, ADR-008).
Конвертация legacy .doc выполняется ВНЕШНИМИ программами через CLI/COM —
их лицензии не распространяются на код Incognito (линковки нет).

История изменений:
- 2026-10-14: добавлен server-layer (fastapi MIT, uvicorn BSD-3, python-multipart Apache-2.0) —
  on-premise веб продакшен-класса (спринт 5d).
- 2026-10-14: добавлена doc-конвертация (LibreOffice / Word через CLI/COM, pywin32 PSF опционально).
- 2026-10-14: добавлен pdf-слой (pymupdf, MIT) — поддержка PDF с текстовым слоем (ADR-011).
- 2026-10-11: добавлен bot-слой (aiogram, MIT) — Telegram-клиент спринта 5a (ADR-005).
- 2026-10-08: опциональный docx-слой (python-docx MIT, lxml BSD-3-Clause) удалён по ADR-008.

При добавлении зависимости эта таблица обновляется в том же коммите.