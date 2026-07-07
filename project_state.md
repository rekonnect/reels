


# Video Contradiction Detection System

## Project Goal

Build a production-ready contradiction detection platform that:

1. Collects statements from external sources.
2. Stores statements in a database.
3. Detects contradictions between statements.
4. Scores contradiction confidence.
5. Persists contradiction records.
6. Generates short-form videos (reels) highlighting contradictions.
7. Supports both rule-based and semantic contradiction detection.
8. Provides reliable batch processing for large-scale statement analysis.

---

# Current Architecture

## Data Flow

Source Content
↓
Scraper
↓
Statement Storage
↓
Hybrid Contradiction Detection
↓
Contradiction Persistence
↓
Reel / Video Generation
↓
Publishing Pipeline

---

# Current Backend Status

## FastAPI Backend

Status: COMPLETE

Implemented:

* FastAPI application
* Routing structure
* Configuration system
* Database integration
* Startup lifecycle

Notes:

* Application successfully launches through uvicorn.
* Backend is operational.

---

## Database Layer

Status: COMPLETE

Implemented:

* SQLAlchemy integration
* Statement model
* Contradiction model
* Reel model
* Database session management

Current Contradiction Schema:

* id
* original_id
* contradict_id
* confidence
* explanation
* created_at

Important:

The Contradiction model currently DOES NOT contain:

* contradiction_type

Several implementation attempts incorrectly assumed this field existed.

This mismatch caused batch pipeline failures and test failures.

---

## Scraper System

Status: COMPLETE

Implemented:

* Statement scraping
* Persistence into database
* Test coverage

Verification:

* Scraper tests passing
* Database persistence verified

---

# Rule-Based Contradiction Detector

Status: COMPLETE

Implemented:

## Direct Negation Detection

Examples:

* always ↔ never
* allow ↔ forbid
* support ↔ oppose
* approve ↔ reject

## Semantic Token Overlap

Implemented:

* token extraction
* overlap scoring
* similarity calculations

## Confidence Scoring

Implemented:

* contradiction confidence values
* explanation generation

Verification:

Rule-based tests passing.

---

# Hybrid Contradiction Detector

Status: COMPLETE

Implemented:

## Rule-Based Detector Integration

Runs first.

Purpose:

Detect obvious contradictions with high certainty.

---

## LLM Detector Integration

Runs second.

Purpose:

Detect semantic contradictions that do not contain explicit negation terms.

Examples:

* selective enforcement
* double standards
* policy reversals
* semantic inconsistencies

---

## Conflict Resolution Hierarchy

Implemented logic:

### Case A

Rule-Based High Confidence

If rule confidence is very high:

* Trust rule-based result.
* Override weak LLM disagreement.

Reason:

Explicit negations are deterministic.

---

### Case B

Both Detectors Agree

If:

* Rule-Based = contradiction
* LLM = contradiction

Then:

* Increase confidence.
* Merge explanations.

---

### Case C

Rule Weak, LLM Strong

If:

* Rule confidence low
* LLM confidence high

Then:

* Prefer LLM output.

Reason:

Semantic contradictions may not use negation words.

---

### Case D

Detector Disagreement

If:

* Rule says contradiction
* LLM says no contradiction

OR

* LLM says contradiction
* Rule says no contradiction

Then:

* Reduce confidence.
* Include disagreement explanation.

---

## Temporal Scoring

Implemented:

* timestamp support
* temporal weighting

Fallback behavior:

If timestamps are missing:

* neutral temporal score used

If timestamps are equal:

* neutral temporal score used

No penalty applied.

---

## Explanation Synthesis

Implemented:

Single explanation field combines:

* Rule-Based explanation
* LLM explanation

Output remains schema-compatible.

---

# Test Suite Status

## Hybrid Detector Tests

Status: PASSING

Verified:

* initialization
* temporal scoring
* conflict resolution
* explanation synthesis
* output schema stability
* graceful fallback behavior
* contradiction type support

Total:

11 tests passing.

---

## Rule-Based Tests

Status: PASSING

Verified:

