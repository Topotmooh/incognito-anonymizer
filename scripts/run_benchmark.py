"""Скрипт оценки качества анонимизации (Спринт 10.0)."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from anonlex.categories import CATALOG
from anonlex.knowledge import normalize_company, normalize_person
from anonlex.pipeline import anonymize_file

CORPUS_DIR = Path("benchmark/corpus")
GT_FILE = Path("benchmark/ground_truth.json")
REPORT_FILE = Path("docs/quality_report.json")

_CONTAINMENT_CATEGORIES = {"ADDRESS", "AMOUNT", "DIAGNOSIS", "COMPANY"}


def _norm(category: str, value: str) -> str:
    if category == "PERSON":
        return normalize_person(value)
    if category == "COMPANY":
        return normalize_company(value)
    return re.sub(r"\s+", " ", str(value).casefold()).strip()


def _same(category: str, expected: str, found: str) -> bool:
    expected_norm = _norm(category, expected)
    found_norm = _norm(category, found)
    if expected_norm == found_norm:
        return True
    if category in _CONTAINMENT_CATEGORIES:
        return expected_norm in found_norm or found_norm in expected_norm
    return False


def run_benchmark():
    if not GT_FILE.exists():
        print("❌ Файл ground_truth.json не найден. Сначала запустите generate_corpus.py")
        return

    with open(GT_FILE, "r", encoding="utf-8") as f:
        ground_truth = json.load(f)

    metrics = {
        "overall": {"tp": 0, "fn": 0, "fp": 0},
        "by_category": {},
    }
    # Бенчмарк проверяет потенциал движка: включаем все категории,
    # включая opt-in (ADDRESS, AMOUNT, DATE, DIAGNOSIS).
    enabled = {category.code for category in CATALOG}

    print("🚀 Запуск бенчмарка...\n")

    for doc_name, expected_entities in ground_truth.items():
        doc_path = CORPUS_DIR / doc_name
        if not doc_path.exists():
            print(f"⚠️ Пропущен: {doc_name} (файл не найден)")
            continue

        print(f"📄 Обработка: {doc_name}")
        with open(doc_path, "rb") as f:
            data = f.read()

        try:
            result = anonymize_file(data, doc_name, enabled=enabled)
            found = [(entity.category, entity.original_value) for entity in result.mapping.entities]
            used = set()

            for ent in expected_entities:
                cat = ent["category"]
                val = ent["value"]
                metrics["by_category"].setdefault(cat, {"tp": 0, "fn": 0, "fp": 0})

                match_index = next(
                    (
                        index
                        for index, (found_cat, found_val) in enumerate(found)
                        if index not in used and found_cat == cat and _same(cat, val, found_val)
                    ),
                    None,
                )
                if match_index is not None:
                    used.add(match_index)
                    metrics["overall"]["tp"] += 1
                    metrics["by_category"][cat]["tp"] += 1
                else:
                    metrics["overall"]["fn"] += 1
                    metrics["by_category"][cat]["fn"] += 1

            for index, (found_cat, _found_val) in enumerate(found):
                if index in used:
                    continue
                metrics["overall"]["fp"] += 1
                metrics["by_category"].setdefault(found_cat, {"tp": 0, "fn": 0, "fp": 0})
                metrics["by_category"][found_cat]["fp"] += 1

        except Exception as e:
            print(f"   ❌ Ошибка обработки: {e}")

    tp = metrics["overall"]["tp"]
    fn = metrics["overall"]["fn"]
    fp = metrics["overall"]["fp"]
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    report = {
        "total_expected": tp + fn,
        "total_found_exact": tp,
        "false_positives": fp,
        "precision": round(precision * 100, 2),
        "recall": round(recall * 100, 2),
        "f1_score": round(f1 * 100, 2),
        "by_category": {}
    }
    
    for cat, m in metrics["by_category"].items():
        c_tp, c_fn, c_fp = m["tp"], m["fn"], m["fp"]
        c_prec = c_tp / (c_tp + c_fp) if (c_tp + c_fp) > 0 else 1.0
        c_rec = c_tp / (c_tp + c_fn) if (c_tp + c_fn) > 0 else 1.0
        report["by_category"][cat] = {
            "expected": c_tp + c_fn,
            "found": c_tp,
            "precision": round(c_prec * 100, 2),
            "recall": round(c_rec * 100, 2)
        }
        
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_FILE, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        
    print("\n" + "="*50)
    print("✅ БЕНЧМАРК ЗАВЕРШЕН")
    print(f"📊 Общая точность (Precision): {report['precision']}%")
    print(f"📊 Общая полнота (Recall):    {report['recall']}%")
    print(f"📊 F1-Score:                   {report['f1_score']}%")
    print(f"📄 Отчет сохранен в: {REPORT_FILE}")
    print("="*50)

if __name__ == "__main__":
    run_benchmark()