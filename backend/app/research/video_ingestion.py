"""
video_ingestion.py — Download, transcribe, and store video statements.
"""
from __future__ import annotations
import asyncio, logging, os, re, json
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

WHISPER_MODEL     = os.getenv("WHISPER_MODEL", "small")
TELEGRAM_API_ID   = os.getenv("TELEGRAM_API_ID", "")
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")
SESSION_NAME      = os.getenv("TELEGRAM_SESSION_NAME", "session")
MEDIA_DOWNLOAD_DIR = Path(os.getenv("MEDIA_DOWNLOAD_DIR", "./backend/media/downloads"))
MEDIA_DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
MIN_SENTENCE_WORDS = int(os.getenv("MIN_STATEMENT_WORDS", "8"))

_whisper_model = None

def _get_whisper():
    global _whisper_model
    if _whisper_model is None:
        import whisper
        logger.info("Loading Whisper model: %s", WHISPER_MODEL)
        _whisper_model = whisper.load_model(WHISPER_MODEL)
    return _whisper_model

def transcribe_video(video_path: str) -> list:
    """Transcribe a video file. Returns [] if no audio."""
    import subprocess
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0", video_path],
        capture_output=True, text=True,
    )
    if "audio" not in probe.stdout:
        logger.warning("No audio stream in %s", video_path)
        return []
    model = _get_whisper()
    logger.info("Transcribing: %s", video_path)
    try:
        result = model.transcribe(
            video_path, word_timestamps=True, language="en", verbose=False,
            initial_prompt="Nigerian political interview. Topics: government, corruption, election, APC, PDP, Tinubu, Nigeria.",
            temperature=0.0, condition_on_previous_text=True, no_speech_threshold=0.6,
        )
    except RuntimeError as e:
        logger.error("Whisper failed: %s", e)
        return []
    sentences = []
    for seg in result.get("segments", []):
        text  = seg.get("text", "").strip()
        start = float(seg.get("start", 0.0))
        end   = float(seg.get("end",   0.0))
        if not text: continue
        parts = re.split(r"(?<=[.!?])\s+", text)
        if len(parts) <= 1:
            sentences.append({"text": text, "start": start, "end": end})
        else:
            total = sum(len(p) for p in parts); cursor = start
            for part in parts:
                if not part.strip(): continue
                frac = len(part) / max(total, 1)
                pend = cursor + (end - start) * frac
                sentences.append({"text": part.strip(), "start": round(cursor, 2), "end": round(pend, 2)})
                cursor = pend
    logger.info("Transcribed %d segments → %d sentences", len(result.get("segments", [])), len(sentences))
    return sentences

def filter_sentences(sentences: list, min_words: int = MIN_SENTENCE_WORDS) -> list:
    kept = []
    for s in sentences:
        if len(s["text"].split()) < min_words: continue
        if s["text"].lower().strip() in {"um","uh","hmm","ah","er","okay","ok","yeah","yes","no"}: continue
        kept.append(s)
    return kept

def save_statements(sentences, entity, video_path, source_url="", recorded_at=None, db_session=None):
    if db_session is None:
        try: from app.db import SessionLocal
        except ImportError: from backend.app.db import SessionLocal
        db_session = SessionLocal(); close_session = True
    else: close_session = False
    try: from app.models import Statement
    except ImportError: from backend.app.models import Statement

    abs_video_path = str(Path(video_path).resolve()) if video_path else None
    saved = 0
    for i, s in enumerate(sentences):
        text = s["text"].strip()
        if not text: continue
        ts_end = sentences[i+1]["start"] if i+1 < len(sentences) else s.get("end", s["start"]+7.0)
        db_session.add(Statement(
            entity=entity, text=text, source_url=source_url,
            video_path=abs_video_path,
            video_timestamp=s["start"],
            video_timestamp_end=round(ts_end, 2),
            timestamp=recorded_at or datetime.utcnow(),
        ))
        saved += 1
    try:
        db_session.commit()
        logger.info("Saved %d statements for '%s'", saved, entity)
    except Exception as e:
        db_session.rollback(); logger.error("Save failed: %s", e); saved = 0
    finally:
        if close_session: db_session.close()
    return saved

def ingest_local_video(video_path, entity, source_url="", recorded_at=None, db_session=None):
    """Transcribe and ingest a local video file. No Telegram needed."""
    # Extract real upload date from yt-dlp metadata if available
    if recorded_at is None:
        p = Path(video_path)
        for info_path in [p.parent/(p.stem+".info.json"), Path(str(video_path)+".info.json")]:
            if info_path.exists():
                try:
                    meta = json.loads(info_path.read_text())
                    ud = meta.get("upload_date", "")
                    if ud and len(ud) == 8:
                        recorded_at = datetime.strptime(ud, "%Y%m%d")
                        logger.info("Real upload date: %s", recorded_at.strftime("%Y-%m-%d"))
                        break
                except Exception: pass

    sentences = transcribe_video(video_path)

    # Speaker diarization: only keep sentences where TARGET is speaking
    try:
        from app.research.speaker_diarizer import get_target_segments
    except ImportError:
        get_target_segments = None

    if get_target_segments:
        target_segs = get_target_segments(
            audio_path=video_path,
            whisper_segments=sentences,
            target_name=entity,
            min_words=MIN_SENTENCE_WORDS,
        )
        if target_segs:
            filtered = [{"text": s.text, "start": s.start, "end": s.end}
                        for s in target_segs]
            logger.info("Speaker filter: %d/%d kept for '%s'",
                        len(filtered), len(sentences), entity)
        else:
            logger.warning("No target segments found for '%s' — using all", entity)
            filtered = filter_sentences(sentences)
    else:
        filtered = filter_sentences(sentences)

    n = save_statements(filtered, entity=entity,
                        video_path=str(Path(video_path).resolve()),
                        source_url=source_url, recorded_at=recorded_at,
                        db_session=db_session)
    return {"video": video_path, "entity": entity,
            "sentences_found": len(sentences),
            "speaker_filtered": len(filtered),
            "statements_saved": n}

async def _ingest_channel_async(channel, entity, limit=20, db_session=None):
    try: from telethon import TelegramClient
    except ImportError: raise RuntimeError("pip install telethon")
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        raise RuntimeError("Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env")
    stats = {"channel": channel, "entity": entity, "videos_downloaded": 0, "statements_saved": 0, "errors": 0}
    async with TelegramClient(SESSION_NAME, int(TELEGRAM_API_ID), TELEGRAM_API_HASH) as client:
        async for msg in client.iter_messages(channel, limit=limit):
            if not (msg.video or (msg.document and getattr(msg.document,"mime_type","").startswith("video/"))): continue
            out = MEDIA_DOWNLOAD_DIR / f"tg_{msg.chat_id}_{msg.id}.mp4"
            if not out.exists():
                await client.download_media(msg, file=str(out))
            stats["videos_downloaded"] += 1
            try:
                result = ingest_local_video(str(out), entity=entity,
                    source_url=f"https://t.me/{channel}/{msg.id}",
                    recorded_at=msg.date.replace(tzinfo=None) if msg.date else None,
                    db_session=db_session)
                stats["statements_saved"] += result.get("statements_saved", 0)
            except Exception as e:
                logger.error("Transcription failed: %s", e); stats["errors"] += 1
    return stats

def ingest_channel(channel, entity, limit=20, db_session=None):
    return asyncio.run(_ingest_channel_async(channel, entity, limit=limit, db_session=db_session))