* direct negation
* reverse negation
* semantic reversal
* non-contradictions
* identical statements
* empty input handling

---

## Scraper Tests

Status: PASSING

Verified:

* scraping functionality
* persistence behavior

---

## Full Backend Test Status

Latest successful run:

22 tests passing

Coverage includes:

* Hybrid detector
* Rule-based detector
* Scraper
* Database setup

Status:

PASSING

---

# Major Issues Discovered During Development

## Issue 1

Running Tests Outside Virtual Environment

Observed Error:

ModuleNotFoundError: No module named 'sqlalchemy'

Cause:

Tests executed using system Python.

Resolution:

Always run:

source .venv/bin/activate

or

./.venv/bin/python

Status:

RESOLVED

---

## Issue 2

Syntax Error in rule_based.py

Observed:

Unterminated string literal.

Cause:

Malformed conflict keyword pair.

Resolution:

Fixed.

Status:

RESOLVED

---

## Issue 3

Database Initialization Problems

Observed:

sqlite3.OperationalError:
no such table: statements

Cause:

Database schema not initialized.

Additional observation:

Expected init_db() function did not exist.

Status:

PARTIALLY RESOLVED

Needs cleanup and standardized initialization workflow.

---

## Issue 4

Contradiction Model Mismatch

Observed:

Implementation attempted:

contradiction_type=

Actual model:

Does not contain contradiction_type.

Result:

TypeError:
invalid keyword argument for Contradiction

Status:

ACTIVE ARCHITECTURAL ISSUE

Must be resolved before batch pipeline stabilization.

Decision Required:

Option A:

Add contradiction_type column.

OR

Option B:

Remove contradiction_type usage everywhere.

---

## Issue 5

Test Database Pollution

Observed:

Expected:

3 statements

Actual:

6 statements

Cause:

Previous test runs reused same database.

Result:

Incorrect pair counts.

Example:

Expected:
pairs_analyzed = 3

Actual:
pairs_analyzed = 12

Status:

ACTIVE ISSUE

Requires proper test database isolation.

---

# Batch Detection Pipeline

Status: IN PROGRESS

Purpose:

Process stored statements in bulk and detect contradictions.

---

## Intended Production Requirements

### Canonical Contradiction Ordering

Purpose:

Prevent duplicate storage.

Always save:

(min_id, max_id)

instead of allowing:

(2,1)

and

(1,2)

as separate contradictions.

Status:

Partially implemented.

Needs verification.

---

### Duplicate Prevention

Purpose:

Prevent duplicate contradiction records.

Status:

Partially implemented.

Needs verification.

---

### Entity Isolation

Purpose:

One failing entity should not stop processing.

Desired behavior:

Entity A → success

Entity B → fail

Entity C → success

Status:

Partially implemented.

Needs SAVEPOINT validation.

---

### Structured Logging

Desired logging:

* entity
* statement count
* pairs analyzed
* pairs skipped
* contradictions found
* contradictions saved
* failures
* duration

Status:

Partially implemented.

---

### Performance Safeguards

Planned:

MAX_COMPARISONS_PER_ENTITY = 1000

TOKEN_OVERLAP_THRESHOLD = 0.3

MAX_DAYS_BETWEEN_STATEMENTS = 365

Status:

Not fully verified.

---

# Deepfake / AI Video Detection

Current Status: NOT IMPLEMENTED

The platform currently detects:

* contradictions
* semantic inconsistencies
* policy reversals
* selective enforcement
* double standards

The platform currently DOES NOT detect:

* deepfakes
* face swaps
* synthetic video
* AI-generated video
* voice cloning
* manipulated footage

Deepfake detection would require:

* computer vision models
* frame analysis
* forensic classifiers
* video authenticity pipelines

This is a separate future subsystem.

---

# Persistent Project State Tracking

## Milestone Entry Template

Use this template after every completed milestone.

## YYYY-MM-DD — <Milestone>

### Completed

* item
* item

### Files Changed

* path/file.py
* path/file2.py

### Verification

* command run
* result observed

### Remaining Risks

* issue
* issue

### Next Immediate Task

* next task

---

