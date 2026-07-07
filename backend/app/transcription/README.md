# Transcription & Speaker Processing – Phase 2 Design

This package implements the **Transcription & Speaker Processing** pipeline.

The pipeline (to be fully implemented later) will:

1. Extract audio from a stored video file.
2. Run ASR (e.g., Whisper) to obtain a transcript with confidence scores.
3. Perform speaker diarization (e.g., Pyannote‑audio) to assign speaker labels.
4. Align timestamps back to the original video and store each statement in the
   `statements` table.

The current scaffold provides:

* `api.py` – FastAPI router with a placeholder endpoint to trigger processing.
* `processor.py` – Stub functions (`extract_audio`, `transcribe_audio`,
  `diarize_segments`, `store_statements`).

Future work will flesh out these functions, add Celery tasks for async
processing, and write comprehensive tests.
