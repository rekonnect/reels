"""
main.py  —  FastAPI application for the Hypocrisy Video Factory.

Endpoints:
  GET  /                          health check
  GET  /statements                list statements (filterable by entity)
  POST /ingest                    download + transcribe a video
  POST /find_contradictions       find contradictions to a given statement
  POST /build_reel                build a 3-part reel from two statements
  GET  /media/{filename}          serve a reel video file
  GET  /admin/reels               list all reels
  POST /admin/reels/{id}/approve  approve a reel
  POST /admin/reels/{id}/reject   reject a reel
  POST /publish/telegram/{id}     publish reel to Telegram
  POST /publish/{platform}/{id}   publish to any platform
"""

from __future__ import annotations

import logging
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Reel, Statement, Contradiction
from app.publishing.telegram import TelegramPublisher
from app.publishing.tiktok import TikTokPublisher
from app.publishing.instagram import InstagramPublisher
from app.publishing.facebook import FacebookPublisher
from app.retention.cleanup import cleanup
from app.admin.approval import get_pending_reels, approve_reel, reject_reel

logger = logging.getLogger(__name__)

app = FastAPI(title="Hypocrisy Video Factory API")

# Serve the frontend dashboard
FRONTEND_DIR = Path(__file__).parent.parent.parent / "frontend"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MEDIA_DIR = Path(os.getenv("MEDIA_DIR", "./backend/media/reels"))
MEDIA_DIR.mkdir(parents=True, exist_ok=True)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Request models ────────────────────────────────────────────────────────────

class PublishFileRequest(BaseModel):
    filename: str
    caption: str = ""

@app.post("/publish_file")
def publish_file(req: PublishFileRequest):
    """Publish a reel file directly by filename (no DB lookup needed)."""
    path = MEDIA_DIR / req.filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {req.filename}")
    pub = TelegramPublisher()
    caption = req.caption or "🎭 THEN vs NOW — Political contradiction\n#HypocrisyFactory"
    return pub.publish(str(path), caption)



    entity: str
    url: Optional[str] = None       # YouTube URL; if None, search automatically

class FindContradictionsRequest(BaseModel):
    statement_id:   int
    statement_text: str
    entity:         str

class BuildReelRequest(BaseModel):
    stmt_a: dict   # {id, text, entity, video_path, video_timestamp}
    stmt_b: dict   # {id, text, entity, video_path, video_timestamp, source}
    entity: str


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/")
def read_root():
    return {"message": "Hypocrisy Video Factory API", "status": "ok",
            "version": "2.0"}


# ── Statements ────────────────────────────────────────────────────────────────

@app.get("/search")
def search_videos(q: str, max_results: int = 10):
    """
    Search YouTube for videos matching a natural language query.
    Works like YouTube search — admin types description, gets ranked results.
    Example: /search?q=Reno Omokori calling Tinubu drug lord
    """
    try:
        from app.research.video_search import search_videos as _search
        results = _search(q, max_results=max_results, include_shorts=True)
        return {
            "query":   q,
            "count":   len(results),
            "results": [r.to_dict() for r in results],
        }
    except Exception as e:
        logger.error("Search error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/statements")
def list_statements(
    entity: Optional[str] = None,
    limit:  int = 200,
    db: Session = Depends(get_db),
):
    """List statements, optionally filtered by entity name."""
    q = db.query(Statement)
    if entity:
        q = q.filter(Statement.entity.ilike(f"%{entity}%"))
    stmts = q.order_by(Statement.timestamp.desc()).limit(limit).all()
    return [
        {
            "id":              s.id,
            "entity":          s.entity,
            "text":            s.text,
            "source_url":      s.source_url,
            "video_path":      s.video_path,
            "video_timestamp": s.video_timestamp,
            "timestamp":       str(s.timestamp),
        }
        for s in stmts
    ]


# ── Ingest ────────────────────────────────────────────────────────────────────

