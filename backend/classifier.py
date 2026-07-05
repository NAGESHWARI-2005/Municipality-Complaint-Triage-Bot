"""
Complaint classification engine.

Two modes:
- Rule-based (default / offline): keyword matching against data/categories.json.
  Lets Week-1 development and testing happen with zero API cost.
- LLM-based (when OPENAI_API_KEY is set): uses LangChain + a structured-output
  prompt, seeded with few-shot examples pulled from the admin feedback log
  (backend/feedback.py) so the classifier improves over time from corrections.

Both modes return a (category, confidence, reasoning) tuple so the rest of
the pipeline (priority.py, routing.py) doesn't need to know which mode ran.
"""
import json
from functools import lru_cache
from typing import Tuple

from backend.config import settings
from backend.priority import rule_based_priority
from backend.routing import route_for_category

try:
    from langchain_openai import ChatOpenAI
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import JsonOutputParser
except ImportError:  # LangChain optional at rule-based-only install time
    ChatOpenAI = None


@lru_cache()
def _load_categories():
    with open(settings.categories_path, "r", encoding="utf-8") as f:
        return json.load(f)["categories"]


# ---------------------------------------------------------------------------
# Rule-based classifier (Week 1 baseline, always-available fallback)
# ---------------------------------------------------------------------------

def rule_based_classify(complaint_text: str) -> Tuple[str, float, str]:
    text_lower = complaint_text.lower()
    categories = _load_categories()

    best_id, best_hits = "other", 0
    for cat in categories:
        hits = sum(1 for kw in cat["keywords"] if kw.lower() in text_lower)
        if hits > best_hits:
            best_hits = hits
            best_id = cat["id"]

    if best_hits == 0:
        return "other", 0.3, "No keyword matched; defaulted to 'Other'."

    # crude confidence heuristic: more keyword hits -> higher confidence, capped at 0.9
    confidence = min(0.5 + 0.15 * best_hits, 0.9)
    return best_id, confidence, f"Matched {best_hits} keyword(s) for category '{best_id}'."


# ---------------------------------------------------------------------------
# LLM-based classifier (Week 2+ — retrieval/prompt-tuned)
# ---------------------------------------------------------------------------

CLASSIFY_PROMPT = """You are a municipal complaint triage assistant.
Classify the citizen complaint below into exactly one category from this list:
{category_list}

Some prior admin-corrected examples (use these to calibrate edge cases):
{few_shot_examples}

Complaint: "{complaint_text}"

Respond ONLY with strict JSON, no markdown fences, in this exact shape:
{{"category": "<category_id>", "confidence": <float 0-1>, "reasoning": "<one sentence>"}}
"""


def _get_llm():
    if not settings.llm_enabled or ChatOpenAI is None:
        return None
    return ChatOpenAI(model=settings.llm_model, api_key=settings.openai_api_key, temperature=0)


def llm_classify(complaint_text: str, few_shot_examples: str = "") -> Tuple[str, float, str]:
    llm = _get_llm()
    if llm is None:
        return rule_based_classify(complaint_text)

    categories = _load_categories()
    category_ids = [c["id"] for c in categories]

    prompt = ChatPromptTemplate.from_template(CLASSIFY_PROMPT)
    chain = prompt | llm | JsonOutputParser()

    try:
        result = chain.invoke({
            "category_list": ", ".join(category_ids),
            "few_shot_examples": few_shot_examples or "(none yet)",
            "complaint_text": complaint_text,
        })
        category = result.get("category", "other")
        if category not in category_ids:
            category = "other"
        confidence = float(result.get("confidence", 0.6))
        reasoning = result.get("reasoning", "")
        return category, confidence, reasoning
    except Exception as e:
        # Fail safe: fall back to rule-based classification rather than error out
        cat, conf, reason = rule_based_classify(complaint_text)
        return cat, conf, f"[LLM error, used fallback: {e}] {reason}"


def classify_complaint(complaint_text: str, few_shot_examples: str = "") -> Tuple[str, float, str]:
    """Single entry point used by the API layer."""
    if settings.llm_enabled:
        return llm_classify(complaint_text, few_shot_examples)
    return rule_based_classify(complaint_text)


def triage(complaint_text: str, few_shot_examples: str = "") -> dict:
    """Runs full pipeline: classify -> priority -> routing."""
    category, confidence, reasoning = classify_complaint(complaint_text, few_shot_examples)
    priority, priority_reason = rule_based_priority(complaint_text, category)
    route = route_for_category(category)

    return {
        "category": category,
        "confidence": confidence,
        "reasoning": reasoning,
        "priority": priority,
        "priority_reason": priority_reason,
        "department": route["department"],
        "contact_email": route["contact_email"],
        "sla_hours": route["sla_hours"],
    }
