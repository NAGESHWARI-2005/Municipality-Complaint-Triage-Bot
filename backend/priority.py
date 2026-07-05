"""
Priority tagging engine.

Combines:
1. Keyword-based rule matching (from data/priority_rules.json), highest wins.
2. A category-level bias (fallback if no keyword rule matches).
3. (Optional, when LLM enabled) an LLM sanity-check/override is applied in
   classifier.py, which calls into this module for the rule-based baseline.
"""
import json
from functools import lru_cache

from backend.config import settings

PRIORITY_ORDER = ["Low", "Medium", "High", "Critical"]


@lru_cache()
def _load_rules():
    with open(settings.priority_rules_path, "r", encoding="utf-8") as f:
        return json.load(f)


def rule_based_priority(complaint_text: str, category: str) -> tuple[str, str]:
    """
    Returns (priority, reason).
    Highest-severity matching rule wins if multiple keyword sets match.
    """
    rules = _load_rules()
    text_lower = complaint_text.lower()

    best_priority = None
    best_reason = None
    best_rank = -1

    for rule in rules["rules"]:
        for kw in rule["condition_keywords"]:
            if kw.lower() in text_lower:
                rank = PRIORITY_ORDER.index(rule["priority"])
                if rank > best_rank:
                    best_rank = rank
                    best_priority = rule["priority"]
                    best_reason = rule["reason"]
                break  # one keyword hit is enough for this rule

    if best_priority:
        return best_priority, best_reason

    # Fallback: category-level bias
    bias = rules.get("category_priority_bias", {})
    if category in bias:
        return bias[category], f"Default priority for category '{category}'"

    return rules.get("default_priority", "Medium"), "Default priority (no rule matched)"
