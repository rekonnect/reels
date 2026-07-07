"""FastAPI router for the Claim & Position Extraction service (Phase 3).

Only a minimal, deterministic endpoint is provided for the unit tests.  The
real implementation will expose additional CRUD operations and background
processing.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Statement
from .processor import process_statement

router = APIRouter(prefix="/claim_extraction", tags=["claim_extraction"])


def get_db():
    """Yield a SQLAlchemy session for request handling.

    The fixture in the test suite monkeypatches ``app.db.SessionLocal`` to use a
    test engine, so this dependency works seamlessly in both production and
    test environments.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/positions/extract/{statement_id}")
def extract_position(statement_id: int, db: Session = Depends(get_db)):
    """Extract a structured ``Position`` from a raw ``Statement``.

    The endpoint is intentionally simple: it fetches the statement, runs the
    deterministic processor, and returns a JSON representation of the
    resulting ``Position``.  Errors are surfaced as HTTP 400 responses.
    """
    stmt = db.query(Statement).filter(Statement.id == statement_id).first()
    if not stmt:
        raise HTTPException(status_code=404, detail="Statement not found")
    try:
        position = process_statement(db, stmt)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    # Return a minimal representation suitable for the unit tests.
    return {
        "speaker": position.speaker,
        "supporting_statement": position.supporting_statement,
        "extraction_confidence": position.extraction_confidence,
    }
