"""Маппинг замен AnonLex: оригинал ↔ плейсхолдер.

Схема оригинальна для продукта: anonlex.mapping/1.0 (ADR-003).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

SCHEMA_VERSION = "anonlex.mapping/1.0"


@dataclass
class MappingEntity:
    """Одна заменённая сущность и её статистика в документе."""

    category: str
    original_value: str
    placeholder: str
    occurrences: int = 1


@dataclass
class Mapping:
    """Набор замен конкретного файла."""

    file_sha256: str
    engine_version: str
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    entities: List[MappingEntity] = field(default_factory=list)

    def add(self, entity: MappingEntity) -> None:
        """Добавляет сущность, увеличивая счётчик для уже известных значений."""
        for existing in self.entities:
            same = (
                existing.category == entity.category
                and existing.original_value.casefold() == entity.original_value.casefold()
            )
            if same:
                existing.occurrences += entity.occurrences
                return
        self.entities.append(entity)

    def placeholder_for(self, category: str, original_value: str) -> Optional[str]:
        """Возвращает плейсхолдер для значения без учёта регистра."""
        for entity in self.entities:
            if (
                entity.category == category
                and entity.original_value.casefold() == original_value.casefold()
            ):
                return entity.placeholder
        return None

    def to_json(self) -> str:
        """Сериализует маппинг по схеме anonlex.mapping/1.0."""
        payload = {
            "schema": SCHEMA_VERSION,
            "file_sha256": self.file_sha256,
            "engine_version": self.engine_version,
            "created_at": self.created_at,
            "entities": [asdict(e) for e in self.entities],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, raw: str) -> "Mapping":
        """Восстанавливает маппинг; чужие схемы отклоняются явно."""
        data = json.loads(raw)
        if data.get("schema") != SCHEMA_VERSION:
            raise ValueError(f"Неподдерживаемая схема маппинга: {data.get('schema')}")
        return cls(
            file_sha256=data["file_sha256"],
            engine_version=data["engine_version"],
            created_at=data.get("created_at", ""),
            entities=[MappingEntity(**e) for e in data.get("entities", [])],
        )