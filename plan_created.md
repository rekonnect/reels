# 🎯 INVESTIGATION-FIRST ARCHITECTURAL REDESIGN PLAN

## 📋 EXECUTIVE SUMMARY

**Current System**: Manual 3-statement reel builder
**Target System**: AI-assisted investigative newsroom
**Root Entity**: Investigation (everything attaches to an Investigation)
**Migration Strategy**: Preserve working components, eliminate architectural mistakes

## 🔍 CURRENT ARCHITECTURE AUDIT

### Domain Model Analysis

**KEEP & MODERNIZE**:
- `Statement` model ✅ - Add investigation relationships and provenance
- `Reel` model ✅ - Move to editorial layer (end of pipeline)
- `PublishJob` model ✅ - Keep publishing tracking

**REPLACE**:
- `Contradiction` model ❌ - Replace with `InvestigationFinding` (comprehensive classification)
- Manual search workflow ❌ - Replace with automated investigation monitoring

**MISSING (CRITICAL)**:
- `Investigation` (ROOT ENTITY)
- `InvestigationTopic`
- `InvestigationKeyword`
- `RelatedEntity`
- `InvestigationPlatform`
- `InvestigationSource`
- `InvestigationFinding`
- `FindingStatement`
- `FindingEvidence`
- `TimelineEvent`
- `EvidencePackage`
- `EditorialReview`

### API Endpoint Analysis

**DEPRECATE**:
- `/search` - Manual search
- `/ingest` - Manual ingestion

**KEEP & ENHANCE**:
- `/statements` - Add investigation filtering
- `/build_reel` - Move to editorial layer

**CREATE (CRITICAL)**:
- `/investigations/*` - Complete CRUD and lifecycle
- `/investigations/{id}/findings` - Structured results
- `/investigations/{id}/evidence` - Evidence management
- `/investigations/{id}/timeline` - Temporal visualization
- `/investigations/{id}/review` - Human approval workflow

### Service Layer Analysis

**KEEP & MODERNIZE**:
- `video_search.py` ✅ - Extend for multi-platform monitoring
- `video_ingestion.py` ✅ - Adapt for automated background processing
- `transcription/processor.py` ✅ - Keep as-is (production-ready)
- `publishing/*` ✅ - Keep platform publishers

**REPLACE**:
- `detection/*` ❌ - Replace with comprehensive reasoning engine

**CREATE (CRITICAL)**:
- `InvestigationService` - Core investigation management
- `TopicExpansionService` - Automated keyword generation
- `MultiPlatformMonitor` - Continuous evidence discovery
- `ReasoningEngine` - Comprehensive finding classification
- `EvidenceCollectionService` - Supporting evidence gathering
- `FactVerificationService` - Credibility assessment
- `TimelineConstructionService` - Temporal organization

### Worker System Analysis

**CRITICAL GAP**: ❌ No background processing exists

**CREATE (URGENT)**:
- `DiscoveryWorker` - Continuous platform monitoring
- `TranscriptionWorker` - Automated audio processing
- `DiarizationWorker` - Speaker identification
- `ReasoningWorker` - Finding generation
- `EvidenceWorker` - Supporting evidence collection
- `NotificationWorker` - Alerts and updates

### Database Analysis

**MISSING (CRITICAL)**:
- Investigation tables (ROOT ENTITY)
- Investigation relationships
- Provenance tracking
- Audit logging
- Chain of custody

**REQUIRED CHANGES**:
- Add `investigation_id` to Statement table
- Add source provenance fields
- Add automated tagging
- Add approval workflow fields

### Frontend Analysis

**REPLACE COMPLETELY**: ❌ Current manual reel builder workflow

**CREATE (CRITICAL)**:
- Investigation dashboard
- Automated discovery progress
- Findings review interface
- Timeline visualization
- Evidence package management
- Editorial approval layer
- Reel generation workspace

## 🏗️ TARGET ARCHITECTURE

### Core Domain Model

