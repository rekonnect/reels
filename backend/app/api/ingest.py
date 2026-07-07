"""
ingest.py — Ephemeral video ingestion for investigations.
Phase 15.2 Step 4.
Download → transcribe → save statements → DELETE video immediately.
"""
from __future__ import annotations
import logging, os, subprocess, tempfile
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

try:
    from app.db import SessionLocal
    from app.models import Investigation, InvestigationSource
except ImportError:
    from backend.app.db import SessionLocal
    from backend.app.models import Investigation, InvestigationSource

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/investigations", tags=["investigations"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def _get_or_404(db, inv_id):
    inv = db.query(Investigation).filter(Investigation.id == inv_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail=f"Investigation {inv_id} not found")
    return inv

def _get_url(source):
    if hasattr(source, "url") and source.url:
        return source.url
    if hasattr(source, "source_name") and source.source_name:
        if source.source_name.startswith("http"):
            return source.source_name
    return None

def _download(url, output_path):
    try:
        r = subprocess.run(
            ["yt-dlp", "--format", "bestvideo[height<=480]+bestaudio/best[height<=480]/best",
             "--merge-output-format", "mp4", "--match-filter", "duration < 1800",
             "--output", output_path, "--no-playlist", "--quiet", "--no-warnings", url],
            capture_output=True, text=True, timeout=180,
        )
        return r.returncode == 0 and Path(output_path).exists()
    except Exception as e:
        logger.warning("Download failed %s: %s", url, e)
        return False

def _save_stmts(sentences, entity, source_url, investigation_id, db):
    result = db.execute(text("PRAGMA table_info(statements)"))
    cols = {row[1] for row in result}
    saved = 0
    now = datetime.utcnow().isoformat()
    for i, s in enumerate(sentences):
        txt = s.get("text", "").strip()
        if not txt or len(txt.split()) < 5:
            continue
        ts = s.get("start", 0.0)
        te = sentences[i+1]["start"] if i+1 < len(sentences) else s.get("end", ts+7.0)
        fields = {"entity": entity, "text": txt, "source_url": source_url, "timestamp": now}
        if "investigation_id" in cols: fields["investigation_id"] = investigation_id
        if "video_path"       in cols: fields["video_path"]       = source_url
        if "video_timestamp"  in cols: fields["video_timestamp"]  = round(ts, 2)
        if "video_timestamp_end" in cols: fields["video_timestamp_end"] = round(te, 2)
        if "source_platform"  in cols: fields["source_platform"]  = "youtube"
        c = ", ".join(fields.keys())
        p = ", ".join(f":{k}" for k in fields.keys())
        try:
            db.execute(text(f"INSERT INTO statements ({c}) VALUES ({p})"), fields)
            saved += 1
        except Exception as e:
            logger.warning("Failed to save statement: %s", e)
    try:
        db.commit()
    except Exception:
        db.rollback()
        saved = 0
    return saved

@router.post("/{investigation_id}/ingest_videos")
def ingest_videos(
    investigation_id: int,
    max_videos: int = 5,
    min_trust: float = 0.45,
    db: Session = Depends(get_db),
):
    """Ephemeral: download → transcribe → save → DELETE. Zero permanent storage."""
    inv = _get_or_404(db, investigation_id)
    sources = db.query(InvestigationSource).filter(
        InvestigationSource.investigation_id == investigation_id
    ).all()
    if not sources:
        raise HTTPException(400, "No videos found. Run start_search first.")

    candidates = []
    for src in sources:
        url = _get_url(src)
        if not url: continue
        trust = getattr(src, "trust_score", 0.5) or 0.5
        if trust >= min_trust:
            candidates.append({"url": url, "trust": trust})
    candidates.sort(key=lambda x: x["trust"], reverse=True)
    to_process = candidates[:max_videos]
    if not to_process:
        raise HTTPException(400, f"No videos with trust >= {min_trust}")

    try:
        from app.research.video_ingestion import transcribe_video, filter_sentences
    except ImportError:
        from backend.app.research.video_ingestion import transcribe_video, filter_sentences

    results = []
    total = 0
    tmp = Path(tempfile.mkdtemp(prefix="inv_"))

    try:
        for i, c in enumerate(to_process):
            url = c["url"]
            vpath = str(tmp / f"v_{i}.mp4")
            logger.info("Processing %d/%d: %s", i+1, len(to_process), url)

            if not _download(url, vpath):
                results.append({"url": url, "status": "download_failed", "statements_saved": 0})
                continue

            size_mb = Path(vpath).stat().st_size / (1024*1024)
            try:
                sentences = transcribe_video(vpath)
                filtered  = filter_sentences(sentences)
            except Exception as e:
                results.append({"url": url, "status": "transcription_failed",
                                 "statements_saved": 0, "error": str(e)})
                try: os.unlink(vpath)
                except: pass
                continue

            n = _save_stmts(filtered, inv.subject, url, investigation_id, db)
            total += n

            try: os.unlink(vpath)
            except: pass

            results.append({"url": url, "status": "ok", "size_mb": round(size_mb, 1),
                             "statements_saved": n, "sentences_found": len(sentences)})
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    db.execute(text(
        "UPDATE investigations SET statements_extracted = statements_extracted + :n, "
        "updated_at = :now WHERE id = :id"
    ), {"n": total, "now": datetime.utcnow().isoformat(), "id": investigation_id})
    db.commit()

    ok  = [r for r in results if r["status"] == "ok"]
    bad = [r for r in results if r["status"] != "ok"]
    return {
        "investigation_id":  investigation_id,
        "subject":           inv.subject,
        "videos_processed":  len(results),
        "videos_successful": len(ok),
        "videos_failed":     len(bad),
        "statements_saved":  total,
        "storage_used_mb":   0,
        "results":           results,
        "next_step":         f"/investigations/{investigation_id}/run_detection",
    }
