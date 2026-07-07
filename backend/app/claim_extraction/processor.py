"""Processor utilities for the Claim & Position Extraction service (Phase 3).

The implementation below provides a **minimal, deterministic** extraction
pipeline that can be exercised by unit tests.  It deliberately avoids any heavy
NLP dependencies – the goal is to have a working end‑to‑end flow that can be
replaced with a richer model later.
"""

from __future__ import annotations

from typing import Dict

from sqlalchemy.orm import Session

from app.models import Statement  # Existing statement model
from app.claim_extraction.models import Position


def claim_quality_filter(text: str) -> bool:
    """Very small heuristic to filter out non‑claim text.

    Returns ``False`` for empty strings, greetings and pure questions.  This is
    intentionally simple – a production version would use a trained classifier.
    """
    stripped = text.strip().lower()
    if not stripped:
        return False
    if stripped.startswith("hello") or stripped.startswith("hi"):
        return False
    if stripped.endswith("?"):
        return False
    return True


def _build_position_from_statement(statement: Statement) -> Position:
    """Create a ``Position`` instance from a ``Statement``.

    The current stub copies the speaker (entity) and stores the full statement
    text as ``supporting_statement``.  ``extraction_confidence`` is set to ``1.0``
    to indicate a deterministic placeholder.
    """
    return Position(
        statement_id=statement.id,
        speaker=statement.entity,
        entity=None,
        topic=None,
        policy=None,
        action=None,
        polarity=None,
        stance=None,
        certainty=None,
        timeframe=None,
        supporting_statement=statement.text,
        transcript_location=None,
        source_video=statement.source_url,
        extraction_confidence=1.0,
    )


def process_statement(db_session: Session, statement: Statement) -> Position:
    """Process a single ``Statement`` and persist a ``Position``.

    The function is **idempotent** – if a ``Position`` for the given statement
    already exists it is returned unchanged.
    """
    # Ensure the statement passes the claim‑quality filter; otherwise we skip.
    if not claim_quality_filter(statement.text):
        raise ValueError("Statement does not appear to contain a claim.")

    existing = (
        db_session.query(Position)
        .filter(Position.statement_id == statement.id)
        .first()
    )
    if existing:
        return existing

    position = _build_position_from_statement(statement)
    db_session.add(position)
    db_session.flush()  # assign an ID without committing – caller may batch
    return position
