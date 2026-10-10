"""Оценка пайплайна на корпусе: precision/recall по категориям + zero-tolerance.

Выходной код 0 = quality-gates пройдены, 1 = провалены (для будущего CI).
"""

from __future__ import annotations

import json
import pathlib
from typing import Set

from anonlex.categories import CATALOG
from anonlex.knowledge import normalize_company, normalize_person
from anonlex.metrics import Label, evaluate
from anonlex.pipeline import anonymize_docx

_NORMALIZERS = {"PERSON": normalize_person, "COMPANY": normalize_company}


def predicted_labels(mapping) -> Set[Label]:
    labels = set()
    for entity in mapping.entities:
        norm = _NORMALIZERS.get(entity.category)
        key = norm(entity.original_value) if norm else entity.original_value.casefold()
        labels.add((entity.category, key))
    return labels


def gold_labels(raw: list) -> Set[Label]:
    return {
        (cat, norm(key) if (norm := _NORMALIZERS.get(cat)) else key.casefold())
        for cat, key in raw
    }


def main() -> int:
    root = pathlib.Path(__file__).resolve().parents[1] / "samples" / "corpus"
    docs = sorted(root.glob("contract-*.docx"))
    if not docs:
        print("Корпус пуст: сначала выполни python tools/build_corpus.py")
        return 1

    gold: Set[Label] = set()
    predicted: Set[Label] = set()
    for doc in docs:
        raw = json.loads(doc.with_name(doc.stem + ".gold.json").read_text(encoding="utf-8"))
        gold |= gold_labels(raw)
        predicted |= predicted_labels(anonymize_docx(doc.read_bytes()).mapping)

    categories = sorted({cat for cat, _ in gold} | {cat for cat, _ in predicted})
    zero = tuple(c.code for c in CATALOG if c.zero_tolerance)
    report = evaluate(gold, predicted, categories, zero)

    print(f"Документов: {len(docs)}")
    print(report.to_text())
    if report.gates_passed():
        print("GATES: PASS (P>=0.95, R>=0.90, zero-tolerance OK)")
        return 0
    print("GATES: FAIL")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())