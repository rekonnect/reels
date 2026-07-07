"""FastAPI router for the Transcription & Speaker Processing service (Phase 2).

The real implementation will be asynchronous (Celery tasks) but for now we
provide a minimal synchronous placeholder that validates the video ID and
returns a mock job identifier.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.acquisition.models import Video  # type: ignore  # will be available after Phase 1 models are created
from . import processor

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ProcessResponse(BaseModel):
    job_id: str
    status: str = "queued"


@router.post("/process/{video_id}", response_model=ProcessResponse)
def process_video(video_id: int, db: Session = Depends(get_db)):
    """Trigger transcription & diarization for a stored video.

    In a production system this would enqueue a Celery task.  Here we simply
    verify that the video exists and return a dummy job ID.
    """
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    # Placeholder – invoke the processor synchronously for now
    # In real code: job = tasks.transcribe_video.delay(video_id)
    # Here we just call the stub and return a fake job ID.
    _ = processor.process_video(video)  # noqa: F841 – result ignored for scaffold
    return ProcessResponse(job_id=f"job-{video_id}")
