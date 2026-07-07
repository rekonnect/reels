# REPOSITORY AUDIT REPORT
## Phase 15.2 Preparation - Complete Technical Debt Analysis

---

## 1. CANONICAL DIRECTORY TREE

### Top-Level Classification

| Directory/File | Category | Notes |
|----------------|----------|-------|
| `backend/app/` | **Active Application** | Main application code |
| `backend/backend/` | **Legacy Code** | Duplicate empty structure |
| `backend/media/` | **Active Application** | Primary media storage |
| `backend/backend/media/` | **Legacy Code** | Duplicate of media/ |
| `backend/benchmark/` | **Active Application** | Benchmark data |
| `backend/logs/` | **Generated Files** | Log outputs |
| `backend/tests/` | **Tests** | Test suite |
| `backend/__pycache__/` | **Cache** | Python bytecode cache |
| `backend/.pytest_cache/` | **Cache** | Pytest cache |
| `backend/.mypy_cache/` | **Cache** | MyPy cache |
| `backend/.venv/` | **Virtual Environment** | Python virtual env |
| `backend/*.session` | **Generated Files** | Session files (6 files) |
| `backend/*.log` | **Generated Files** | Log files (3 files) |
| `backend/*.db` | **Generated Files** | SQLite databases (2 files) |
| `backend/*.png` | **Generated Files** | Image files |
| `backend/migrate_db.py` | **Scripts** | Migration script |
| `backend/migrate_db_phase15.py` | **Scripts** | Phase 15 migration |
| `backend/requirements.txt` | **Active Application** | Dependencies |
| `backend/README.md` | **Documentation** | Backend docs |
| `frontend/` | **Active Application** | Frontend code |
| `frontend/index.html.old` | **Generated Files** | Backup |
| `frontend/index.html.v2backup` | **Generated Files** | Backup |
| `docs/` | **Documentation** | Project docs |
| `src/` | **Legacy Code** | Old source structure |
| `app/` | **Legacy Code** | Duplicate of backend/app |
| `tests/` | **Tests** | Duplicate of backend/tests |
| `run.py` | **Scripts** | Entry point |
| `investigate.py` | **Scripts** | Investigation script |
| `make_reel.py` | **Scripts** | Reel generation |
| `publish_now.py` | **Scripts** | Publishing script |
| `start_server.sh` | **Scripts** | Startup script |
| `*.mp4` | **Generated Files** | Video files (root) |
| `reels.db` | **Generated Files** | Root database |
| `test.db` | **Generated Files** | Root test database |
| `test.mp4` | **Generated Files** | Root test video |
| `test_cut.mp4` | **Generated Files** | Root test video |
| `test_tinubu.mp4` | **Generated Files** | Root test video |
| `reality_frame.jpg` | **Generated Files** | Root image |
| `speech_tinubu_2022.mp4` | **Generated Files** | Root video |
| `speech_tinubu_subsidy_gone.mp4` | **Generated Files** | Root video |
| `video_ingestion_session.session` | **Generated Files** | Root session |
| `.cline_state.md` | **Generated Files** | IDE state |
| `.openclaw_context` | **Generated Files** | IDE context |
| `AGENTS.md` | **Documentation** | Agent instructions |
| `architecture_audit_report.md` | **Documentation** | This report |
| `MODULES.md` | **Documentation** | Module docs |
| `plan_created.md` | **Documentation** | Plan docs |
| `project_state.md` | **Documentation** | State docs |
| `STATUS.md` | **Documentation** | Status docs |
| `STABILIZATION_REPORT.md` | **Documentation** | Stabilization docs |
| `spec.md` | **Documentation** | Specification |
| `speckit.constitution` | **Documentation** | Constitution |

### Active Application Structure (backend/app/)

