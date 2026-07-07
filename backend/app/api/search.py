"""
search.py — Auto-search endpoint for investigations.

Phase 15.2 Step 3.

Endpoint:
    POST /investigations/{id}/start_search

What it does:
    1. Loads all keywords for this investigation from the DB
    2. Searches YouTube for each keyword (using existing video_search.py)
    3. Deduplicates results by video_id
    4. Saves each video found as an InvestigationSource
    5. Updates investigation.videos_found counter
    6. Returns the full list of videos found

What it does NOT do:
    - Does NOT download any video
    - Does NOT transcribe anything
    - Does NOT store any media files
    - Only stores video URLs + metadata (title, duration, trust_score)

This implements the roadmap requirement:
    "The administrator does NOT type YouTube 2015 search YouTube 2018 search.
     Instead the system searches every keyword automatically."
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

try:
    from app.db import SessionLocal
    from app.models import Investigation, InvestigationKeyword, InvestigationSource
except ImportError:
    from backend.app.db import SessionLocal
    from backend.app.models import Investigation, InvestigationKeyword, InvestigationSource

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/investigations", tags=["investigations"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_or_404(db: Session, inv_id: int) -> Investigation:
    inv = db.query(Investigation).filter(Investigation.id == inv_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail=f"Investigation {inv_id} not found")
    return inv


def _get_source_columns(db: Session) -> set:
    """Get actual columns in investigation_sources table."""
    result = db.execute(text("PRAGMA table_info(investigation_sources)"))
    return {row[1] for row in result}


def _save_source(db: Session, inv_id: int, video: dict, existing_cols: set):
    """
    Save a video as an InvestigationSource.
    Uses raw SQL to handle Cline's schema which differs from our ORM model.
    """
    # Build insert based on what columns actually exist
    fields = {"investigation_id": inv_id}

    # Cline's columns
    if "source_name" in existing_cols:
        fields["source_name"] = video.get("title", "")[:255]
    if "source_type" in existing_cols:
        fields["source_type"] = "video"
    if "trust_score" in existing_cols:
        fields["trust_score"] = video.get("trust_score", 0.5)
    if "is_preferred" in existing_cols:
        fields["is_preferred"] = 1 if video.get("trust_score", 0) >= 0.8 else 0

    # Our model columns (added by migration)
    if "url" in existing_cols:
        fields["url"] = video.get("url", "")
    if "publisher" in existing_cols:
        fields["publisher"] = video.get("uploader", "")[:255]
    if "acquired_at" in existing_cols:
        fields["acquired_at"] = datetime.utcnow().isoformat()

    cols = ", ".join(fields.keys())
    placeholders = ", ".join(f":{k}" for k in fields.keys())
    db.execute(
        text(f"INSERT INTO investigation_sources ({cols}) VALUES ({placeholders})"),
        fields
    )


@router.post("/{investigation_id}/start_search")
def start_search(
    investigation_id: int,
    max_per_keyword: int = 3,
    db: Session = Depends(get_db),
):
    """
    Search YouTube for all keywords in this investigation.

    - Runs video_search.py for each keyword
    - Deduplicates by video_id (same video found by multiple keywords = stored once)
    - Saves results to investigation_sources table
    - Updates videos_found counter on the investigation
    - Returns full list of videos found

    max_per_keyword: how many videos to fetch per keyword (default 3)
    Total videos = topics × keywords_per_topic × max_per_keyword
    With 8 topics × 6 keywords × 3 = up to 144 videos (deduplicated)
    """
    inv = _get_or_404(db, investigation_id)

    # Load keywords
    keywords = db.query(InvestigationKeyword).filter(
        InvestigationKeyword.investigation_id == investigation_id
    ).all()

    if not keywords:
        raise HTTPException(
            status_code=400,
            detail="No keywords found. Run generate_topics and expand_keywords first."
        )

    # Import search function
    try:
        from app.research.video_search import search_videos
    except ImportError:
        from backend.app.research.video_search import search_videos

    # Get actual DB columns for safe insert
    existing_cols = _get_source_columns(db)

    # Delete previous search results for this investigation (fresh search)
    db.execute(
        text("DELETE FROM investigation_sources WHERE investigation_id = :inv_id"),
        {"inv_id": investigation_id}
    )
    db.commit()

    # Search each keyword
    seen_ids: set[str] = set()
    all_videos: list[dict] = []
    errors: list[str] = []

    total_keywords = len(keywords)
    logger.info(
        "Starting search for investigation %d (%s): %d keywords",
        investigation_id, inv.subject, total_keywords
    )

    for i, kw_row in enumerate(keywords):
        keyword = kw_row.keyword
        logger.info("Searching keyword %d/%d: %s", i + 1, total_keywords, keyword)

        try:
            results = search_videos(keyword, max_results=max_per_keyword)
        except Exception as e:
            logger.warning("Search failed for keyword %r: %s", keyword, e)
            errors.append(f"Failed: {keyword!r} — {e}")
            continue

        for video in results:
            vid = video.to_dict() if hasattr(video, "to_dict") else video
            video_id = vid.get("video_id", "")

            # Skip duplicates
            if video_id and video_id in seen_ids:
                continue
            if video_id:
                seen_ids.add(video_id)

            # Save to DB
            try:
                _save_source(db, investigation_id, vid, existing_cols)
                all_videos.append({
                    "video_id":    video_id,
                    "title":       vid.get("title", ""),
                    "url":         vid.get("url", ""),
                    "uploader":    vid.get("uploader", ""),
                    "duration":    vid.get("duration_str", ""),
                    "trust_score": vid.get("trust_score", 0),
                    "platform":    vid.get("platform", "youtube"),
                    "thumbnail":   vid.get("thumbnail", ""),
                    "found_by":    keyword,
                })
            except Exception as e:
                logger.warning("Failed to save source for %s: %s", video_id, e)

    # Commit all sources
    db.commit()

    # Update investigation counter
    db.execute(
        text(
            "UPDATE investigations SET videos_found = :n, updated_at = :now "
            "WHERE id = :inv_id"
        ),
        {"n": len(all_videos), "now": datetime.utcnow().isoformat(),
         "inv_id": investigation_id}
    )
    db.commit()

    # Sort by trust score — most reliable sources first
    all_videos.sort(key=lambda v: v["trust_score"], reverse=True)

    return {
        "investigation_id":  investigation_id,
        "subject":           inv.subject,
        "keywords_searched": total_keywords,
        "videos_found":      len(all_videos),
        "errors":            len(errors),
        "videos":            all_videos,
        "next_step": (
            f"POST /investigations/{investigation_id}/ingest_videos"
            " — download, transcribe, delete each video (ephemeral)"
        ),
    }
