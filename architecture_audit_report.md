# REPOSITORY ARCHITECTURAL AUDIT REPORT
## Phase 15.2 Preparation - Complete Repository Analysis

---

## 1. CANONICAL DIRECTORY TREE CLASSIFICATION

### Active Application
```
backend/app/
├── __init__.py
├── config.py
├── db.py
├── logging.py
├── main.py
├── pipeline.py
├── acquisition/
│   ├── api.py
│   └── models.py
├── admin/
│   └── approval.py
├── api/
│   └── investigation_router.py
├── claim_extraction/
│   ├── __init__.py
│   ├── api.py
│   ├── models.py
│   ├── processor.py
│   └── README.md
├── detection/
│   ├── __init__.py
│   ├── llm_reasoner.py
│   └── rule_based.py
├── models/
│   ├── __init__.py
│   └── investigation.py
├── orchestration/
│   ├── context_manager.py
│   ├── investigation_orchestrator.py
│   └── stage_transition.py
├── publishing/
│   ├── __init__.py
│   ├── base.py
│   ├── facebook.py
│   ├── instagram.py
│   ├── telegram.py
│   └── tiktok.py
├── reel/
│   ├── __init__.py
│   ├── clip_cutter.py
│   ├── four_part_builder.py
│   └── generic_reel_builder.py
├── research/
│   ├── __init__.py
│   ├── speaker_diarizer.py
│   ├── video_ingestion.py
│   └── video_search.py
├── retention/
│   └── cleanup.py
├── services/
│   └── investigation.py
└── transcription/
    ├── __init__.py
    ├── api.py
    ├── processor.py
    └── README.md
```

### Legacy Code
```
backend/backend/
├── media/
│   ├── downloads/
│   └── reels/
```

### Generated Files
```
backend/
├── entity_search_session.session
├── ffmpeg.log
├── pipeline.log
├── session.session
├── subscriber_session.session
├── test_session.session
├── test_session2.session
├── video_ingestion_session.session
├── reels.db
├── test.db
└── test.png
```

### Cache
```
backend/
├── .env
├── .pytest_cache/ (if exists)
├── __pycache__/ (if exists)
└── .mypy_cache/ (if exists)
```

### Tests
```
backend/tests/
├── __init__.py
├── benchmark_data.py
├── conftest.py
├── test_batch.py.skip
├── test_claim_extraction.py
├── test_hybrid.py.skip
├── test_models.py
├── test_orchestration.py
├── test_rule_based.py
└── test_scraper.py.skip
```

### Documentation
```
docs/
frontend/
├── index.html
├── index.html.old
├── index.html.v2backup
├── assets/
├── css/
├── docs/
└── js/
```

### Scripts
```
root/
├── investigate.py
├── make_reel.py
├── publish_now.py
├── run.py
├── start_server.sh
├── migrate_db.py
└── migrate_db_phase15.py
```

---

## 2. DUPLICATE IMPLEMENTATIONS

### Model Architecture Conflict (CRITICAL)
| File | Status | Notes |
|------|--------|-------|
| `backend/app/models.py` | **Legacy** | Contains Statement, Contradiction, Reel, PublishJob - should be removed |
| `backend/app/models/` | **Canonical** | Package directory for models |
| `backend/app/models/__init__.py` | **Broken** | References non-existent `.models` module |
| `backend/app/models/investigation.py` | **Active** | Contains Investigation and related classes |

**Resolution:**
- Keep: `backend/app/models/` as the canonical package
- Remove: `backend/app/models.py` after migration
- Fix: `backend/app/models/__init__.py` to properly export all models

### Duplicate Backend Folders
| Path | Status | Notes |
|------|--------|-------|
| `backend/backend/` | **Dead** | Empty duplicate directory structure |
| `backend/media/` | **Active** | Primary media storage |
| `backend/backend/media/` | **Dead** | Duplicate of media/ |

### Acquisition Modules
| File | Status | Notes |
|------|--------|-------|
| `backend/app/acquisition/api.py` | **Active** | Acquisition API endpoints |
| `backend/app/acquisition/models.py` | **Active** | Source/Video models |
| `backend/app/research/video_ingestion.py` | **Duplicate** | Should be in acquisition/ |
| `backend/app/research/video_search.py` | **Duplicate** | Should be in acquisition/ |