```
backend/app/
├── __init__.py
├── config.py
├── db.py
├── logging.py
├── main.py
├── pipeline.py
├── models.py                    ← LEGACY (to be removed)
├── acquisition/
│   ├── __init__.py              ← EMPTY
│   ├── api.py
│   └── models.py
├── admin/
│   ├── __init__.py              ← EMPTY
│   └── approval.py
├── api/
│   └── investigation_router.py
├── claim_extraction/
│   ├── __init__.py              ← EMPTY
│   ├── api.py
│   ├── models.py
│   ├── processor.py
│   └── README.md
├── detection/
│   ├── __init__.py              ← EMPTY
│   ├── llm_reasoner.py
│   └── rule_based.py
├── models/
│   ├── __init__.py              ← BROKEN IMPORTS
│   └── investigation.py
├── orchestration/
│   ├── context_manager.py
│   ├── investigation_orchestrator.py
│   └── stage_transition.py
├── publishing/
│   ├── __init__.py              ← EMPTY
│   ├── base.py
│   ├── facebook.py
│   ├── instagram.py
│   ├── telegram.py
│   └── tiktok.py
├── reel/
│   ├── __init__.py              ← EMPTY
│   ├── clip_cutter.py
│   ├── four_part_builder.py
│   └── generic_reel_builder.py
├── research/
│   ├── __init__.py              ← EMPTY
│   ├── speaker_diarizer.py
│   ├── video_ingestion.py
│   └── video_search.py
├── retention/
│   ├── __init__.py              ← EMPTY
│   └── cleanup.py
├── services/
│   ├── __init__.py              ← EMPTY
│   └── investigation.py
└── transcription/
    ├── __init__.py              ← EMPTY
    ├── api.py
    ├── processor.py
    └── README.md
```

---

## 2. DUPLICATE IMPLEMENTATIONS

### 2.1 Model Architecture (CRITICAL)

| Duplicate | Actually Imported? | Dead? | Canonical |
|-----------|-------------------|-------|-----------|
| `backend/app/models.py` | Yes (legacy imports) | No (active) | **REMOVE** - migrate to models/ |
| `backend/app/models/` | Yes (package) | No | **KEEP** - canonical package |
| `backend/app/models/__init__.py` | No (broken) | Yes (broken) | **FIX** - proper exports |
| `backend/app/models/investigation.py` | Yes | No | **KEEP** - Investigation aggregate |

**Resolution:** Migrate Statement, Contradiction, Reel, PublishJob from models.py to individual files in models/, fix __init__.py, remove models.py.

### 2.2 Backend Directory Duplication

| Duplicate | Actually Imported? | Dead? | Canonical |
|-----------|-------------------|-------|-----------|
| `backend/media/` | Yes | No | **KEEP** |
| `backend/backend/media/` | No | Yes | **REMOVE** |
| `backend/backend/` | No | Yes | **REMOVE** |

### 2.3 Acquisition vs Research

| Duplicate | Actually Imported? | Dead? | Canonical |
|-----------|-------------------|-------|-----------|
| `backend/app/acquisition/api.py` | Yes | No | **KEEP** |
| `backend/app/acquisition/models.py` | Yes | No | **KEEP** |
| `backend/app/research/video_ingestion.py` | Unknown | Likely | **MOVE** to acquisition/ |
| `backend/app/research/video_search.py` | Unknown | Likely | **MOVE** to acquisition/ |
| `backend/app/research/speaker_diarizer.py` | Unknown | Likely | **MOVE** to acquisition/ |

### 2.4 Reel Builders

| File | Actually Imported? | Dead? | Canonical |
|------|-------------------|-------|-----------|
| `backend/app/reel/clip_cutter.py` | Yes | No | **KEEP** |
| `backend/app/reel/four_part_builder.py` | Yes | No | **KEEP** |
| `backend/app/reel/generic_reel_builder.py` | Yes | No | **KEEP** |

**Note:** Three builders exist - may need consolidation but all appear active.

### 2.5 Publishing Implementations

| File | Actually Imported? | Dead? | Canonical |
|------|-------------------|-------|-----------|
| `backend/app/publishing/base.py` | Yes | No | **KEEP** (abstract) |
| `backend/app/publishing/telegram.py` | Yes | No | **KEEP** (real) |
| `backend/app/publishing/facebook.py` | Unknown | Placeholder | **KEEP** |
| `backend/app/publishing/instagram.py` | Unknown | Placeholder | **KEEP** |
| `backend/app/publishing/tiktok.py` | Unknown | Placeholder | **KEEP** |

### 2.6 Migration Files

| File | Actually Imported? | Dead? | Canonical |
|------|-------------------|-------|-----------|
| `backend/migrate_db.py` | Yes (scripts) | No | **KEEP** |
| `backend/migrate_db_phase15.py` | Yes (scripts) | No | **KEEP** |

### 2.7 API Routers

