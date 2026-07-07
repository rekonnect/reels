"""FastAPI router for the Content Acquisition service (Phase 1).

This module provides a **scaffold** – the endpoints are defined with proper
request/response models but contain only placeholder logic.  The real
implementation (platform connectors, download, deduplication, etc.) will be
filled in during subsequent development sprints.

Endpoints
~~~~~~~~~
* ``POST /acquisition/sources`` – create a new monitoring source.
* ``GET  /acquisition/sources`` – list configured sources.
* ``POST /acquisition/search`` – trigger an immediate crawl for a given source.
* ``GET  /acquisition/videos`` – list ingested videos with optional filters.

All endpoints return JSON payloads and use the SQLAlchemy ``SessionLocal``
dependency defined in ``backend/app/db.py``.
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import SessionLocal
from . import models

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class SourceIn(BaseModel):
    name: str = Field(..., example="Tinubu speeches")
    platform: str = Field(..., example="youtube")
    query: str = Field(..., example="Bola Tinubu speech 2023")
    frequency_minutes: Optional[int] = Field(60, ge=1)
    enabled: Optional[bool] = True
    config_json: Optional[dict] = None


class SourceOut(SourceIn):
    id: int


class VideoOut(BaseModel):
    id: int
    platform: str
    source_url: str
    title: Optional[str]
    storage_path: str
    discovered_at: str


# ---------------------------------------------------------------------------
# Source endpoints
# ---------------------------------------------------------------------------

@router.post("/sources", response_model=SourceOut)
def create_source(source: SourceIn, db: Session = Depends(get_db)):
    """Create a new monitoring source.

    The function currently only persists the record; background scheduling is
    handled elsewhere (Celery tasks will be added later).
    """
    db_source = models.Source(**source.dict())
    db.add(db_source)
    db.commit()
    db.refresh(db_source)
    return db_source


@router.get("/sources", response_model=List[SourceOut])
def list_sources(db: Session = Depends(get_db)):
    """Return all configured sources.

    In a production system this would support pagination and filtering, but the
    scaffold returns the full list for simplicity.
    """
    return db.query(models.Source).all()


# ---------------------------------------------------------------------------
# Search / crawl endpoint (placeholder)
# ---------------------------------------------------------------------------

@router.post("/search")
def trigger_search(source_id: int, db: Session = Depends(get_db)):
    """Trigger an immediate crawl for the given source.

    The real implementation will enqueue a Celery task.  Here we simply verify
    that the source exists and return a stub response.
    """
    src = db.query(models.Source).filter(models.Source.id == source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    # Placeholder – in production we would call ``tasks.fetch_videos.delay(source_id)``
    return {"status": "queued", "source_id": source_id}


# ---------------------------------------------------------------------------
# Video endpoints
# ---------------------------------------------------------------------------

@router.get("/videos", response_model=List[VideoOut])
def list_videos(
    platform: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List ingested videos, optionally filtered by platform.

    Pagination, sorting, and advanced filters are out of scope for the scaffold.
    """
    query = db.query(models.Video)
    if platform:
        query = query.filter(models.Video.platform == platform)
    return query.all()