@app.post("/ingest")
def ingest_video(req: IngestRequest, db: Session = Depends(get_db)):
    """
    Download + transcribe a video for an entity.
    If no URL provided, searches YouTube automatically.
    """
    entity = req.entity.strip()
    url    = req.url.strip() if req.url else None

    if not url:
        # Auto-search YouTube for a recent speech by this entity
        search_query = f"ytsearch1:{entity} speech interview 2023 2024"
        url = search_query

    # Download the video
    download_dir = Path(os.getenv("MEDIA_DOWNLOAD_DIR", "./backend/media/downloads"))
    download_dir.mkdir(parents=True, exist_ok=True)

    output_path = str(download_dir / f"dl_{entity.replace(' ','_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4")

    try:
        result = subprocess.run(
            [
                "yt-dlp",
                # Force a format that has BOTH video AND audio
                "--format", "bestvideo[height<=480]+bestaudio/best[height<=480]/best",
                "--merge-output-format", "mp4",
                "--match-filter", "duration < 1800",
                "--output", output_path,
                "--no-playlist",
                "--quiet",
                url,
            ],
            capture_output=True, text=True, timeout=300,
        )
        if result.returncode != 0:
            return {"error": f"Download failed: {result.stderr[-200:]}", "statements_saved": 0}
    except subprocess.TimeoutExpired:
        return {"error": "Download timed out", "statements_saved": 0}
    except Exception as e:
        return {"error": str(e), "statements_saved": 0}

    # Transcribe + save
    try:
        from app.research.video_ingestion import ingest_local_video
        stats = ingest_local_video(
            video_path=output_path,
            entity=entity,
            source_url=url if url.startswith("http") else "",
            db_session=db,
        )
        stats["source"] = url
        return stats
    except Exception as e:
        logger.error("Ingest error: %s", e)
        return {"error": str(e), "statements_saved": 0}


# ── Find contradictions ───────────────────────────────────────────────────────

@app.post("/find_contradictions")
def find_contradictions(req: FindContradictionsRequest, db: Session = Depends(get_db)):
    """
    Given a statement, find contradictions:
    1. Search existing DB statements
    2. Search YouTube for more
    Returns list of contradictions with confidence scores.
    """
    entity = req.entity
    stmt_text = req.statement_text
    stmt_id   = req.statement_id

    contradictions = []

    # ── Search existing DB statements ──────────────────────────────────────
    from app.detection.rule_based import detect_contradictions
    from app.detection.llm_reasoner import verify_contradiction

    existing_stmts = (
        db.query(Statement)
        .filter(
            Statement.entity.ilike(f"%{entity}%"),
            Statement.id != stmt_id,
        )
        .limit(200)
        .all()
    )

    for s in existing_stmts:
        if s.text.strip() == stmt_text.strip():
            continue
        rule = detect_contradictions(text_a=stmt_text, text_b=s.text)
        if not rule["contradiction"] or rule["confidence"] < 70:
            continue
        llm_ok, llm_reason = verify_contradiction(
            stmt_text, s.text,
            nli_confidence=rule["confidence"],
            person=entity,
        )
        if not llm_ok:
            continue
        contradictions.append({
            "id":              s.id,
            "text":            s.text,
            "confidence":      rule["confidence"],
            "explanation":     llm_reason,
            "video_path":      s.video_path,
            "video_timestamp": s.video_timestamp,
            "source":          s.source_url or "DB",
            "date":            str(s.timestamp.year) if s.timestamp else "",
            "from_db":         True,
        })

    # ── Search YouTube if DB gave nothing ──────────────────────────────────
    if not contradictions:
        try:
            from app.research.youtube_searcher import find_contradictions_on_youtube
            yt_results = find_contradictions_on_youtube(
                entity=entity,
                statement_text=stmt_text,
                statement_id=stmt_id,
                db_session=db,
            )
            contradictions.extend(yt_results)
        except Exception as e:
            logger.error("YouTube search failed: %s", e)

    # Sort by confidence
    contradictions.sort(key=lambda x: x.get("confidence", 0), reverse=True)

    return {
        "contradictions": contradictions[:10],
        "total_found": len(contradictions),
        "searched_db": len(existing_stmts),
    }


# ── Build reel ────────────────────────────────────────────────────────────────

def _resolve(d: dict, *keys, default=None):
    """Universal field resolver — handles all DB naming variants."""
    for k in keys:
        v = d.get(k)
        if v is not None:
            return v
    return default

