"""ORM models for the Claim & Position Extraction service (Phase 3).

The ``Position`` model captures a structured representation of a political
statement.  All fields are nullable to keep the migration non‑breaking – the
actual extraction logic will populate the appropriate columns later.
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from ..db import Base

# Explicit import to avoid string-based relationship resolution
try:
    from ..models import Statement
except ImportError:
    # Statement model may not be available in all environments
    Statement = None


class Position(Base):
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True)
    # Reference to the raw statement this position was derived from
    statement_id = Column(Integer, ForeignKey("statements.id"), nullable=False)
    speaker = Column(String(255), nullable=True)   # e.g. "Bola Tinubu"
    entity = Column(String(255), nullable=True)    # person/organization the statement is about
    topic = Column(String(255), nullable=True)
    policy = Column(String(255), nullable=True)
    action = Column(String(255), nullable=True)
    polarity = Column(String(50), nullable=True)   # "for" / "against"
    stance = Column(String(255), nullable=True)
    certainty = Column(String(50), nullable=True)  # e.g. "high", "medium", "low"
    timeframe = Column(String(255), nullable=True) # textual description of time period
    supporting_statement = Column(Text, nullable=True)
    transcript_location = Column(String(255), nullable=True)  # e.g. "00:02:15"
    source_video = Column(String(512), nullable=True)
    extraction_confidence = Column(Float, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    statement = relationship(
        Statement if Statement else "Statement",
        back_populates="positions"
    )
