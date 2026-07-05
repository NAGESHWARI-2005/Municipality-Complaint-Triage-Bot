"""
Week 1/2 testing plan: baseline classification accuracy on sample queries,
plus edge-case / fallback handling.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.classifier import rule_based_classify
from backend.priority import rule_based_priority

SAMPLE_CSV = Path(__file__).resolve().parent.parent / "data" / "sample_complaints.csv"


def load_samples():
    with open(SAMPLE_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_sample_complaints_classify_correctly():
    samples = load_samples()
    correct = 0
    for row in samples:
        category, confidence, reasoning = rule_based_classify(row["complaint_text"])
        if category == row["expected_category"]:
            correct += 1
        else:
            print(f"Mismatch: '{row['complaint_text']}' -> got {category}, expected {row['expected_category']}")

    accuracy = correct / len(samples)
    print(f"Baseline rule-based classification accuracy: {accuracy:.0%}")
    assert accuracy >= 0.7, "Baseline classifier accuracy dropped below 70% on sample set."


def test_priority_critical_keywords_detected():
    priority, reason = rule_based_priority(
        "Sewage is overflowing onto the street and entering nearby homes.", "sewage"
    )
    assert priority == "Critical"


def test_priority_fallback_to_category_bias():
    priority, reason = rule_based_priority(
        "There is an issue with the water pipeline in our area.", "water_supply"
    )
    assert priority in ("High", "Medium")  # depends on keyword match vs bias


def test_unknown_complaint_defaults_to_other():
    category, confidence, reasoning = rule_based_classify("I would like to praise the mayor's new policy.")
    assert category == "other"
    assert confidence <= 0.5
