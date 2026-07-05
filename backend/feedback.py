"""
Admin correction feedback loop.

Whenever an admin overrides a predicted category / priority / department,
we log it to the `feedback` table. This module also builds a few-shot
example string from recent corrections, which classifier.py injects into
the LLM prompt so future predictions on similar complaints improve without
retraining a model.
"""
from typing import List
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.models import Feedback, Ticket


def log_correction(db: Session, ticket_id: int, field_corrected: str,
                    original_value: str, corrected_value: str,
                    justification: str | None = None) -> Feedback:
    entry = Feedback(
        ticket_id=ticket_id,
        field_corrected=field_corrected,
        original_value=original_value,
        corrected_value=corrected_value,
        justification=justification,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def build_few_shot_examples(db: Session, limit: int = 5) -> str:
    """
    Builds a short few-shot block from the most recent category corrections,
    pairing the original complaint text with the admin-corrected category.
    """
    corrections: List[Feedback] = (
        db.query(Feedback)
        .filter(Feedback.field_corrected == "category")
        .order_by(desc(Feedback.created_at))
        .limit(limit)
        .all()
    )

    if not corrections:
        return ""

    lines = []
    for c in corrections:
        ticket = db.query(Ticket).filter(Ticket.id == c.ticket_id).first()
        if not ticket:
            continue
        snippet = ticket.complaint_text[:160].replace("\n", " ")
        lines.append(
            f'- Complaint: "{snippet}" -> Correct category: "{c.corrected_value}" '
            f'(admin overrode "{c.original_value}")'
        )
    return "\n".join(lines)


def get_all_feedback(db: Session, limit: int = 100):
    return (
        db.query(Feedback)
        .order_by(desc(Feedback.created_at))
        .limit(limit)
        .all()
    )
