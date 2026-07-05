"""
FastAPI application for the Municipality Complaint Triage Bot.

Endpoints:
  POST   /complaints/triage        -> classify + priority + routing (no ticket saved)
  POST   /complaints/submit        -> triage + create a ticket
  GET    /tickets                  -> list tickets (optionally filter by status)
  GET    /tickets/{id}             -> ticket detail
  POST   /tickets/{id}/correct     -> admin correction (feedback loop) [requires admin token]
  PATCH  /tickets/{id}/status      -> update ticket status                [requires admin token]
  POST   /kb/refresh               -> rebuild the vector index            [requires admin token]
  GET    /kb/preview                -> preview chunking without needing an API key
  POST   /chat                      -> RAG Q&A chat endpoint
  GET    /chat/history/{session_id} -> chat history for a session
  GET    /health                    -> health check
"""
import json
from datetime import datetime
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import init_db, get_db
from backend.models import (
    ComplaintIn, TriageResult, TicketOut, CorrectionIn, ChatQuery, ChatResponse,
    Ticket, Feedback, ChatLog,
)
from backend.classifier import triage
from backend.feedback import log_correction, build_few_shot_examples, get_all_feedback
from backend.vectorstore import build_index, preview_chunks, answer_question

app = FastAPI(
    title="Municipality Complaint Triage Bot",
    description="PRJ-043 — Routes citizen complaints to the correct department using GenAI.",
    version="1.0.0",
)


@app.on_event("startup")
def on_startup():
    init_db()


def require_admin(x_admin_token: Optional[str] = Header(None)):
    """Simple shared-secret access control for admin-only endpoints (Week 3 requirement)."""
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")
    return True


@app.get("/health")
def health():
    return {"status": "ok", "llm_enabled": settings.llm_enabled}


# ---------------------------------------------------------------------------
# Triage + ticketing
# ---------------------------------------------------------------------------

@app.post("/complaints/triage", response_model=TriageResult)
def triage_complaint(payload: ComplaintIn, db: Session = Depends(get_db)):
    """Classify a complaint without creating a ticket (useful for a 'preview' UI step)."""
    few_shot = build_few_shot_examples(db)
    result = triage(payload.complaint_text, few_shot)
    return TriageResult(
        category=result["category"],
        priority=result["priority"],
        department=result["department"],
        contact_email=result["contact_email"],
        sla_hours=result["sla_hours"],
        confidence=result["confidence"],
        reasoning=result["reasoning"],
    )


@app.post("/complaints/submit", response_model=TicketOut)
def submit_complaint(payload: ComplaintIn, db: Session = Depends(get_db)):
    """Runs triage and persists a new ticket."""
    few_shot = build_few_shot_examples(db)
    result = triage(payload.complaint_text, few_shot)

    ticket = Ticket(
        citizen_name=payload.citizen_name,
        complaint_text=payload.complaint_text,
        predicted_category=result["category"],
        predicted_priority=result["priority"],
        predicted_department=result["department"],
        confidence=result["confidence"],
        final_category=result["category"],
        final_priority=result["priority"],
        final_department=result["department"],
        status="Open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@app.get("/tickets", response_model=List[TicketOut])
def list_tickets(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Ticket).order_by(Ticket.created_at.desc())
    if status:
        q = q.filter(Ticket.status == status)
    return q.all()


@app.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return ticket


@app.post("/tickets/{ticket_id}/correct", response_model=TicketOut)
def correct_ticket(ticket_id: int, payload: CorrectionIn, db: Session = Depends(get_db),
                    _=Depends(require_admin)):
    """Admin correction feedback loop: overrides a predicted field and logs it."""
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    field_map = {
        "category": "final_category",
        "priority": "final_priority",
        "department": "final_department",
    }
    if payload.field_corrected not in field_map:
        raise HTTPException(status_code=400, detail="field_corrected must be one of: category, priority, department")

    original_value = getattr(ticket, field_map[payload.field_corrected])
    setattr(ticket, field_map[payload.field_corrected], payload.corrected_value)
    ticket.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(ticket)

    log_correction(
        db, ticket_id=ticket_id, field_corrected=payload.field_corrected,
        original_value=original_value, corrected_value=payload.corrected_value,
        justification=payload.justification,
    )
    return ticket


@app.patch("/tickets/{ticket_id}/status", response_model=TicketOut)
def update_status(ticket_id: int, status: str, db: Session = Depends(get_db), _=Depends(require_admin)):
    valid_statuses = {"Open", "In Progress", "Escalated", "Closed"}
    if status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"status must be one of {valid_statuses}")

    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    ticket.status = status
    ticket.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(ticket)
    return ticket


@app.get("/feedback")
def list_feedback(db: Session = Depends(get_db), _=Depends(require_admin)):
    entries = get_all_feedback(db)
    return [
        {
            "id": e.id, "ticket_id": e.ticket_id, "field_corrected": e.field_corrected,
            "original_value": e.original_value, "corrected_value": e.corrected_value,
            "justification": e.justification, "created_at": e.created_at,
        }
        for e in entries
    ]


# ---------------------------------------------------------------------------
# Knowledge base / RAG
# ---------------------------------------------------------------------------

@app.post("/kb/refresh")
def refresh_kb(_=Depends(require_admin)):
    return build_index()


@app.get("/kb/preview")
def kb_preview():
    """No admin token required — useful for Week 1 testing of doc loading/chunking."""
    return preview_chunks()


# ---------------------------------------------------------------------------
# Chat / Q&A (RAG)
# ---------------------------------------------------------------------------

@app.post("/chat", response_model=ChatResponse)
def chat(payload: ChatQuery, db: Session = Depends(get_db)):
    answer, sources = answer_question(payload.message)

    db.add(ChatLog(session_id=payload.session_id, role="user", message=payload.message))
    db.add(ChatLog(
        session_id=payload.session_id, role="assistant", message=answer,
        sources=json.dumps(sources),
    ))
    db.commit()

    return ChatResponse(answer=answer, sources=sources)


@app.get("/chat/history/{session_id}")
def chat_history(session_id: str, db: Session = Depends(get_db)):
    logs = (
        db.query(ChatLog)
        .filter(ChatLog.session_id == session_id)
        .order_by(ChatLog.created_at.asc())
        .all()
    )
    return [
        {
            "role": l.role, "message": l.message,
            "sources": json.loads(l.sources) if l.sources else [],
            "created_at": l.created_at,
        }
        for l in logs
    ]
