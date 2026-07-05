"""
Pydantic request/response schemas + SQLAlchemy ORM table definitions.
"""
from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, DateTime, Text, Float
from sqlalchemy.orm import declarative_base

Base = declarative_base()


# ---------------------------------------------------------------------------
# SQLAlchemy ORM models
# ---------------------------------------------------------------------------

class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    citizen_name = Column(String(120), nullable=True)
    complaint_text = Column(Text, nullable=False)

    predicted_category = Column(String(64), nullable=False)
    predicted_priority = Column(String(32), nullable=False)
    predicted_department = Column(String(128), nullable=False)
    confidence = Column(Float, default=0.0)

    final_category = Column(String(64), nullable=False)
    final_priority = Column(String(32), nullable=False)
    final_department = Column(String(128), nullable=False)

    status = Column(String(32), default="Open")  # Open, In Progress, Escalated, Closed
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Feedback(Base):
    """Admin correction feedback loop log."""
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(Integer, nullable=False)
    field_corrected = Column(String(32))  # category / priority / department
    original_value = Column(String(128))
    corrected_value = Column(String(128))
    justification = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ChatLog(Base):
    """Logs every chat/Q&A turn for Week 3 history + auditing."""
    __tablename__ = "chat_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), index=True)
    role = Column(String(16))  # user / assistant
    message = Column(Text)
    sources = Column(Text, nullable=True)  # JSON-encoded citation list
    created_at = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# Pydantic API schemas
# ---------------------------------------------------------------------------

class ComplaintIn(BaseModel):
    citizen_name: Optional[str] = Field(None, description="Name of the complainant")
    complaint_text: str = Field(..., description="Free-text complaint description")


class TriageResult(BaseModel):
    category: str
    priority: str
    department: str
    contact_email: str
    sla_hours: int
    confidence: float
    reasoning: Optional[str] = None


class TicketOut(BaseModel):
    id: int
    citizen_name: Optional[str]
    complaint_text: str
    predicted_category: str
    predicted_priority: str
    predicted_department: str
    confidence: float
    final_category: str
    final_priority: str
    final_department: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class CorrectionIn(BaseModel):
    ticket_id: int
    field_corrected: str  # "category" | "priority" | "department"
    corrected_value: str
    justification: Optional[str] = None


class ChatQuery(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    answer: str
    sources: List[str] = []