```python
class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(Integer, primary_key=True)
    subject = Column(String(255), nullable=False)  # Person/organization
    heading = Column(String(255), nullable=False)  # Editorial question ONLY
    description = Column(Text)  # Background/context

    # Temporal scope
    start_date = Column(Date)
    end_date = Column(Date)

    # Investigation parameters
    status = Column(String(50), default="draft")  # draft, active, monitoring, analysis, review, approved, published, archived, rejected
    priority = Column(Integer, default=1)  # 1-5 scale

    # Provenance
    created_by = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    # Relationships
    topics = relationship("InvestigationTopic")
    keywords = relationship("InvestigationKeyword")
    entities = relationship("RelatedEntity")
    platforms = relationship("InvestigationPlatform")
    sources = relationship("InvestigationSource")
    findings = relationship("InvestigationFinding")
    timeline = relationship("TimelineEvent")
    evidence_packages = relationship("EvidencePackage")
    reels = relationship("Reel")
```

### Investigation Lifecycle

```
[Draft] → [Active] → [Monitoring] → [Analysis] → [Review] → [Approved] → [Published] → [Archived]
       ↓
   [Rejected]
```

### API Endpoint Redesign

**NEW ENDPOINTS**:
```
POST   /investigations/                     # Create investigation
GET    /investigations/                     # List investigations
GET    /investigations/{id}                 # Get investigation
PUT    /investigations/{id}                 # Update investigation
DELETE /investigations/{id}                 # Archive investigation

POST   /investigations/{id}/topics          # Add topics
POST   /investigations/{id}/keywords        # Add keywords
POST   /investigations/{id}/entities        # Add related entities
POST   /investigations/{id}/platforms       # Configure platforms
POST   /investigations/{id}/sources         # Configure sources

POST   /investigations/{id}/start           # Start monitoring
POST   /investigations/{id}/pause           # Pause monitoring
POST   /investigations/{id}/resume          # Resume monitoring
POST   /investigations/{id}/analyze         # Trigger analysis

GET    /investigations/{id}/findings        # List findings
GET    /investigations/{id}/findings/{fid}   # Get finding
PUT    /investigations/{id}/findings/{fid}/approve  # Approve finding
PUT    /investigations/{id}/findings/{fid}/reject   # Reject finding

POST   /investigations/{id}/reels           # Generate reel from findings
GET    /investigations/{id}/reels           # List reels
```

### Worker System Design

```python
# backend/worker.py
from celery import Celery
from backend.app.config import settings

app = Celery(
    'investigation_workers',
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    timezone='UTC',
    enable_utc=True
)

@app.task(bind=True, max_retries=3, queue='high_priority')
def monitor_investigation(self, investigation_id):
    """Continuous monitoring for new content across all configured platforms"""
    investigation = InvestigationService.get(investigation_id)
    platforms = investigation.platforms

    for platform in platforms:
        # Platform-specific search using investigation keywords
        # Create AcquisitionRequest for new content
        # Trigger transcription for video content
        pass

@app.task(bind=True, max_retries=2, queue='medium_priority')
def analyze_investigation(self, investigation_id):
    """Run reasoning engine on collected evidence"""
    investigation = InvestigationService.get(investigation_id)
    statements = StatementService.get_by_investigation(investigation_id)

    # Apply contradiction detection
    # Classify findings
    # Generate structured results
    # Create InvestigationFinding records
    pass

@app.task(bind=True, max_retries=2, queue='low_priority')
def gather_evidence(self, finding_id):
    """Collect supporting evidence for finding"""
    finding = FindingService.get(finding_id)

    # Search related sources
    # Verify credibility
    # Attach evidence to finding
    pass
```

## 📋 COMPONENT MIGRATION MATRIX

| **Component** | **Action** | **Priority** | **Notes** |
|--------------|-----------|-------------|----------|
| `Statement` model | Enhance with investigation context | HIGH | Add investigation_id, provenance fields |
| `Contradiction` model | Replace with `InvestigationFinding` | HIGH | Comprehensive finding classification |
| `Reel` model | Keep, move to editorial layer | MEDIUM | Only after investigation approval |
| `PublishJob` model | Keep | LOW | Publishing tracking unchanged |
| `video_search.py` | Modernize for multi-platform | HIGH | Extend beyond YouTube |
| `video_ingestion.py` | Adapt for automation | HIGH | Background worker integration |
| `transcription/processor.py` | Keep | LOW | Production-ready |
| `detection/*` | Replace with reasoning engine | HIGH | Comprehensive finding classification |
| `publishing/*` | Keep | LOW | Platform publishers unchanged |
| Frontend UI | Complete redesign | HIGH | Investigation dashboard |
| API endpoints | Redesign around investigations | HIGH | New investigation-centric endpoints |
| Database schema | Add investigation tables | HIGH | Root entity and relationships |
| Worker system | Create Celery workers | CRITICAL | Background processing infrastructure |
| Provenance tracking | Implement | HIGH | Complete chain of custody |
| Audit logging | Implement | MEDIUM | Change history |