@app.post("/build_reel")
def build_reel_endpoint(req: BuildReelRequest, db: Session = Depends(get_db)):
    """
    Build a reel from two contradictory statements.
    Uses four_part_builder (Pillow-based, correct video+audio sync).
    Universal field resolver handles all DB naming variants:
      video_path / local_video_path / video_file
      timestamp / start_timestamp / video_timestamp
      timestamp_end / end_timestamp / video_timestamp_end
    """
    from app.reel.four_part_builder import build_four_part_reel

    stmt_a = req.stmt_a
    stmt_b = req.stmt_b
    entity = req.entity

    try:
        # Guardrail: entity coherence check
        entity_a = str(_resolve(stmt_a, "entity", "person_name", default=entity) or entity).lower().strip()
        entity_b = str(_resolve(stmt_b, "entity", "person_name", default=entity) or entity).lower().strip()
        if entity_a and entity_b and entity_a != entity_b:
            # Check if one contains the other (partial match OK)
            if entity_a not in entity_b and entity_b not in entity_a:
                logger.warning("Entity mismatch: A=%s B=%s — forcing to %s", entity_a, entity_b, entity)
                # Don't reject — just warn and continue with provided entity

        reel_path = build_four_part_reel(
            promise={
                "text":          _resolve(stmt_a, "text", "content", "statement", default=""),
                "video_path":    _resolve(stmt_a, "video_path", "local_video_path", "video_file"),
                "timestamp":     _resolve(stmt_a, "timestamp", "start_timestamp",
                                          "video_timestamp", "ts_start", default=0.0),
                "timestamp_end": _resolve(stmt_a, "timestamp_end", "end_timestamp",
                                          "video_timestamp_end", "ts_end"),
                "date":          _resolve(stmt_a, "date", "year", "upload_date", default=""),
                "label":         "THE PROMISE",
            },
            reality={
                "text":          _resolve(stmt_b, "text", "content", "statement", default=""),
                "video_path":    _resolve(stmt_b, "video_path", "local_video_path", "video_file"),
                "timestamp":     _resolve(stmt_b, "timestamp", "start_timestamp",
                                          "video_timestamp", "ts_start", default=0.0),
                "timestamp_end": _resolve(stmt_b, "timestamp_end", "end_timestamp",
                                          "video_timestamp_end", "ts_end"),
                "date":          _resolve(stmt_b, "date", "year", "upload_date", default=""),
                "label":         "THE REALITY",
            },
            evidence={
                "text": "", "video_path": None,
                "timestamp": 0, "timestamp_end": 0,
                "date": "", "label": "THE IMPACT",
            },
            person_name=entity,
            closing_question="Same person.\nOpposite positions.\n\nYou decide.",
            output_dir=str(MEDIA_DIR),
        )

        stmt_a_id = _resolve(stmt_a, "id")
        stmt_b_id = _resolve(stmt_b, "id")
        reel = None
        if stmt_a_id and stmt_b_id:
            reel = Reel(
                original_id=stmt_a_id,
                contradiction_id=stmt_b_id,
                video_path=reel_path,
                approved=False,
            )
            db.add(reel)
            db.commit()
            db.refresh(reel)

        size_kb = Path(reel_path).stat().st_size // 1024
        return {
            "reel_path": reel_path,
            "reel_id":   reel.id if reel else None,
            "size_kb":   size_kb,
            "filename":  Path(reel_path).name,
        }

    except Exception as e:
        logger.error("Build reel failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# ── Media serving ─────────────────────────────────────────────────────────────

@app.get("/media/{filename}")
def serve_media(filename: str):
    """Serve a reel video file for preview."""
    path = MEDIA_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(path), media_type="video/mp4")


# ── Admin: Reels ──────────────────────────────────────────────────────────────

@app.get("/admin/reels")
def list_reels(db: Session = Depends(get_db)):
    reels = db.query(Reel).order_by(Reel.created_at.desc()).limit(50).all()
    return [
        {
            "id":               r.id,
            "video_path":       r.video_path,
            "filename":         Path(r.video_path).name if r.video_path else "",
            "approved":         r.approved,
            "created_at":       str(r.created_at),
            "original_id":      r.original_id,
            "contradiction_id": r.contradiction_id,
        }
        for r in reels
    ]

@app.get("/admin/reels/pending")
def get_pending(db: Session = Depends(get_db)):
    return get_pending_reels(db)

@app.post("/admin/reels/{reel_id}/approve")
def approve(reel_id: int, db: Session = Depends(get_db)):
    approve_reel(reel_id, db)
    return {"message": f"Reel {reel_id} approved"}