### Reel Builders
| File | Status | Notes |
|------|--------|-------|
| `backend/app/reel/clip_cutter.py` | **Active** | Low-level clip operations |
| `backend/app/reel/four_part_builder.py` | **Active** | 4-part reel builder |
| `backend/app/reel/generic_reel_builder.py` | **Active** | Generic reel builder |

### Publishing Implementations
| File | Status | Notes |
|------|--------|-------|
| `backend/app/publishing/base.py` | **Active** | Abstract base class |
| `backend/app/publishing/telegram.py` | **Active** | Real implementation |
| `backend/app/publishing/facebook.py` | **Active** | Placeholder |
| `backend/app/publishing/instagram.py` | **Active** | Placeholder |
| `backend/app/publishing/tiktok.py` | **Active** | Placeholder |

### Migration Files
| File | Status | Notes |
|------|--------|-------|
| `backend/migrate_db.py` | **Active** | Original migration |
| `backend/migrate_db_phase15.py` | **Active** | Phase 15 migration |

### API Routers
| File | Status | Notes |
|------|--------|-------|
| `backend/app/api/investigation_router.py` | **Active** | Investigation API |
| `backend/app/acquisition/api.py` | **Active** | Acquisition API |
| `backend/app/claim_extraction/api.py` | **Active** | Claim extraction API |
| `backend/app/transcription/api.py` | **Active** | Transcription API |

---

## 3. GENERATED FILES (Should Never Be Committed)

### Session Files
- `backend/entity_search_session.session`
- `backend/session.session`
- `backend/subscriber_session.session`
- `backend/test_session.session`
- `backend/test_session2.session`
- `backend/video_ingestion_session.session`

### Log Files
- `backend/ffmpeg.log`
- `backend/pipeline.log`
- `backend/logs/pipeline.log`

### Database Files
- `backend/reels.db`
- `backend/test.db`
- `backend/test.png`

### Media Files
- All files in `backend/media/downloads/`
- All files in `backend/media/reels/`
- All files in `backend/backend/media/`

### Cache Directories
- `__pycache__/` (anywhere)
- `.pytest_cache/` (anywhere)
- `.mypy_cache/` (anywhere)

### Frontend Backups
- `frontend/index.html.old`
- `frontend/index.html.v2backup`

---

## 4. UNUSED PYTHON FILES

| File | Purpose | Imported Anywhere? | Safe to Delete? |
|------|---------|-------------------|-----------------|
| `backend/app/admin/__init__.py` | Empty package file | No | Yes |
| `backend/app/reel/__init__.py` | Empty package file | No | Yes |
| `backend/app/research/__init__.py` | Empty package file | No | Yes |
| `backend/app/retention/__init__.py` | Empty package file | No | Yes |
| `backend/app/services/__init__.py` | Empty package file | No | Yes |
| `backend/app/acquisition/__init__.py` | Empty package file | No | Yes |
| `backend/app/detection/__init__.py` | Empty package file | No | Yes |
| `backend/app/claim_extraction/__init__.py` | Empty package file | No | Yes |
| `backend/app/transcription/__init__.py` | Empty package file | No | Yes |
| `backend/app/publishing/__init__.py` | Empty package file | No | Yes |
| `backend/app/models/__init__.py` | Broken imports | No (broken) | No (needs fix) |
| `test_circular_mapping.py` | Test artifact | No | Yes |
| `test_phase15_migration.py` | Development test | No | Yes |
| `backend/app/db_init.py` | Redundant | No | Yes |

---

## 5. CIRCULAR IMPORT REPORT

### Current Import Issues

**Problem 1: models.py vs models/ conflict**
```
backend/app/models.py imports from .db (Base)
backend/app/models/__init__.py imports from .investigation and .models
backend/app/models/investigation.py imports from .db (Base)
```
This creates a namespace conflict where `from backend.app.models import ...` could resolve to either the file or the package.

**Problem 2: Investigation model relationships**
```
backend/app/models/investigation.py references Reel, Statement, Contradiction
but these are defined in backend/app/models.py, not in the models/ package
```

**Problem 3: Claim extraction models**
```
backend/app/claim_extraction/models.py defines Position
backend/app/models.py tries to import Position with try/except
```

**Problem 4: Relative import depth variations**
- `from .db import Base` (depth 1)
- `from ..models import ...` (depth 2)
- `from ...models import ...` (depth 3)

---

## 6. IMPORT GRAPH

