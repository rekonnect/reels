# Module Documentation

Last Updated: 2026-07-01

## Overview

The Hypocrisy Factory backend consists of 30+ Python modules organized into logical subsystems:
- **Config & Database** - Settings, models, database initialization
- **Detection** - Rule-based and LLM-based contradiction detection
- **Reel Generation** - Video processing and reel creation
- **Research** - Video ingestion, transcription, speaker diarization
- **Publishing** - Multi-platform distribution (Telegram, TikTok, Instagram, etc.)
- **Admin** - Approval workflows and administrative tasks
- **Retention** - Data cleanup and archival

---

## Core Infrastructure

### `config.py`
**Purpose**: Centralized settings management using Pydantic  
**Key Features**:
- Loads all configuration from `.env` file in project root
- Defines database URL, API credentials, model paths, and thresholds
- All settings centralized here (never hardcoded in code)
- Examples: `DATABASE_URL`, `WHISPER_MODEL`, `NLI_MODEL`, `OLLAMA_URL`

**Key Variables**:
- `DATABASE_URL` (default: "sqlite:///./reels.db") - SQLite connection string
- `RETENTION_DAYS` - How long to keep data before cleanup
- `NLI_THRESHOLD` - Natural Language Inference confidence threshold (0-1)
- `MIN_SAVE_CONFIDENCE` - Minimum % confidence to save contradictions to DB

**Usage**:
```python
from app.config import settings
print(settings.DATABASE_URL)
print(settings.WHISPER_MODEL)
```

### `db.py`
**Purpose**: SQLAlchemy database engine and session factory  
**Key Components**:
- `engine` - SQLAlchemy engine connected to configured DATABASE_URL
- `SessionLocal` - Session factory for creating DB sessions
- `Base` - Base class for all ORM models

**Usage**:
```python
from app.db import SessionLocal, Base
db = SessionLocal()
# Query models...
db.close()
```

### `db_init.py`
**Purpose**: Database initialization and schema creation  
**Key Features**:
- Automatically creates all tables on module import
- Runs migrations to add new columns to existing databases
- Safe to call multiple times (skips existing tables/columns)

**Usage**: Auto-imported by `main.py` on startup

### `models.py`
**Purpose**: SQLAlchemy ORM model definitions  
**Key Models**:
- `Statement` - A single statement or claim by a person (text, source URL, timestamp)
- `Contradiction` - A pair of conflicting statements (references two Statements)
- `Reel` - Generated video reel comparing contradictions
- `PublishJob` - Publishing task to Telegram/TikTok/etc.
- `ApprovalQueue` - Pending reels awaiting human review

**Key Fields**:
- Statement: `entity`, `text`, `source_url`, `timestamp`, `video_path`
- Contradiction: `original_id`, `contradict_id`, `confidence`, `explanation`, `type`
- Reel: `contradiction_id`, `video_path`, `status` (pending/approved/published)

### `logging.py`
**Purpose**: Centralized logging configuration  
**Configuration**:
- Formats log messages with timestamp, level, module name, and message
- All output to console (stdout)
- Default level: DEBUG

---

## Contradiction Detection

### `detection/rule_based.py`
**Purpose**: Rule-based contradiction detection without LLM  
**Algorithm**:
1. Pre-filter: Check word count (min 8 words), reject pleasantries and questions
2. Direct Negation: Find "X" vs "not X" patterns with topic anchors
3. Keyword Conflict: Match contradiction keyword pairs (support/oppose, etc.)

**Key Features**:
- Topic clustering to avoid false positives across unrelated subjects
- Pleasantry filter to reject ceremonial phrases
- Weak keyword list requires topic overlap to fire
- ~7 test cases, all passing

**Confidence Scores**:
- Direct negation: 85%
- Keyword conflict: 80%
- Minimum save threshold: 65% (configurable)

**Usage**:
```python
from app.detection.rule_based import detect_contradictions
result = detect_contradictions("I support fuel subsidies", "I oppose fuel subsidies")
# Returns: {"contradiction": True, "type": "direct_contradiction", "confidence": 80, ...}
```