# Current Priority

DO NOT add new features until the batch pipeline is stable.

Priority order:

1. Resolve Contradiction model mismatch.
2. Fix test database isolation.
3. Verify canonical contradiction ordering.
4. Verify duplicate prevention.
5. Verify entity-level transaction isolation.
6. Complete batch pipeline hardening.
7. Achieve fully green test suite after hardening.
8. Only then proceed to reel generation and publishing workflows.

---

# Current Overall Status

| Component            | Status             |
| -------------------- | ------------------ |
| FastAPI Backend      | COMPLETE           |
| Database Models      | COMPLETE           |
| Scraper              | COMPLETE           |
| Rule-Based Detector  | COMPLETE           |
| Hybrid Detector      | COMPLETE           |
| Hybrid Tests         | PASSING            |
| Backend Test Suite   | PASSING (22 tests) |
| Batch Pipeline       | IN PROGRESS        |
| Duplicate Prevention | IN PROGRESS        |
| Canonical Ordering   | IN PROGRESS        |
| Entity Isolation     | IN PROGRESS        |
| Structured Logging   | IN PROGRESS        |
| Reel Generation      | NOT STARTED        |
| Publishing Pipeline  | NOT STARTED        |
| Deepfake Detection   | NOT IMPLEMENTED    |

---

# Next Immediate Task

Stabilize the batch contradiction pipeline by:

1. Resolving the Contradiction model mismatch.
2. Fixing test database isolation.
3. Verifying contradiction persistence.
4. Verifying duplicate prevention.
5. Completing orchestration hardening.
6. Re-running the full pytest suite.
7. Updating project_state.md after successful verification.

End of project state.




# Project State: The Hypocrisy Machine

## 1. Project Overview & Mission
The **Hypocrisy Machine** is an automated, high-velocity AI evidence pipeline designed to hold public figures accountable. The system accepts target inputs, scans available social media platforms and archival records to identify structural narrative shifts or contradictions, and programmatically compiles this evidence into viral short-form video assets.

---

## 2. Current Architecture & Module Map
The project is initialized inside the `~/reels` workspace. The system layout consists of four core Python modules to handle separate pipeline stages:

| Module File | Responsibility |
| :--- | :--- |
| `gateway.py` | Handles target name input, user configuration, orchestrates pipeline state, and interfaces with the OpenClaw agent runner. |
| `scraper.py` | Omnichannel ingestion engine. Responsible for targeting public figures across X/Twitter, Reddit, YouTube, TikTok, and media streams. |
| `matrix.py` | The analytical cross-examination engine ("Investigator Skill"). Compares historical data/tweets/interviews with current statements to isolate contradictions. |
| `presenter.py` | Content creation and automation engine. Generates the final high-retention video arrays using FFmpeg/media processing libraries. |

---

## 3. The 3-Clip Viral Video Template
Every video asset programmatically engineered by `presenter.py` must strict-follow this specific 3-clip retention layout:

1. **Clip 1: The Setup (The Present Claim)**
   * Captures a target individual defending their current policy, alliance, or stance with absolute certainty.
   * *Blueprint Example:* Daniel Bwala heavily defending the current administration's policies.
2. **Clip 2: The Receipt (The Historical Contradiction)**
   * A hard-cut directly to historical, archival media of the exact same person flatly contradicting Clip 1.
   * *Blueprint Example:* The Mehdi Hasan-style pivot—cutting to Bwala from a year prior operating as an opposition spokesperson, slamming the exact same policies.
3. **Clip 3: The Punchline (The Reaction)**
   * Stitches a silent, exasperated, **Khaby Lame-style** visual reaction asset (using popular green-screen templates or custom AI video avatars performing the iconic hand gesture).
   * *Dynamic Context Overlay:* Overlaid with algorithmic text/hooks such as:
     * *"Is he/she for real or living in fantasy land? 💀"*
     * *"The internet never forgets..."*
     * *"Make it make sense. ‍♂️"*

---

## 4. Feature Progress Tracking