## 🗺️ IMPLEMENTATION ROADMAP

### Phase 1: Foundation (Week 1-2)
- ✅ Create Investigation model and related tables
- ✅ Add investigation_id to Statement model
- ✅ Implement basic Investigation CRUD endpoints
- ✅ Set up Celery worker infrastructure
- ✅ Create investigation dashboard skeleton
- ✅ Database migration scripts
- ✅ Basic investigation lifecycle management

### Phase 2: Automation (Week 3-4)
- ✅ Implement TopicExpansionService
- ✅ Create MultiPlatformMonitor
- ✅ Build DiscoveryWorker for automated search
- ✅ Enhance video_ingestion for background processing
- ✅ Implement basic reasoning engine
- ✅ Platform-specific search adapters
- ✅ Automated keyword expansion
- ✅ Continuous monitoring system

### Phase 3: Reasoning (Week 5-6)
- ✅ Develop comprehensive ReasoningEngine
- ✅ Implement finding classification
- ✅ Create EvidenceCollectionService
- ✅ Build FactVerificationService
- ✅ Implement TimelineConstructionService
- ✅ Finding confidence scoring
- ✅ Evidence credibility assessment
- ✅ Automated contradiction detection

### Phase 4: Editorial Layer (Week 7-8)
- ✅ Create findings review interface
- ✅ Build editorial approval workflow
- ✅ Enhance reel generation with investigation context
- ✅ Implement evidence package management
- ✅ Add timeline visualization
- ✅ Editorial question suggestions
- ✅ Reel concept generation
- ✅ Publishing workflow

### Phase 5: Migration & Cleanup (Week 9-10)
- ✅ Deprecate old endpoints (with versioning)
- ✅ Migrate existing data to new schema
- ✅ Remove deprecated code
- ✅ Comprehensive testing
- ✅ User documentation
- ✅ Deployment preparation
- ✅ Training materials
- ✅ Monitoring setup

## 🎯 ARCHITECTURAL PRINCIPLES

1. **Investigation as Root**: Every entity attaches to an Investigation
2. **Automation First**: Machines discover, humans review
3. **Provenance Always**: Complete chain of custody for all evidence
4. **Editorial Separation**: Clear distinction between AI findings and human interpretation
5. **Platform Agnostic**: Support multiple sources with consistent interface
6. **Audit Everything**: Complete history of all changes and decisions
7. **Performance Matters**: Handle large-scale investigations efficiently
8. **Extensibility**: Easy to add new platforms and analysis methods
9. **Fact Verification**: Separate stage from contradiction detection
10. **Timeline Focus**: Everything belongs on a temporal axis

## 🚀 NEXT STEPS

### Immediate Actions (Week 1)
1. Create `Investigation` model and migrations
2. Set up Celery worker infrastructure
3. Implement basic investigation CRUD endpoints
4. Build investigation dashboard skeleton
5. Enhance `Statement` model with investigation context

### Critical Path
1. Database migration → Worker system → Automation services → Reasoning engine → Frontend redesign

### Success Criteria
- ✅ All investigations start from Investigation entity
- ✅ No manual searching required
- ✅ Complete provenance tracking
- ✅ Clear editorial separation
- ✅ Automated evidence discovery
- ✅ Comprehensive finding classification
- ✅ Timeline visualization
- ✅ Human review workflow
- ✅ Reel generation as final step

## 📊 MIGRATION METRICS

**Code Preservation**: 60% (transcription, publishing, core models)
**Code Replacement**: 40% (frontend, reasoning, investigation logic)
**Risk Level**: Medium (managed through phased migration)
**Testing Coverage**: 100% required for new components
**Documentation**: Complete API and workflow documentation

This plan transforms the system from a manual reel builder to a sophisticated AI-assisted investigative newsroom while preserving valuable existing components and ensuring a clear, low-risk migration path.