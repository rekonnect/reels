"""
investigation.py — Investigation-first domain models.

Root entity: Investigation
Everything attaches to an Investigation.

ALIGNED WITH plan_created.md:
  - Investigation lifecycle: draft → active → monitoring → analysis → review → approved → published → archived
  - InvestigationFinding with full classification types from the roadmap
  - FindingStatement (links findings to source statements)
  - FindingEvidence (links findings to evidence items)
  - EditorialReview (human review decisions)
  - TimelineEvent (any media type, not just video)
  - EvidencePackage with trust score + chain of custody
  - All models back-populate to Investigation

IMPORT FIX vs Cline's version:
  from .db import Base   ← relative import, works from any path
  NOT: from backend.app.db import Base  (breaks when run as module)

LOCATION FIX vs Cline's version:
  This file lives at backend/app/models/investigation.py
  backend/app/models/__init__.py re-exports everything so existing
  code that does `from app.models import Statement` still works.
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Date, DateTime,
    Float, Boolean, ForeignKey, JSON, func
)
from sqlalchemy.orm import relationship

# ── Correct relative import — works whether run as module or package ──────────
try:
    from ..db import Base          # when imported as app.models.investigation
except ImportError:
    from backend.app.db import Base  # fallback for direct script execution


# ─────────────────────────────────────────────────────────────────────────────
# ROOT ENTITY
# ─────────────────────────────────────────────────────────────────────────────

class Investigation(Base):
    """
    Root entity. Everything attaches here.

    Lifecycle:
        draft → active → monitoring → analysis → review
              → approved → published → archived
              → rejected  (at any stage)
    """
    __tablename__ = "investigations"

    id          = Column(Integer, primary_key=True, index=True)

    # ── Editorial identity ────────────────────────────────────────────────────
    subject     = Column(String(255), nullable=False)   # "Pastor Adeboye"
    heading     = Column(String(512), nullable=False)   # "Has his position changed?" — editorial ONLY
    description = Column(Text,        nullable=True)    # background / brief

    # ── Temporal scope ────────────────────────────────────────────────────────
    start_date  = Column(Date, nullable=True)           # how far back to search
    end_date    = Column(Date, nullable=True)           # usually today

    # ── Lifecycle status ──────────────────────────────────────────────────────
    # Values: draft | active | monitoring | analysis | review |
    #         approved | published | archived | rejected
    status      = Column(String(50), default="draft",   nullable=False)
    priority    = Column(Integer,    default=1,         nullable=False)  # 1–5

    # ── Provenance ────────────────────────────────────────────────────────────
    created_by  = Column(String(255), nullable=True)
    created_at  = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at  = Column(DateTime, onupdate=func.now(), nullable=True)

    # ── Progress counters (updated by workers) ────────────────────────────────
    videos_found        = Column(Integer, default=0)
    statements_extracted = Column(Integer, default=0)
    findings_count      = Column(Integer, default=0)
    reels_generated     = Column(Integer, default=0)

    # ── Relationships ─────────────────────────────────────────────────────────
    topics            = relationship("InvestigationTopic",    back_populates="investigation", cascade="all, delete-orphan")
    keywords          = relationship("InvestigationKeyword",  back_populates="investigation", cascade="all, delete-orphan")
    entities          = relationship("RelatedEntity",         back_populates="investigation", cascade="all, delete-orphan")
    platforms         = relationship("InvestigationPlatform", back_populates="investigation", cascade="all, delete-orphan")
    sources           = relationship("InvestigationSource",   back_populates="investigation", cascade="all, delete-orphan")
    findings          = relationship("InvestigationFinding",  back_populates="investigation", cascade="all, delete-orphan")
    timeline          = relationship("TimelineEvent",         back_populates="investigation", cascade="all, delete-orphan")
    evidence_packages = relationship("EvidencePackage",       back_populates="investigation", cascade="all, delete-orphan")
    editorial_reviews = relationship("EditorialReview",       back_populates="investigation", cascade="all, delete-orphan")
    statements        = relationship("Statement",             back_populates="investigation", foreign_keys="Statement.investigation_id")

    def __repr__(self):
        return f"<Investigation id={self.id} subject={self.subject!r} status={self.status!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# TOPIC / KEYWORD / SEARCH EXPANSION
# ─────────────────────────────────────────────────────────────────────────────

class InvestigationTopic(Base):
    """
    Auto-generated or manually added topic for an investigation.
    Example: "Security", "Fuel Subsidy", "Election", "Governance"
    Each topic expands into multiple keywords.
    """
    __tablename__ = "investigation_topics"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    name             = Column(String(255), nullable=False)   # "Security"
    auto_generated   = Column(Boolean, default=True)        # True = LLM generated
    created_at       = Column(DateTime, server_default=func.now())

    investigation = relationship("Investigation", back_populates="topics")
    keywords      = relationship("InvestigationKeyword", back_populates="topic", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<InvestigationTopic id={self.id} name={self.name!r}>"


class InvestigationKeyword(Base):
    """
    A specific search keyword expanded from a topic.
    Example topic "Security" → keywords: ["Nigeria insecurity", "Boko Haram", "kidnapping Nigeria", ...]
    """
    __tablename__ = "investigation_keywords"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)
    topic_id         = Column(Integer, ForeignKey("investigation_topics.id"), nullable=True)

    keyword          = Column(String(255), nullable=False)   # "Nigeria insecurity"
    auto_generated   = Column(Boolean, default=True)
    created_at       = Column(DateTime, server_default=func.now())

    investigation = relationship("Investigation", back_populates="keywords")
    topic         = relationship("InvestigationTopic", back_populates="keywords")

    def __repr__(self):
        return f"<InvestigationKeyword id={self.id} keyword={self.keyword!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# RELATED ENTITIES / PLATFORMS / SOURCES
# ─────────────────────────────────────────────────────────────────────────────

class RelatedEntity(Base):
    """
    Other people or organizations relevant to the investigation.
    Example: investigating Adeboye → related entities: Jonathan, Tinubu, CAN
    """
    __tablename__ = "related_entities"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    name             = Column(String(255), nullable=False)
    entity_type      = Column(String(100), nullable=True)  # "person" | "org" | "party" | "court"
    notes            = Column(Text, nullable=True)

    investigation = relationship("Investigation", back_populates="entities")

    def __repr__(self):
        return f"<RelatedEntity id={self.id} name={self.name!r}>"


class InvestigationPlatform(Base):
    """
    Platforms to search for this investigation.
    Example: YouTube, Twitter/X, Facebook, TikTok, Google News, Channels TV
    """
    __tablename__ = "investigation_platforms"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    name             = Column(String(100), nullable=False)   # "youtube" | "twitter" | "facebook"
    enabled          = Column(Boolean, default=True)
    last_searched_at = Column(DateTime, nullable=True)
    results_found    = Column(Integer, default=0)

    investigation = relationship("Investigation", back_populates="platforms")

    def __repr__(self):
        return f"<InvestigationPlatform id={self.id} name={self.name!r}>"


class InvestigationSource(Base):
    """
    A specific URL or source tied to this investigation.
    Can be a video, article, court document, official website, etc.
    """
    __tablename__ = "investigation_sources"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    url              = Column(Text, nullable=False)
    source_type      = Column(String(100), nullable=True)  # "video" | "article" | "pdf" | "court" | "tweet"
    publisher        = Column(String(255), nullable=True)
    publication_date = Column(Date, nullable=True)
    acquired_at      = Column(DateTime, server_default=func.now())
    trust_score      = Column(Float, default=0.5)         # 0.0–1.0

    # Chain of custody
    acquired_by      = Column(String(255), nullable=True)  # "system" | username
    checksum         = Column(String(128), nullable=True)  # SHA-256 of content

    investigation = relationship("Investigation", back_populates="sources")

    def __repr__(self):
        return f"<InvestigationSource id={self.id} type={self.source_type!r} url={self.url[:60]!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# FINDINGS  (replaces / extends Contradiction)
# ─────────────────────────────────────────────────────────────────────────────

class InvestigationFinding(Base):
    """
    A structured finding produced by the reasoning engine.
    Replaces the old binary Contradiction with full classification.

    finding_type values (from roadmap):
        Contradiction | PositionChange | Clarification | PolicyReversal |
        BrokenPromise | TimelineInconsistency | FactConflict | NumericalConflict |
        EvidenceGap | InsufficientEvidence | Duplicate | ContextChange |
        NeedsHumanReview | NoFinding
    """
    __tablename__ = "investigation_findings"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    # ── Finding classification ────────────────────────────────────────────────
    finding_type     = Column(String(100), nullable=False, default="NeedsHumanReview")
    confidence       = Column(Integer, default=0)          # 0–100
    explanation      = Column(Text, nullable=True)         # rule-based explanation
    llm_reasoning    = Column(Text, nullable=True)         # LLM stage reasoning

    # ── The two statements this finding connects ──────────────────────────────
    # Nullable so findings can exist before statements are linked
    statement_a_id   = Column(Integer, ForeignKey("statements.id"), nullable=True)
    statement_b_id   = Column(Integer, ForeignKey("statements.id"), nullable=True)

    # ── Backward compat: also link to old Contradiction if migrating ──────────
    contradiction_id = Column(Integer, ForeignKey("contradictions.id"), nullable=True)

    # ── Human review ─────────────────────────────────────────────────────────
    # Values: pending | approved | rejected | needs_more_evidence | merged
    status           = Column(String(50), default="pending", nullable=False)
    reviewer_notes   = Column(Text, nullable=True)
    reviewed_by      = Column(String(255), nullable=True)
    reviewed_at      = Column(DateTime, nullable=True)

    # ── Statement references (permanent evidence for investigation) ────────────
    # These fields ensure every finding references the source statements with full metadata
    statement_a_timestamp = Column(DateTime, nullable=True)        # When statement A was recorded
    statement_b_timestamp = Column(DateTime, nullable=True)        # When statement B was recorded
    statement_a_source_url = Column(String(512), nullable=True)     # Source URL for statement A
    statement_b_source_url = Column(String(512), nullable=True)     # Source URL for statement B
    statement_a_video_id = Column(String(512), nullable=True)       # Video path for statement A
    statement_b_video_id = Column(String(512), nullable=True)       # Video path for statement B
    statement_a_video_timestamp = Column(Float, nullable=True)      # Video timestamp for statement A
    statement_b_video_timestamp = Column(Float, nullable=True)      # Video timestamp for statement B
    statement_a_video_timestamp_end = Column(Float, nullable=True) # Video end timestamp for statement A
    statement_b_video_timestamp_end = Column(Float, nullable=True) # Video end timestamp for statement B

    # ── Editorial ─────────────────────────────────────────────────────────────
    editorial_summary = Column(Text, nullable=True)        # human-written, for reel caption
    reel_id           = Column(Integer, ForeignKey("reels.id"), nullable=True)  # if a reel was generated

    created_at        = Column(DateTime, server_default=func.now())
    updated_at        = Column(DateTime, onupdate=func.now(), nullable=True)

    # ── Relationships ─────────────────────────────────────────────────────────
    investigation = relationship("Investigation", back_populates="findings")
    statement_a   = relationship("Statement", foreign_keys=[statement_a_id])
    statement_b   = relationship("Statement", foreign_keys=[statement_b_id])
    evidence      = relationship("FindingEvidence", back_populates="finding", cascade="all, delete-orphan")

    def __repr__(self):
        return (
            f"<InvestigationFinding id={self.id} type={self.finding_type!r} "
            f"conf={self.confidence} status={self.status!r}>"
        )

    @classmethod
    def create_with_evidence(cls, db_session, investigation_id, stmt_a, stmt_b, finding_data):
        """
        Create a finding with proper evidence references, ensuring no duplication.
        This ensures evidence belongs permanently to the investigation.

        Args:
            db_session: SQLAlchemy database session
            investigation_id: ID of the investigation
            stmt_a: Statement object A
            stmt_b: Statement object B
            finding_data: Dictionary containing finding metadata

        Returns:
            Created InvestigationFinding object
        """
        # Check for duplicate findings (same statements, same investigation)
        existing_finding = db_session.query(cls).filter(
            cls.investigation_id == investigation_id,
            cls.statement_a_id == stmt_a.id,
            cls.statement_b_id == stmt_b.id
        ).first()

        if existing_finding:
            raise ValueError(f"Duplicate finding: Investigation {investigation_id} already has a finding for statements {stmt_a.id} and {stmt_b.id}")

        # Create finding with full statement references
        finding = cls(
            investigation_id=investigation_id,
            finding_type=finding_data.get('finding_type', 'Contradiction'),
            confidence=finding_data.get('confidence', 0),
            explanation=finding_data.get('explanation', ''),
            statement_a_id=stmt_a.id,
            statement_b_id=stmt_b.id,
            status=finding_data.get('status', 'pending'),
            # Permanent evidence references
            statement_a_timestamp=stmt_a.timestamp,
            statement_b_timestamp=stmt_b.timestamp,
            statement_a_source_url=stmt_a.source_url,
            statement_b_source_url=stmt_b.source_url,
            statement_a_video_id=stmt_a.video_path,
            statement_b_video_id=stmt_b.video_path,
            statement_a_video_timestamp=stmt_a.video_timestamp,
            statement_b_video_timestamp=stmt_b.video_timestamp,
            statement_a_video_timestamp_end=stmt_a.video_timestamp_end,
            statement_b_video_timestamp_end=stmt_b.video_timestamp_end,
            # Additional metadata
            llm_reasoning=finding_data.get('llm_reasoning', ''),
            editorial_summary=finding_data.get('editorial_summary', '')
        )

        db_session.add(finding)
        return finding


class FindingEvidence(Base):
    """
    A piece of evidence attached to a specific finding.
    Can be a video clip, article, court doc, tweet, etc.
    """
    __tablename__ = "finding_evidence"

    id          = Column(Integer, primary_key=True, index=True)
    finding_id  = Column(Integer, ForeignKey("investigation_findings.id"), nullable=False)

    # ── Evidence content ──────────────────────────────────────────────────────
    evidence_type = Column(String(100), nullable=False)
    # Values: video | audio | article | pdf | tweet | court_document |
    #         government_report | press_release | image | statistic | other

    url           = Column(Text, nullable=True)
    local_path    = Column(String(512), nullable=True)  # downloaded copy
    title         = Column(String(512), nullable=True)
    publisher     = Column(String(255), nullable=True)
    published_at  = Column(Date, nullable=True)

    # ── For video evidence: exact timestamps ──────────────────────────────────
    video_timestamp_start = Column(Float, nullable=True)
    video_timestamp_end   = Column(Float, nullable=True)

    # ── Chain of custody ──────────────────────────────────────────────────────
    acquired_at   = Column(DateTime, server_default=func.now())
    acquired_by   = Column(String(255), nullable=True)
    checksum      = Column(String(128), nullable=True)   # SHA-256
    trust_score   = Column(Float, default=0.5)           # 0.0–1.0

    finding = relationship("InvestigationFinding", back_populates="evidence")

    def __repr__(self):
        return f"<FindingEvidence id={self.id} type={self.evidence_type!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# TIMELINE
# ─────────────────────────────────────────────────────────────────────────────

class TimelineEvent(Base):
    """
    Any datable event relevant to the investigation.
    Not just videos — includes speeches, tweets, court docs, news articles,
    press releases, official statements, books, podcasts.
    """
    __tablename__ = "timeline_events"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    # ── Event details ─────────────────────────────────────────────────────────
    event_date       = Column(Date,    nullable=True)
    event_details    = Column(Text,    nullable=False)
    event_type       = Column(String(100), nullable=True)
    # Values: video | speech | interview | tweet | court_document |
    #         news_article | fact_check | press_release | book |
    #         documentary | podcast | radio | government_report | other

    source_url       = Column(Text, nullable=True)
    source_title     = Column(String(512), nullable=True)
    publisher        = Column(String(255), nullable=True)

    # ── Optional link to a Statement in the DB ────────────────────────────────
    statement_id     = Column(Integer, ForeignKey("statements.id"), nullable=True)

    # ── Optional link to a Finding ────────────────────────────────────────────
    finding_id       = Column(Integer, ForeignKey("investigation_findings.id"), nullable=True)

    created_at       = Column(DateTime, server_default=func.now())

    investigation = relationship("Investigation", back_populates="timeline")
    statement     = relationship("Statement",             foreign_keys=[statement_id])
    finding       = relationship("InvestigationFinding",  foreign_keys=[finding_id])

    def __repr__(self):
        return (
            f"<TimelineEvent id={self.id} date={self.event_date} "
            f"type={self.event_type!r}>"
        )


# ─────────────────────────────────────────────────────────────────────────────
# EVIDENCE PACKAGE
# ─────────────────────────────────────────────────────────────────────────────

class EvidencePackage(Base):
    """
    A curated bundle of evidence for an investigation or finding.
    Used when exporting a full evidence dossier for publication or legal use.
    """
    __tablename__ = "evidence_packages"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    # ── Package metadata ──────────────────────────────────────────────────────
    title            = Column(String(512), nullable=True)
    package_path     = Column(String(512), nullable=True)   # path to ZIP/PDF export
    package_format   = Column(String(50),  nullable=True)   # "zip" | "pdf" | "json"
    item_count       = Column(Integer, default=0)

    # ── Chain of custody ──────────────────────────────────────────────────────
    created_by       = Column(String(255), nullable=True)
    created_at       = Column(DateTime, server_default=func.now())
    checksum         = Column(String(128), nullable=True)   # SHA-256 of package

    investigation = relationship("Investigation", back_populates="evidence_packages")

    def __repr__(self):
        return f"<EvidencePackage id={self.id} items={self.item_count} path={self.package_path!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# EDITORIAL REVIEW  (human review layer — AI proposes, human decides)
# ─────────────────────────────────────────────────────────────────────────────

class EditorialReview(Base):
    """
    A human editorial decision on an investigation or finding.
    AI proposes. Reviewer approves, rejects, edits, merges, or requests more evidence.

    decision values:
        approved | rejected | edited | merged | needs_evidence | escalated
    """
    __tablename__ = "editorial_reviews"

    id               = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=False)

    # ── What was reviewed ─────────────────────────────────────────────────────
    finding_id       = Column(Integer, ForeignKey("investigation_findings.id"), nullable=True)
    reel_id          = Column(Integer, ForeignKey("reels.id"), nullable=True)
    review_target    = Column(String(100), nullable=False)
    # Values: "finding" | "reel" | "investigation" | "evidence_package"

    # ── Decision ─────────────────────────────────────────────────────────────
    decision         = Column(String(50), nullable=False)
    notes            = Column(Text, nullable=True)           # reviewer's written notes
    edited_content   = Column(Text, nullable=True)           # if reviewer rewrote anything

    # ── Provenance ────────────────────────────────────────────────────────────
    reviewed_by      = Column(String(255), nullable=True)    # username or "admin"
    reviewed_at      = Column(DateTime, server_default=func.now())

    investigation = relationship("Investigation", back_populates="editorial_reviews")
    finding       = relationship("InvestigationFinding", foreign_keys=[finding_id])

    def __repr__(self):
        return (
            f"<EditorialReview id={self.id} target={self.review_target!r} "
            f"decision={self.decision!r} by={self.reviewed_by!r}>"
        )


# ─────────────────────────────────────────────────────────────────────────────

# Migration is handled by: backend/migrate_db_phase15.py
# Run: python3 backend/migrate_db_phase15.py
