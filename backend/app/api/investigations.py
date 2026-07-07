"""
investigations.py — Investigation CRUD API.
Phase 15.2 Step 1 — pure CRUD, no business logic.

Endpoints:
    POST   /investigations/           Create investigation
    GET    /investigations/           List investigations  
    GET    /investigations/{id}       Get one investigation
    PATCH  /investigations/{id}       Update investigation
    DELETE /investigations/{id}       Archive (soft delete)
"""

from __future__ import annotations
from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

try:
    from app.db import SessionLocal
    from app.models import Investigation
except ImportError:
    from backend.app.db import SessionLocal
    from backend.app.models import Investigation

router = APIRouter(prefix="/investigations", tags=["investigations"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class InvestigationCreate(BaseModel):
    subject:     str            = Field(..., min_length=2, max_length=255)
    heading:     str            = Field(..., min_length=5, max_length=512)
    description: Optional[str] = None
    start_date:  Optional[date] = None
    end_date:    Optional[date] = None
    priority:    int            = Field(1, ge=1, le=5)
    created_by:  Optional[str] = None

    class Config:
        json_schema_extra = {"example": {
            "subject":    "Pastor Adeboye",
            "heading":    "Has Pastor Adeboye changed his position on presidential accountability?",
            "start_date": "2010-01-01",
            "end_date":   "2025-12-31",
            "priority":   2,
            "created_by": "emmanuel"
        }}


class InvestigationUpdate(BaseModel):
    subject:     Optional[str]  = None
    heading:     Optional[str]  = None
    description: Optional[str]  = None
    start_date:  Optional[date] = None
    end_date:    Optional[date] = None
    status:      Optional[str]  = None
    priority:    Optional[int]  = Field(None, ge=1, le=5)


VALID_STATUSES = {
    "draft", "active", "monitoring", "analysis",
    "review", "approved", "published", "archived", "rejected"
}


def _get_or_404(db: Session, inv_id: int) -> Investigation:
    inv = db.query(Investigation).filter(Investigation.id == inv_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail=f"Investigation {inv_id} not found")
    return inv


def _out(inv: Investigation) -> dict:
    return {
        "id":                   inv.id,
        "subject":              inv.subject,
        "heading":              inv.heading,
        "description":          inv.description,
        "start_date":           str(inv.start_date) if inv.start_date else None,
        "end_date":             str(inv.end_date)   if inv.end_date   else None,
        "status":               inv.status,
        "priority":             inv.priority,
        "created_by":           inv.created_by,
        "created_at":           str(inv.created_at),
        "updated_at":           str(inv.updated_at) if inv.updated_at else None,
        "videos_found":         inv.videos_found         or 0,
        "statements_extracted": inv.statements_extracted or 0,
        "findings_count":       inv.findings_count       or 0,
        "reels_generated":      inv.reels_generated      or 0,
    }


@router.post("/", status_code=201)
def create_investigation(body: InvestigationCreate, db: Session = Depends(get_db)):
    """Create a new investigation. heading is editorial only — never used in search or AI."""
    inv = Investigation(
        subject     = body.subject.strip(),
        heading     = body.heading.strip(),
        description = body.description,
        start_date  = body.start_date,
        end_date    = body.end_date or date.today(),
        status      = "draft",
        priority    = body.priority,
        created_by  = body.created_by,
        created_at  = datetime.utcnow(),
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return _out(inv)


@router.get("/")
def list_investigations(
    status:   Optional[str] = None,
    priority: Optional[int] = None,
    limit:    int = 50,
    offset:   int = 0,
    db:       Session = Depends(get_db),
):
    """List investigations, newest first."""
    q = db.query(Investigation)
    if status:
        q = q.filter(Investigation.status == status)
    if priority:
        q = q.filter(Investigation.priority == priority)
    total = q.count()
    items = q.order_by(Investigation.created_at.desc()).offset(offset).limit(limit).all()
    return {"total": total, "offset": offset, "limit": limit, "items": [_out(i) for i in items]}


@router.get("/{investigation_id}")
def get_investigation(investigation_id: int, db: Session = Depends(get_db)):
    """Get a single investigation by ID."""
    return _out(_get_or_404(db, investigation_id))


@router.patch("/{investigation_id}")
def update_investigation(
    investigation_id: int,
    body: InvestigationUpdate,
    db:   Session = Depends(get_db),
):
    """Update fields on an investigation. Only sent fields are changed."""
    inv = _get_or_404(db, investigation_id)
    if body.subject     is not None: inv.subject     = body.subject.strip()
    if body.heading     is not None: inv.heading     = body.heading.strip()
    if body.description is not None: inv.description = body.description
    if body.start_date  is not None: inv.start_date  = body.start_date
    if body.end_date    is not None: inv.end_date    = body.end_date
    if body.priority    is not None: inv.priority    = body.priority
    if body.status is not None:
        if body.status not in VALID_STATUSES:
            raise HTTPException(422, f"Invalid status. Choose from: {sorted(VALID_STATUSES)}")
        inv.status = body.status
    inv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(inv)
    return _out(inv)


@router.delete("/{investigation_id}")
def archive_investigation(investigation_id: int, db: Session = Depends(get_db)):
    """Soft-delete: sets status=archived. No data is lost."""
    inv = _get_or_404(db, investigation_id)
    inv.status     = "archived"
    inv.updated_at = datetime.utcnow()
    db.commit()
    return {"status": "archived", "id": investigation_id}
