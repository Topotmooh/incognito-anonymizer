# NOTICE — зависимости и их лицензии

| Слой | Зависимость | Лицензия |
|---|---|---|
| core | — (только стандартная библиотека Python) | — |
| docx-layer | — (zipfile, xml.etree.ElementTree: stdlib, ADR-008) | — |
| pdf-layer | pymupdf (PyMuPDF) | MIT |
| bot | aiogram | MIT |
| dev | pytest | MIT |

Правило проекта (ADR-006): зависимости с лицензиями GPL / LGPL / AGPL
в любом слое продукта запрещены (в частности, PyMuPDF не используется).
Клиентские слои (bot, pdf) могут иметь permissive-зависимости,
ядро и docx-layer остаются на stdlib (ADR-002, ADR-008).

История изменений:
- 2026-10-13: добавлен pdf-слой (pymupdf, MIT) — поддержка PDF с текстовым слоем (ADR-011).
- 2026-10-11: добавлен bot-слой (aiogram, MIT) — Telegram-клиент спринта 5a (ADR-005).
- 2026-10-08: опциональный docx-слой (python-docx MIT, lxml BSD-3-Clause) удалён
  по ADR-008 — разбор .docx переведён на stdlib.

При добавлении зависимости эта таблица обновляется в том же коммите.