@app.post("/admin/reels/{reel_id}/reject")
def reject(reel_id: int, db: Session = Depends(get_db)):
    reject_reel(reel_id, db)
    return {"message": f"Reel {reel_id} rejected"}


# ── Publishing ────────────────────────────────────────────────────────────────

@app.post("/publish/telegram/{reel_id}")
def publish_telegram(reel_id: int, caption: str = "", db: Session = Depends(get_db)):
    reel = db.query(Reel).filter(Reel.id == reel_id).first()
    if not reel:
        raise HTTPException(status_code=404, detail=f"Reel {reel_id} not found")

    if not caption:
        # Build caption from statements
        try:
            sa = db.query(Statement).filter(Statement.id == reel.original_id).first()
            sb = db.query(Statement).filter(Statement.id == reel.contradiction_id).first()
            entity = sa.entity if sa else "the politician"
            year_a = str(sa.timestamp.year) if sa and sa.timestamp else "earlier"
            year_b = str(sb.timestamp.year) if sb and sb.timestamp else "later"
            caption = (
                f"🎭 THEN vs NOW — {entity}\n\n"
                f"📅 THEN ({year_a}): \"{sa.text[:180] if sa else ''}\"\n\n"
                f"📅 NOW ({year_b}): \"{sb.text[:180] if sb else ''}\"\n\n"
                f"🤔 Same person. You decide.\n\n#HypocrisyFactory #{entity.replace(' ','')}"
            )
        except Exception:
            caption = "🎭 Political contradiction | #HypocrisyFactory"

    pub = TelegramPublisher()
    result = pub.publish(reel.video_path, caption)

    if result.get("status") == "success":
        reel.approved = True
        db.commit()

    return result

@app.post("/publish/{platform}/{reel_id}")
def publish_platform(platform: str, reel_id: int, caption: str = "",
                      db: Session = Depends(get_db)):
    reel = db.query(Reel).filter(Reel.id == reel_id).first()
    if not reel:
        raise HTTPException(status_code=404, detail=f"Reel {reel_id} not found")
    publishers = {
        "telegram":  TelegramPublisher,
        "tiktok":    TikTokPublisher,
        "instagram": InstagramPublisher,
        "facebook":  FacebookPublisher,
    }
    if platform not in publishers:
        raise HTTPException(status_code=400, detail=f"Unknown platform: {platform}")
    return publishers[platform]().publish(reel.video_path, caption)


# ── Misc ──────────────────────────────────────────────────────────────────────

@app.get("/retention/cleanup")
def run_cleanup(db: Session = Depends(get_db)):
    cleanup()
    return {"status": "cleanup completed"}

@app.post("/detection/batch")
def run_batch(entity: str = "Bola Tinubu", db: Session = Depends(get_db)):
    try:
        from app.detection.batch import ContradictionBatchProcessor
        processor = ContradictionBatchProcessor(db_session=db)
        summary = processor.run(person_name=entity)
        return {"success": True, "results": summary}
    except Exception as e:
        return {"success": False, "error": str(e)}

from app.admin import approval
app.include_router(approval.router)

# ── Phase 15.2: Investigation CRUD ───────────────────────────────────────────
from app.api.investigations import router as investigation_router
app.include_router(investigation_router)

# ── Phase 15.2 Step 2: Topic generation ──────────────────────────────────────
from app.api.topic_generation import router as topic_router
app.include_router(topic_router)

# ── Phase 15.2 Step 3: Auto-search ───────────────────────────────────────────
from app.api.search import router as search_router
app.include_router(search_router)

# ── Phase 15.2 Step 4: Ephemeral ingest ──────────────────────────────────────
from app.api.ingest import router as ingest_router
app.include_router(ingest_router)

# ── Phase 15.3 Step 1: Contradiction detection ────────────────────────────────
from app.api.detection import router as detection_router
app.include_router(detection_router)

# ── Serve dashboard at /dashboard ─────────────────────────────────────────────
@app.get("/dashboard", response_class=HTMLResponse)
def serve_dashboard():
    """Serve the admin dashboard HTML."""
    html_path = FRONTEND_DIR / "index.html"
    if html_path.exists():
        return HTMLResponse(content=html_path.read_text())
    return HTMLResponse(content="<h1>Dashboard not found</h1><p>Check frontend/index.html</p>", status_code=404)