| File | Actually Imported? | Dead? | Canonical |
|------|-------------------|-------|-----------|
| `backend/app/api/investigation_router.py` | Yes | No | **KEEP** |
| `backend/app/acquisition/api.py` | Yes | No | **KEEP** |
| `backend/app/claim_extraction/api.py` | Yes | No | **KEEP** |
| `backend/app/transcription/api.py` | Yes | No | **KEEP** |

### 2.8 Root vs Backend App

| Duplicate | Actually Imported? | Dead? | Canonical |
|-----------|-------------------|-------|-----------|
| `app/` (root) | No | Yes | **REMOVE** |
| `backend/app/` | Yes | No | **KEEP** |
| `tests/` (root) | No | Yes | **REMOVE** |
| `backend/tests/` | Yes | No | **KEEP** |
| `src/` (root) | No | Yes | **REMOVE** |

---

## 3. DEAD CODE CANDIDATES

### Empty `__init__.py` Files (Never Imported)

| Filename | Purpose | Imported Anywhere? | Safe to Delete? |
|----------|---------|-------------------|-----------------|
| `backend/app/admin/__init__.py` | Package marker | No | **YES** |
| `backend/app/reel/__init__.py` | Package marker | No | **YES** |
| `backend/app/research/__init__.py` | Package marker | No | **YES** |
| `backend/app/retention/__init__.py` | Package marker | No | **YES** |
| `backend/app/services/__init__.py` | Package marker | No | **YES** |
| `backend/app/acquisition/__init__.py` | Package marker | No | **YES** |
| `backend/app/detection/__init__.py` | Package marker | No | **YES** |
| `backend/app/claim_extraction/__init__.py` | Package marker | No | **YES** |
| `backend/app/transcription/__init__.py` | Package marker | No | **YES** |
| `backend/app/publishing/__init__.py` | Package marker | No | **YES** |

### Broken/Unused Files

| Filename | Purpose | Imported Anywhere? | Safe to Delete? |
|----------|---------|-------------------|-----------------|
| `backend/app/models/__init__.py` | Model exports | No (broken) | **NO - fix instead** |
| `test_circular_mapping.py` | Test artifact | No | **YES** |
| `test_phase15_migration.py` | Dev test | No | **YES** |
| `backend/app/db_init.py` | Redundant init | No | **YES** |
| `frontend/index.html.old` | Backup | No | **YES** |
| `frontend/index.html.v2backup` | Backup | No | **YES** |

### Duplicate Root Directories

| Filename | Purpose | Imported Anywhere? | Safe to Delete? |
|----------|---------|-------------------|-----------------|
| `app/` (root) | Old app | No | **YES** |
| `tests/` (root) | Old tests | No | **YES** |
| `src/` (root) | Old source | No | **YES** |

---

## 4. GENERATED FILE LIST (Never Commit)

### Session Files
- `backend/entity_search_session.session`
- `backend/session.session`
- `backend/subscriber_session.session`
- `backend/test_session.session`
- `backend/test_session2.session`
- `backend/video_ingestion_session.session`
- `video_ingestion_session.session` (root)

### Log Files
- `backend/ffmpeg.log`
- `backend/pipeline.log`
- `backend/logs/pipeline.log`

### Database Files
- `backend/reels.db`
- `backend/test.db`
- `backend/test.png`
- `reels.db` (root)
- `test.db` (root)

### Media Files (All)
- `backend/media/downloads/*` (30+ files)
- `backend/media/reels/*` (30+ files)
- `backend/backend/media/downloads/*` (15+ files)
- `backend/backend/media/reels/` (empty)
- Root `*.mp4` files (6 files)
- Root `*.jpg` files (1 file)

### Cache Directories
- `backend/__pycache__/` (if exists)
- `backend/.pytest_cache/` (if exists)
- `backend/.mypy_cache/` (if exists)
- `backend/.ruff_cache/` (if exists)
- `backend/.coverage/` (if exists)
- `backend/.venv/` (virtual environment)
- `backend/node_modules/` (if exists)
- `backend/dist/` (if exists)
- `backend/build/` (if exists)

### IDE/Editor Files
- `.cline_state.md`
- `.openclaw_context`
- `*.session` files (root)

---

## 5. CIRCULAR IMPORT REPORT

### 5.1 Model Namespace Conflict (CRITICAL)

```
backend/app/models.py          → imports from .db (Base)
backend/app/models/__init__.py → imports from .investigation AND .models
backend/app/models/investigation.py → imports from .db (Base)
```