### Core Dependencies
```
main.py
├── app/__init__.py
├── app/config.py
├── app/db.py
├── app/models.py (LEGACY - should be models/)
├── app/pipeline.py
├── app/api/investigation_router.py
├── app/acquisition/api.py
├── app/claim_extraction/api.py
├── app/claim_extraction/processor.py
├── app/detection/rule_based.py
├── app/detection/llm_reasoner.py
├── app/orchestration/investigation_orchestrator.py
├── app/orchestration/context_manager.py
├── app/orchestration/stage_transition.py
├── app/services/investigation.py
├── app/publishing/telegram.py
├── app/publishing/base.py
├── app/transcription/api.py
└── app/transcription/processor.py
```

### Model Dependencies
```
Investigation
├── Statement (via investigation_id FK)
├── Reel (via reels relationship)
├── InvestigationTopic
├── InvestigationKeyword
├── RelatedEntity
├── InvestigationPlatform
├── InvestigationSource
├── InvestigationFinding
└── TimelineEvent

Statement
├── Contradiction (via contradictions relationship)
├── Reel (via reels_as_original, reels_as_contradiction)
└── Position (via claim_extraction)

Contradiction
└── Statement (via original, contradict relationships)

Reel
├── Statement (via original_id, contradiction_id)
└── PublishJob (via publish_jobs relationship)

PublishJob
└── Reel (via reel relationship)
```

---

## 7. PHASE 15 TOUCH LIST

### Files That Phase 15 Should Touch
1. `backend/app/models/investigation.py` - Add/update Investigation models
2. `backend/app/orchestration/investigation_orchestrator.py` - Main orchestrator
3. `backend/app/orchestration/context_manager.py` - Context management
4. `backend/app/orchestration/stage_transition.py` - Stage transitions
5. `backend/app/services/investigation.py` - Investigation service
6. `backend/app/api/investigation_router.py` - Investigation API endpoints
7. `backend/app/main.py` - Application entry point
8. `backend/migrate_db_phase15.py` - Phase 15 database migration

### Files That Should Remain Untouched
- All publishing files (telegram, facebook, instagram, tiktok)
- All reel builder files (clip_cutter, four_part_builder, generic_reel_builder)
- All research files (speaker_diarizer, video_ingestion, video_search)
- All transcription files
- All detection files
- All claim_extraction files (except models if needed)
- All test files
- All session and log files

---

## 8. RECOMMENDED CLEANUP ORDER

### Phase 1: Model Architecture Fix (CRITICAL)
1. Create `backend/app/models/statement.py` with Statement class
2. Create `backend/app/models/contradiction.py` with Contradiction class
3. Create `backend/app/models/reel.py` with Reel class
4. Create `backend/app/models/publish_job.py` with PublishJob class
5. Update `backend/app/models/__init__.py` to export all models
6. Update all imports across codebase to use `from backend.app.models import ...`
7. Remove `backend/app/models.py`

### Phase 2: Remove Dead Code
1. Remove `backend/backend/` directory
2. Remove all empty `__init__.py` files
3. Remove `test_circular_mapping.py`
4. Remove `test_phase15_migration.py`
5. Remove `backend/app/db_init.py`
6. Remove frontend backup files

### Phase 3: Consolidate Research into Acquisition
1. Move `backend/app/research/video_ingestion.py` to `backend/app/acquisition/`
2. Move `backend/app/research/video_search.py` to `backend/app/acquisition/`
3. Move `backend/app/research/speaker_diarizer.py` to `backend/app/acquisition/`
4. Remove `backend/app/research/` directory

### Phase 4: Verify
1. Run import tests
2. Run model tests
3. Verify no circular imports
4. Verify all models are importable

---

## 9. VERIFICATION CHECKLIST

- [ ] All models can be imported from `backend.app.models`
- [ ] No circular import errors
- [ ] All tests pass
- [ ] FastAPI application starts successfully
- [ ] Database migrations work
- [ ] No broken imports in codebase

---

## 10. RISK ASSESSMENT

**High Risk:**
- Model architecture changes could break existing functionality
- Import changes across codebase require careful testing

**Medium Risk:**
- Moving research modules to acquisition may require import updates
- Removing legacy files could affect undocumented dependencies

**Low Risk:**
- Removing empty __init__.py files
- Removing backup files
- Removing duplicate backend/ directory

**Mitigation Strategy:**
- Perform changes in phases
- Test after each phase
- Keep backup of current state
- Verify imports work before removing legacy files