- [x] **Phase 0: Workspace Setup**
  - [x] Initialize project directory (`~/reels`)
  - [x] Establish core workflow layout structure
  - [x] Instantiate empty placeholder modules (`gateway.py`, `scraper.py`, `matrix.py`, `presenter.py`)
- [/] **Phase 1: Baseline Specification**
  - [x] Complete project mission and architectural design
  - [ ] Write detailed functional specifications inside `specification.md`
- [ ] **Phase 2: Data & Extraction Logic**
  - [ ] Build target ingestion query inside `gateway.py`
  - [ ] Develop social media data extractors inside `scraper.py`
- [ ] **Phase 3: The Matrix (NLP Cross-Examination)**
  - [ ] Configure text/embedding comparison models to discover contradiction pairings
- [ ] **Phase 4: Automation & Rendering Engine**
  - [ ] Implement asset stitching, dynamic caption overlays, and Khaby reaction modules in `presenter.py`

---

## 5. Next Action Items
1. Sync this project state with the active OpenClaw session context.
2. Draft the companion `specification.md` file inside `specs/001_hypocrisy_engine/` outlining the function definitions for `gateway.py` and `scraper.py`.

# Video Contradiction Detection System (Reels / Hypocrisy Machine)

This document serves as the single source of truth for the project state, structural architecture, and historical milestones. It balances local execution optimizations with modular cloud enhancements to analyze public statements for contradictions and generate social media comparison videos.

---

## 1. System Architecture & Model Schema

### Core Database Layer (`backend/app/models.py`)
* **Statement:** Contains target statement ingestion metadata.
  * `id` (Integer, Primary Key)
  * `speaker` (String, Indexed)
  * `text` (Text)
  * `context` (Text, Nullable)
  * `local_video_path` (String, Nullable) — Path to the locally stored source video asset.
  * `start_timestamp` (Float, Default=0.0) — Precise video segment start boundary.
  * `end_timestamp` (Float, Default=0.0) — Precise video segment end boundary.
* **Contradiction:** Maps confirmed semantic discrepancies between ingestion nodes.
  * `id` (Integer, Primary Key)
  * `statement_a_id` (Integer, ForeignKey)
  * `statement_b_id` (Integer, ForeignKey)
  * `severity_score` (Float)
  * `rationale` (Text)
* **Reel:** Production compilation metrics tracking automated video variants.
  * `id` (Integer, Primary Key)
  * `contradiction_id` (Integer, ForeignKey('contradictions.id'), Nullable=False) — Direct transactional lifecycle link.
  * `reaction_asset_path` (String, Nullable) — Local path for overlay reactions or secondary b-roll.
  * `outro_text` (Text, Nullable) — Closing overlay text or context canvas call-out.
  * `status` (String, Default='pending') — Processing pipeline state engine.