**Problem:** `from backend.app.models import X` resolves ambiguously to either the file or package.

### 5.2 Investigation Model References

```
backend/app/models/investigation.py references:
  - Reel (defined in models.py, NOT in models/ package)
  - Statement (defined in models.py, NOT in models/ package)
  - Contradiction (defined in models.py, NOT in models/ package)
```

**Problem:** Investigation model has FK relationships to models that don't exist in the canonical package.

### 5.3 Claim Extraction Import

```
backend/app/models.py:
  try:
      from .claim_extraction.models import Position
  except ImportError:
      Position = None
```

**Problem:** Fragile try/except import pattern.

### 5.4 Relative Import Depth Variations

Found across codebase:
- `from .db import Base` (depth 1)
- `from ..models import ...` (depth 2)
- `from ...models import ...` (depth 3)
- `from ....models import ...` (depth 4)
- `from backend.app.models import ...` (absolute)
- `from app.models import ...` (absolute, different root)

### 5.5 Potential Circular Chains

```
main.py → investigation_router.py → investigation_orchestrator.py → services/investigation.py → models/investigation.py → (references Reel/Statement from models.py)
```

---

## 6. IMPORT GRAPH

### 6.1 Core Application Dependencies

```
run.py / main.py
├── app/__init__.py
├── app/config.py
├── app/db.py
├── app/models.py (LEGACY)
├── app/pipeline.py
├── app/api/investigation_router.py
│   └── app/orchestration/investigation_orchestrator.py
│       ├── app/orchestration/context_manager.py
│       ├── app/orchestration/stage_transition.py
│       ├── app/services/investigation.py
│       │   └── app/models/investigation.py
│       │       └── (references Reel, Statement, Contradiction from models.py)
│       ├── app/acquisition/api.py
│       ├── app/claim_extraction/api.py
│       │   └── app/claim_extraction/processor.py
│       │       └── app/claim_extraction/models.py (Position)
│       ├── app/detection/rule_based.py
│       ├── app/detection/llm_reasoner.py
│       ├── app/transcription/api.py
│       │   └── app/transcription/processor.py
│       └── app/publishing/telegram.py
│           └── app/publishing/base.py
```

### 6.2 Model Dependency Map

```
Investigation (models/investigation.py)
├── InvestigationTopic
├── InvestigationKeyword
├── RelatedEntity
├── InvestigationPlatform
├── InvestigationSource
├── InvestigationFinding
├── TimelineEvent
├── EvidencePackage
├── Statement (via investigation_id FK) ← DEFINED IN models.py
├── Reel (via reels relationship) ← DEFINED IN models.py
└── Contradiction (via findings) ← DEFINED IN models.py

Statement (models.py)
├── Contradiction (contradictions, contradicted_by)
├── Reel (reels_as_original, reels_as_contradiction)
├── Position (claim_extraction)
└── Investigation (investigation_id FK)

Contradiction (models.py)
├── Statement (original, contradict)
└── Investigation (via findings)

Reel (models.py)
├── Statement (original_id, contradiction_id)
├── PublishJob (publish_jobs)
└── Investigation (via reels relationship)

PublishJob (models.py)
└── Reel (reel_id FK)
```

### 6.3 Verified Dependency Chain (Phase 15 Pipeline)

```
Investigation
    ↓
Acquisition (api.py, models.py) ✓ EXISTS
    ↓
Research (video_ingestion.py, video_search.py) ✓ EXISTS but in wrong place
    ↓
Transcription (api.py, processor.py) ✓ EXISTS
    ↓
Claim Extraction (api.py, processor.py, models.py) ✓ EXISTS
    ↓
Reasoning/Detection (rule_based.py, llm_reasoner.py) ✓ EXISTS
    ↓
Evidence (InvestigationFinding, EvidencePackage) ✓ EXISTS in investigation.py
    ↓
Editorial (InvestigationFinding.editorial_*) ✓ EXISTS in investigation.py
    ↓
Reel Builder (clip_cutter.py, four_part_builder.py, generic_reel_builder.py) ✓ EXISTS
    ↓
Publishing (telegram.py, base.py, facebook.py, instagram.py, tiktok.py) ✓ EXISTS
```

**All dependencies verified as existing.**

---

## 7. PHASE 15 TOUCH LIST

### Files Phase 15 SHOULD Touch