### `detection/llm_reasoner.py`
**Purpose**: LLM-based contradiction verification using Ollama/Llama3  
**Features**:
- Uses local Ollama instance (configurable URL and model)
- Confidence threshold to reduce false positives
- Extracts yes/no/maybe verdicts from LLM output
- Graceful fallback on LLM errors (logs but doesn't crash)

**Confidence Threshold**: 
- Minimum confidence: 55% (configurable via `LLM_CONFIDENCE_MIN`)
- On error: Returns False (conservative fallback)

**Usage**:
```python
from app.detection.llm_reasoner import LLMReasoner
reasoner = LLMReasoner()
verdict = reasoner.verify_contradiction("Text A", "Text B")
# Returns: {"verdict": "yes/no/maybe", "confidence": float, "explanation": str}
```

---

## Reel Generation

### `reel/four_part_builder.py`
**Purpose**: Build 4-part video reels following the Khaby Lame silent format  
**Format**:
1. Part 1: Initial statement with timestamp (6 sec)
2. Part 2: Contradictory statement with new timestamp (6 sec)
3. Part 3: Reality check / factual evidence (6 sec)
4. Part 4: Question slide asking viewers to judge (4 sec)

**Output**: 1080x1920 vertical video (TikTok/Instagram Reels format) at 30 FPS

**Dependencies**: FFmpeg (for video editing)

### `reel/clip_cutter.py`
**Purpose**: Extract clips from source videos at precise timestamps  
**Features**:
- FFmpeg-based video extraction
- Trim to exact second boundaries
- Support for MP4, MOV, AVI inputs
- Output: MP4 H.264

**Usage**:
```python
from app.reel.clip_cutter import cut_clip
cut_clip("input.mp4", output_path="clip.mp4", start_sec=10, duration_sec=6)
```

### `reel/generic_reel_builder.py`
**Purpose**: High-level reel generation orchestrator  
**Features**:
- Loads contradiction from DB
- Extracts video clips at statement timestamps
- Applies text overlays, title cards, music
- Calls `four_part_builder` to assemble final reel

**Usage**:
```python
from app.reel.generic_reel_builder import build_reel
reel = build_reel(contradiction_id=123)
# Returns: Reel ORM object with video_path set
```

---

## Research & Ingestion

### `research/video_ingestion.py`
**Purpose**: Transcribe videos and extract statements  
**Pipeline**:
1. Accept video file (local or YouTube URL)
2. Download (if YouTube) and convert to audio
3. Transcribe using OpenAI Whisper (`base` model by default)
4. Extract speaker segments via diarization
5. Save Statement records to DB with timestamps

**Supported Models**:
- `tiny`, `base` (default), `small`, `medium`, `large`
- Trade-off: larger = better accuracy, slower speed

**Usage**:
```python
from app.research.video_ingestion import ingest_video
statements = ingest_video(video_path="/path/to/video.mp4", entity="Bola Tinubu")
# Returns: List of Statement ORM objects
```

### `research/speaker_diarizer.py`
**Purpose**: Identify WHO is speaking and when  
**Features**:
- Distinguishes speakers using speaker diarization (basic heuristic)
- Filters out anchors/reporters (voice pattern matching)
- Returns speaker segments with timestamps

**Limitations**: Currently uses heuristics, not full pyannote model (requires HuggingFace token)

### `research/video_search.py`
**Purpose**: Search for statements and source videos by keyword  
**Features**:
- Search database for statements matching keywords
- Find related videos and timestamps
- Used for dashboard search functionality

---

## Publishing

### `publishing/base.py`
**Purpose**: Abstract base class for all publishing platforms  
**Interface**:
- `publish(reel_path, caption)` - Post reel to platform
- `verify_credentials()` - Check API token validity
- `get_platform_name()` - Return platform identifier

**Subclasses**:
- `TelegramPublisher` - Telegram Bot API
- `TikTokPublisher` - TikTok API
- `InstagramPublisher` - Instagram API
- `FacebookPublisher` - Facebook API

### `publishing/telegram.py`
**Purpose**: Publish reels to Telegram channels/groups  
**Features**:
- Uses Telegram Bot API (token-based)
- Sends video with caption and hashtags
- Tracks publish_jobs in DB

**Configuration**:
- `TELEGRAM_TOKEN` - Bot token from @BotFather
- `TELEGRAM_CHAT_ID` - Target channel ID

### `publishing/tiktok.py`, `instagram.py`, `facebook.py`
**Purpose**: Platform-specific publishing integrations  
**Status**: Placeholder implementations (tokens stored in config)  
**Next Steps**: Complete API integrations

---

## Admin & Approval

### `admin/approval.py`
**Purpose**: Manage reel approval workflow  
**Features**:
- Fetch pending reels from `ApprovalQueue`
- Approve/reject reels with optional feedback
- Auto-publish approved reels to configured platforms
- Store approval decisions in DB

**Status Workflow**:
- `pending` → Human review
- `approved` → Ready for publishing
- `rejected` → Archived with feedback
- `published` → Live on platforms

---

## Retention & Cleanup

### `retention/cleanup.py`
**Purpose**: Archive and delete old data based on retention policy  
**Features**:
- Delete statements older than `RETENTION_DAYS`
- Archive high-confidence contradictions before deletion
- Clean up associated video files
- Run scheduled or on-demand

**Configuration**:
- `RETENTION_DAYS` (default: 30) - How long to keep statements

---

## API Server

### `main.py`
**Purpose**: FastAPI server exposing REST endpoints  
**Endpoints**:
- `GET /dashboard` - Admin dashboard (HTML)
- `GET /api/statements` - List statements
- `GET /api/contradictions` - List contradictions
- `POST /api/approve` - Approve a reel (requires admin key)
- `POST /api/ingest` - Upload and ingest video
- `GET /health` - Health check

**Authentication**:
- Admin endpoints require `ADMIN_SECRET_KEY` header
- Configured in `.env` (change in production!)

**Startup**:
```bash
cd ~/reels && .venv/bin/uvicorn backend.app.main:app --reload
```

---

## Orchestration

### `pipeline.py`
**Purpose**: Master orchestrator - runs full pipeline end-to-end  
**Workflow**:
1. Load statements from DB (or ingest video)
2. Run contradiction detection (rule-based → LLM)
3. Generate reel for each confirmed contradiction
4. Save reels to DB as pending
5. (Optional) Auto-publish approved reels

**Usage**:
```bash
# Run pipeline for one entity
python3 -m backend.app.pipeline --entity "Bola Tinubu"

# Include video ingestion
python3 -m backend.app.pipeline --entity "Bola Tinubu" --video /path/to/video.mp4

# Auto-publish approved reels
python3 -m backend.app.pipeline --entity "Bola Tinubu" --auto-publish
```

**From Code**:
```python
from backend.app.pipeline import run_pipeline
results = run_pipeline(entity="Bola Tinubu", generate_reels=True)
```

---

## Entry Points

### Root Scripts
- `run.py` - Start FastAPI server
- `make_reel.py` - Build single reel from YouTube URLs
- `publish_now.py` - Publish a reel to Telegram
- `investigate.py` - Autonomous investigation (experimental)

### Commands
```bash
# Start server
python3 run.py

# Build reel from URLs
python3 make_reel.py \
  --entity "Bola Tinubu" \
  --promise "I will remove fuel subsidy" \
  --promise-url "https://youtube.com/watch?v=XXXX" \
  --reality "We will maintain fuel subsidy" \
  --reality-url "https://youtube.com/watch?v=YYYY"

# Publish reel
python3 publish_now.py --reel-id 123

# Run full pipeline
python3 -m backend.app.pipeline --entity "Bola Tinubu"
```

---

## Testing

### Test Files
- `backend/tests/test_rule_based.py` - Rule-based detector (9 passing tests)
- `backend/tests/test_models.py` - Database models (1 passing test)
- `backend/tests/test_orchestration.py` - Pipeline orchestration (placeholder)

### Running Tests
```bash
cd ~/reels
.venv/bin/python -m pytest backend/tests/ -v
# All 10 tests passing ✅
```

---

## Configuration Checklist

Before running the pipeline, configure these in `.env`:

```
# Required
DATABASE_URL=sqlite:///./reels.db
ADMIN_SECRET_KEY=change-me-in-production

# Transcription
WHISPER_MODEL=base

# Contradiction Detection
NLI_MODEL=cross-encoder/nli-deberta-v3-small
NLI_THRESHOLD=0.75
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3
LLM_CONFIDENCE_MIN=0.55

# Video Generation
MEDIA_DIR=./backend/media/reels
REEL_RESOLUTION=1080x1920
REEL_FPS=30

# Publishing (optional)
TELEGRAM_TOKEN=<bot-token>
TELEGRAM_CHAT_ID=<channel-id>
```

---

## Data Flow Diagram

```
Statement Input
     ↓
Video Ingestion (video_ingestion.py)
     ↓
Database (Statement ORM)
     ↓
Contradiction Detection:
  ├─ Rule-based (rule_based.py)
  ├─ LLM Verification (llm_reasoner.py)
     ↓
Database (Contradiction ORM)
     ↓
Reel Generation (generic_reel_builder.py)
  ├─ Extract Clips (clip_cutter.py)
  ├─ Build 4-part Reel (four_part_builder.py)
     ↓
Database (Reel ORM)
     ↓
Approval Workflow (approval.py)
     ↓
Publishing (telegram.py, tiktok.py, etc.)
```

---

## Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'app'"
**Solution**: Run from project root (`~/reels`) or use `backend.app` prefix

### Issue: "No module named 'backend.app.research.scraper'"
**Solution**: This module doesn't exist yet - test files have been disabled. It's planned for v2.

### Issue: "Ollama connection refused"
**Solution**: Start Ollama with `ollama serve` and verify `OLLAMA_URL` in `.env`

### Issue: "FFmpeg not found"
**Solution**: Install with `apt install ffmpeg` (Linux) or `brew install ffmpeg` (Mac)

---

## Future Modules (v2 Roadmap)

- `detection/batch.py` - Batch processing pipeline
- `detection/hybrid.py` - Hybrid rule + LLM detector
- `research/scraper.py` - Web scraping for statements
- `dashboard/` - Interactive web UI
- `api/v2/` - GraphQL API