### Research and Storage Layer (`backend/app/research/storage.py`)
* Fully localized execution resolving relative pathing conflicts.
* **Database Session Lifecycle Management:** Implements strict context-manager patterns ensuring database sessions explicitly close to avoid workspace resource exhaustion:
```python
  from app.db import SessionLocal

  def get_db():
      db = SessionLocal()
      try:
          yield db
      finally:
          db.close()



# Project State – Contradiction Reels

## Completed Features (as of 2026-05-31)

### 1. Batch Contradiction Pipeline (Production Hardened)
- **Canonical ordering**: All contradictions stored as `(original_id, contradict_id)` with `original_id < contradict_id`. Duplicate prevention at application and database level.
- **Entity‑level isolation**: Each entity processed in its own savepoint (`session.begin_nested()`); failures roll back only that entity.
- **Performance safeguards**:
  - Configurable max comparisons per entity (default 1000)
  - Token overlap prefilter (skip pairs with overlap < 0.3)
  - Optional timestamp distance filter (default 365 days)
- **Structured logging**: JSON‑ready logs for entity processed, contradictions saved, duplicates skipped, failures.
- **Test coverage**: All three batch tests pass (basic detection, duplicate prevention, fault isolation).

### 2. Reel Generation (Silent 4‑Part Video)
- Uses FFmpeg to create a 1080x1920 vertical MP4.
- Structure:
  1. Original claim (text + source + date)
  2. Contradictory claim (text + source + date)
  3. Reality check (neutral factual observation)
  4. Final question (“What do you think?”)
- No voiceover – text overlays only (Khaby‑style silent format).
- Videos stored in `backend/media/reels/`.

### 3. Admin Approval Workflow (API Endpoints)
- `GET /reels/pending` – list all unapproved reels.
- `POST /reels/{id}/approve` – approve a reel; automatically triggers publishing.
- `POST /reels/{id}/reject` – delete the reel.
- Approval status stored in `Reel.approved` column.

### 4. Publishing – Real Telegram Integration
- **Bot**: `@TrueFace1Bot` created via BotFather.
- **Token**: `8645200019:AAFe_k03kkAMaV2n_pmzG1uHhTkyCdetgQw`
- **Chat ID**: `8395114768` (personal Telegram account).
- On approval, the pipeline sends the reel video directly to the user’s Telegram chat using the `sendVideo` API.
- Verified working: manual test and API approval both succeed.
- Mock publishers for TikTok and Instagram are in place (ready for future API integration).

### 5. Database Schema (SQLAlchemy)
- `Statement` – entity, text, source_url, timestamp.
- `Contradiction` – original_id, contradict_id, confidence, explanation, created_at.
- `Reel` – original_id, contradiction_id, video_path, created_at, approved.
- `PublishJob` – reel_id, platform, status, created_at, completed_at.
- Unique constraints and foreign keys enforce data integrity.

### 6. Test Suite
- Batch detection tests: 3 passing.
- Scraper tests (placeholder) – some fixes applied.
- Models tests – updated to match canonical ordering.

## Next Steps (Priority Order)

| Priority | Task | Estimated Time | Benefit |
|----------|------|----------------|---------|
| 1 | **Real text scraper** (NewsAPI / RSS) | 30 min | Daily fresh statements → daily contradictions. |
| 2 | **Cron job** to run pipeline at 2am | 10 min | Fully automated detection → reel → publishing. |
| 3 | **Replace LLM model** (set `roberta-large-mnli`) | 15 min | Remove warning, catch subtle contradictions. |
| 4 | **Video ingestion + speech‑to‑text** (Whisper) | 2‑3 hours | Extract statements from video content (YouTube, Twitter). |
| 5 | **Deepfake / editing detection** | 1‑2 days | Ensure authenticity before publishing. |
| 6 | **Instagram / TikTok real publishing** | Weeks | Requires developer account and app review. |

## Known Issues / Warnings
- LLM warning: `Could not load LLM model from /models/local-llm` – pipeline falls back to rule‑based detector. Not critical for MVP.
- The placeholder scraper uses `example-news-site.com` – must be replaced with real source.

## Last Updated
2026-05-31 15:53 UTC

### 7. Real Scraper (NewsAPI)
- Integrated NewsAPI to fetch recent news headlines.
- API key stored in `.env`, added to `config.py`.
- `scrape_news(entity, max_results)` saves headlines as `Statement` objects.
- Tested with "Elon Musk" – successfully saved 5 statements.

06.01.2026

### 12. End‑to‑end success – first real contradiction reel published
- Video from Telegram (@officialasiwajubat/365) → transcribed → 23 statements.
- Detected contradiction (ID 6) between statement 27 and 33.
- Generated reel (ID 5) and approved via API.
- Reel successfully sent to Telegram chat via bot.

## What works now (production ready)
- YouTube/NewsAPI scraper (text)
- Telegram video download + Whisper transcription
- NLI‑based contradiction detection (roberta-large-mnli)
- Silent 4‑part reel generation (FFmpeg)
- Admin approval API
- Real Telegram publishing

## Known minor issues
- CUDA memory fragmentation warning – can be fixed by setting environment variable.
- No automatic reel generation on contradiction – can be added in one line.

## Next phase ideas
- Add speaker diarisation to attribute statements to specific persons.
- Integrate deepfake detection before publishing.
- Publish to Instagram/TikTok (requires app review).

## Last Updated
2026-06-01 – first full end‑to‑end success