| File | Reason |
|------|--------|
| `backend/app/models/investigation.py` | Core Investigation aggregate |
| `backend/app/orchestration/investigation_orchestrator.py` | Main orchestrator |
| `backend/app/orchestration/context_manager.py` | Context management |
| `backend/app/orchestration/stage_transition.py` | Stage transitions |
| `backend/app/services/investigation.py` | Investigation service |
| `backend/app/api/investigation_router.py` | API endpoints |
| `backend/app/main.py` | Application entry |
| `backend/migrate_db_phase15.py` | Database migration |

### Files Phase 15 Should NOT Touch

| Category | Files |
|----------|-------|
| Publishing | All publishing/*.py |
| Reel Builders | All reel/*.py |
| Research | All research/*.py (will be moved) |
| Transcription | All transcription/*.py |
| Detection | All detection/*.py |
| Claim Extraction | All claim_extraction/*.py (except models if needed) |
| Acquisition | acquisition/api.py, acquisition/models.py |
| Tests | All test files |
| Config/DB | config.py, db.py, logging.py |
| Generated | All session, log, db, media files |

---

## 8. RECOMMENDED CLEANUP ORDER

### Phase 1: Model Architecture Fix (CRITICAL - Blocks Everything)
1. Create `backend/app/models/statement.py` with Statement class
2. Create `backend/app/models/contradiction.py` with Contradiction class
3. Create `backend/app/models/reel.py` with Reel class
4. Create `backend/app/models/publish_job.py` with PublishJob class
5. Update `backend/app/models/__init__.py` to export ALL models:
   ```python
   from .statement import Statement
   from .contradiction import Contradiction
   from .reel import Reel
   from .publish_job import PublishJob
   from .investigation import (
       Investigation, InvestigationTopic, InvestigationKeyword,
       RelatedEntity, InvestigationPlatform, InvestigationSource,
       InvestigationFinding, TimelineEvent, EvidencePackage
   )
   ```
6. Update ALL imports across codebase to use `from backend.app.models import ...`
7. Remove `backend/app/models.py`

### Phase 2: Remove Dead Code
1. Remove `backend/backend/` directory entirely
2. Remove 10 empty `__init__.py` files
3. Remove `test_circular_mapping.py`
4. Remove `test_phase15_migration.py`
5. Remove `backend/app/db_init.py`
6. Remove `frontend/index.html.old`
7. Remove `frontend/index.html.v2backup`
8. Remove root `app/`, `tests/`, `src/` directories
9. Remove root media files (*.mp4, *.jpg, *.db, *.session)

### Phase 3: Consolidate Research into Acquisition
1. Move `backend/app/research/video_ingestion.py` → `backend/app/acquisition/video_ingestion.py`
2. Move `backend/app/research/video_search.py` → `backend/app/acquisition/video_search.py`
3. Move `backend/app/research/speaker_diarizer.py` → `backend/app/acquisition/speaker_diarizer.py`
4. Update imports in moved files
5. Remove `backend/app/research/` directory

### Phase 4: Fix Import Consistency
1. Standardize all imports to use `from backend.app.models import ...`
2. Remove relative import depth variations
3. Fix try/except import for Position

### Phase 5: Verification
1. Run `python -c "from backend.app.models import *"` - verify all imports work
2. Run `python -m pytest backend/tests/test_models.py` - verify model tests pass
3. Run `python -m pytest backend/tests/test_orchestration.py` - verify orchestration tests
4. Start FastAPI app - verify no circular imports
5. Run migration scripts - verify database works

---

## SUMMARY

| Metric | Count |
|--------|-------|
| Active Application Directories | 1 (backend/app/) |
| Legacy Code Directories | 4 (backend/backend/, app/, tests/, src/) |
| Generated Files | 100+ (sessions, logs, dbs, media) |
| Cache Directories | 5+ types |
| Virtual Environments | 1 (.venv/) |
| Build Artifacts | 0 (no dist/build) |
| Documentation Directories | 3 (docs/, frontend/ docs/, root *.md) |
| Test Directories | 1 (backend/tests/) |
| Script Files | 8 (root *.py, *.sh) |
| **Duplicate Implementations** | **8 categories** |
| **Dead Code Files** | **23 files** |
| **Generated Files (never commit)** | **100+ files** |
| **Circular Import Issues** | **5 patterns** |
| **Phase 15 Touch Files** | **8 files** |

**Status:** Audit complete. Ready for approval to begin cleanup.