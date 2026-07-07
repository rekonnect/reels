"""Utility functions for the Transcription & Speaker Processing service (Phase 2).

This module provides **stub implementations** for the steps required to turn a
stored video into timestamped, speaker‑attributed statements.  Real
implementations (ffmpeg audio extraction, Whisper ASR, Pyannote diarization,
database upserts) will be added later.
"""

from __future__ import annotations

from typing import List, Dict

# Lazy imports to avoid circular dependencies at import time.
from app.acquisition.models import Video  # type: ignore
from app.models import Statement  # Existing statement model


def extract_audio(video_path: str) -> str:
    """Extract audio from *video_path* and return the path to the audio file.

    In production this would invoke ``ffmpeg``.  The stub simply returns a
    ``.wav`` filename derived from the video path.
    """
    return f"{video_path}.wav"


def transcribe_audio(audio_path: str) -> List[Dict]:
    """Run ASR on *audio_path* and return a list of transcript segment dicts.

    Each dict should contain ``text``, ``confidence`` (0‑1), ``start`` and
    ``end`` timestamps.  The stub returns an empty list.
    """
    return []


def diarize_segments(transcript: List[Dict]) -> List[Dict]:
    """Assign speaker labels to each transcript segment.

    The stub copies the input and adds a placeholder ``speaker`` field and a
    ``diarization_confidence`` set to ``None``.
    """
    diarized: List[Dict] = []
    for seg in transcript:
        new_seg = seg.copy()
        new_seg["speaker"] = "unknown"
        new_seg["diarization_confidence"] = None
        diarized.append(new_seg)
    return diarized


def store_statements(db_session, video: Video, diarized_segments: List[Dict]):
    """Persist diarized segments as ``Statement`` rows linked to *video*.

    The function checks for existing statements with the same ``video_path``
    and ``video_timestamp`` to avoid duplicates.  This stub simply iterates and
    creates ``Statement`` objects without committing – real logic will handle
    idempotency and session management.
    """
    for seg in diarized_segments:
        # Simple duplicate check based on video_path and start timestamp
        existing = (
            db_session.query(Statement)
            .filter(
                Statement.video_path == video.storage_path,
                Statement.video_timestamp == seg.get("start"),
            )
            .first()
        )
        if existing:
            continue
        stmt = Statement(
            entity=seg.get("speaker", "unknown"),
            text=seg.get("text", ""),
            source_url=video.source_url,
            video_path=video.storage_path,
            video_timestamp=seg.get("start"),
            video_timestamp_end=seg.get("end"),
            asr_confidence=seg.get("confidence"),
            diarization_confidence=seg.get("diarization_confidence"),
        )
        db_session.add(stmt)
    # Caller is responsible for committing the session.
    return
