# HYPOCRISY FACTORY — CURRENT STATUS
# Updated: 2026-06-06

## CLEAN ARCHITECTURE

### Root scripts:
- run.py           — start API server
- make_reel.py     — build reel with YouTube URLs
- publish_now.py   — publish to Telegram
- investigate.py   — autonomous investigation
- start_server.sh  — start server shell script

### Backend:
- app/pipeline.py              — main detection pipeline
- app/main.py                  — FastAPI server
- app/models.py                — database models
- app/detection/rule_based.py  — contradiction rules
- app/detection/llm_reasoner.py — LLM verification
- app/research/video_ingestion.py — transcribe + store
- app/research/speaker_diarizer.py — WHO is speaking
- app/reel/four_part_builder.py — build reel (Pillow)
- app/reel/clip_cutter.py       — cut video clips
- app/reel/generic_reel_builder.py — used by make_reel.py
- app/publishing/telegram.py   — publish to Telegram

## WHAT WORKS
- make_reel.py with explicit YouTube URLs → real clips → reel → Telegram ✅
- Speaker diarizer rejects anchors/reporters (heuristic) ✅
- Rule filter 7/7 tests passing ✅
- LLM reasoner 3/3 tests passing ✅

## WHAT NEEDS V2 BUILD
- Dashboard: keyword search (not URL input)
- Speaker diarization: full pyannote (needs HuggingFace token)
- 7-gate contradiction engine
- Human review queue
- Evidence-backed claim storage

## TO START SERVER:
  cd ~/reels && source .venv/bin/activate
  bash start_server.sh
  Open: http://localhost:8000/dashboard

## TO BUILD A REEL NOW:
  python3 make_reel.py \
    --entity "PERSON NAME" \
    --promise "short keywords from their old position" \
    --promise-url "https://youtube.com/watch?v=XXXX" \
    --reality "short keywords from their new position" \
    --reality-url "https://youtube.com/watch?v=YYYY" \
    --date-a "2019" --date-b "2022"
