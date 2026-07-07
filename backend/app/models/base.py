"""
models.py  –  SQLAlchemy ORM models for the Reels backend.

CHANGES vs original:
  Statement:
    + video_path       (String 512, nullable)  — path to the source video file
    + video_timestamp  (Float, nullable)        — seconds into the video where
                                                  this statement starts
    + person_name      (String 255, nullable)   — alias for `entity`, kept for
                                                  compatibility with detection code
  Contradiction:
    + nli_score        (Float, nullable)        — raw NLI contradiction score 0-1
    + llm_verdict      (String 50, nullable)    — "CONTRADICTION" / "NOT_CONTRADICTION"
    + llm_confidence   (Float, nullable)        — LLM confidence 0-1
    + llm_explanation  (Text, nullable)         — LLM explanation text
    + composite_score  (Float, nullable)        — weighted hybrid score
    + status           (String 50)             — "pending" / "approved" / "rejected"

All original columns and relationships are preserved exactly.
New columns are nullable so existing DB rows are unaffected.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Float, ForeignKey, Boolean, func
from sqlalchemy.orm import relationship

try:
    from ..db import Base          # when inside models/ package
except ImportError:
    from backend.app.db import Base  # fallback


# ─────────────────────────────────────────────────────────────────────────────
class Statement(Base):
    """A transcribed statement made by a political figure."""

    __tablename__ = "statements"

    id               = Column(Integer, primary_key=True)
    entity           = Column(String(255), nullable=False)      # e.g. "Bola Tinubu"
    text             = Column(Text, nullable=False)              # transcribed sentence
    source_url       = Column(String(512))                       # URL of the original video

    # ── NEW: video clip location ──────────────────────────────────────────────
    video_path           = Column(String(512), nullable=True)    # absolute path to source .mp4
    video_timestamp      = Column(Float,       nullable=True)    # clip start (seconds)
    video_timestamp_end  = Column(Float,       nullable=True)    # clip end (seconds)

    # ── Investigation link (Phase 15.1 Step 3) ────────────────────────────────
    investigation_id = Column(Integer, ForeignKey("investigations.id"), nullable=True)

    # ── timestamp of when statement was recorded ──────────────────────────────
    timestamp        = Column(DateTime, server_default=func.now(), nullable=False)

    # ── convenience alias used by detection code ──────────────────────────────
    @property
    def person_name(self) -> str:
        """Alias for `entity` — used by the hybrid detection pipeline."""
        return self.entity

    # ── relationships ──────────────────────────────────────────────────────────
    investigation = relationship(
        "Investigation",
        foreign_keys=[investigation_id],
        back_populates="statements",
    )
    contradictions = relationship(
        "Contradiction",
        back_populates="original",
        foreign_keys="Contradiction.original_id",
        cascade="all, delete-orphan",
    )
    contradicted_by = relationship(
        "Contradiction",
        back_populates="contradict",
        foreign_keys="Contradiction.contradict_id",
        cascade="all, delete-orphan",
    )
    reels_as_original = relationship(
        "Reel",
        back_populates="original_statement",
        foreign_keys="Reel.original_id",
        cascade="all, delete-orphan",
    )
    reels_as_contradiction = relationship(
        "Reel",
        back_populates="contradiction_statement",
        foreign_keys="Reel.contradiction_id",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return (
            f"<Statement id={self.id} entity={self.entity!r} "
            f"ts={self.video_timestamp} text={self.text[:40]!r}>"
        )


# ─────────────────────────────────────────────────────────────────────────────
class Contradiction(Base):
    """A detected contradiction between two Statements."""

    __tablename__ = "contradictions"

    id                  = Column(Integer, primary_key=True)
    original_id         = Column(Integer, ForeignKey("statements.id"), nullable=False)
    contradict_id       = Column(Integer, ForeignKey("statements.id"), nullable=False)
    confidence          = Column(Integer, nullable=False)        # 0-100 composite confidence
    explanation         = Column(Text)
    contradiction_type  = Column(String, nullable=True)
    created_at          = Column(DateTime, server_default=func.now(), nullable=False)

    # ── NEW: pipeline stage scores ─────────────────────────────────────────────
    nli_score           = Column(Float,   nullable=True)         # Stage 2 NLI score 0-1
    llm_verdict         = Column(String(50), nullable=True)      # Stage 3 LLM verdict string
    llm_confidence      = Column(Float,   nullable=True)         # Stage 3 LLM confidence 0-1
    llm_explanation     = Column(Text,    nullable=True)         # Stage 3 LLM explanation
    composite_score     = Column(Float,   nullable=True)         # weighted hybrid score 0-1

    # ── NEW: admin workflow status ─────────────────────────────────────────────
    status              = Column(String(50), server_default="pending", nullable=False)
    # status values: "pending" | "approved" | "rejected"

    # ── relationships ──────────────────────────────────────────────────────────
    original = relationship(
        "Statement",
        foreign_keys=[original_id],
        back_populates="contradictions",
    )
    contradict = relationship(
        "Statement",
        foreign_keys=[contradict_id],
        back_populates="contradicted_by",
    )

    def __repr__(self):
        return (
            f"<Contradiction id={self.id} conf={self.confidence} "
            f"status={self.status!r} type={self.contradiction_type!r}>"
        )


# ─────────────────────────────────────────────────────────────────────────────
class Reel(Base):
    """A generated video reel for a contradiction pair."""

    __tablename__ = "reels"

    id               = Column(Integer, primary_key=True)
    original_id      = Column(Integer, ForeignKey("statements.id"), nullable=False)
    contradiction_id = Column(Integer, ForeignKey("statements.id"), nullable=False)
    video_path       = Column(String(512), nullable=False)       # path to generated .mp4
    created_at       = Column(DateTime, server_default=func.now(), nullable=False)
    approved         = Column(Boolean, default=False, nullable=False)

    # ── relationships ──────────────────────────────────────────────────────────
    original_statement = relationship(
        "Statement",
        foreign_keys=[original_id],
        back_populates="reels_as_original",
    )
    contradiction_statement = relationship(
        "Statement",
        foreign_keys=[contradiction_id],
        back_populates="reels_as_contradiction",
    )

    def __repr__(self):
        return (
            f"<Reel id={self.id} approved={self.approved} "
            f"path={self.video_path!r}>"
        )


# ─────────────────────────────────────────────────────────────────────────────
class PublishJob(Base):
    """A queued or completed social-media publish job for a Reel."""

    __tablename__ = "publish_jobs"

    id           = Column(Integer, primary_key=True)
    reel_id      = Column(Integer, ForeignKey("reels.id"), nullable=False)
    platform     = Column(String(50), nullable=False)             # "telegram", "tiktok", etc.
    status       = Column(String(50), server_default="pending", nullable=False)
    created_at   = Column(DateTime, server_default=func.now(), nullable=False)
    completed_at = Column(DateTime, nullable=True)

    reel = relationship("Reel", back_populates="publish_jobs")

    def __repr__(self):
        return (
            f"<PublishJob id={self.id} platform={self.platform!r} "
            f"status={self.status!r}>"
        )


# Keep the back-reference on Reel (avoids circular definition in the class body)
Reel.publish_jobs = relationship(
    "PublishJob",
    back_populates="reel",
    cascade="all, delete-orphan",
)


# ─────────────────────────────────────────────────────────────────────────────
# AUTO-MIGRATION: Run on every import — adds missing columns if DB is outdated.
# This means you NEVER need to run migrate_db.py manually.
# Safe to run multiple times (skips existing columns).
# ─────────────────────────────────────────────────────────────────────────────
def _auto_migrate():
    """Add new columns to existing DB tables without dropping data."""
    import sqlite3 as _sqlite3
    import logging as _logging
    _log = _logging.getLogger(__name__)

    try:
        from .db import engine as _engine
    except ImportError:
        try:
            from app.db import engine as _engine
        except ImportError:
            return  # Can't find engine — skip silently

    try:
        db_url = str(_engine.url)
        if not db_url.startswith("sqlite"):
            return  # Only SQLite needs ALTER TABLE; Postgres handles it differently

        # Extract the file path from sqlite:////path/to/file.db
        db_file = db_url.replace("sqlite:///", "").replace("sqlite+pysqlite:///", "")
        if not db_file or not __import__("os").path.exists(db_file):
            return

        conn = _sqlite3.connect(db_file)
        cur  = conn.cursor()

        def _cols(table):
            cur.execute(f"PRAGMA table_info({table})")
            return {row[1] for row in cur.fetchall()}

        def _add(table, col, col_type, default=None):
            if col not in _cols(table):
                sql = f"ALTER TABLE {table} ADD COLUMN {col} {col_type}"
                if default is not None:
                    sql += f" DEFAULT {default}"
                cur.execute(sql)
                _log.info("AUTO-MIGRATE: added %s.%s (%s)", table, col, col_type)
                return True
            return False

        changed = False
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {r[0] for r in cur.fetchall()}

        if "statements" in tables:
            changed |= _add("statements", "video_path",          "VARCHAR(512)")
            changed |= _add("statements", "video_timestamp",      "REAL")
            changed |= _add("statements", "video_timestamp_end",  "REAL")

        if "contradictions" in tables:
            changed |= _add("contradictions", "status",           "VARCHAR(50)", default="'pending'")
            changed |= _add("contradictions", "nli_score",        "REAL")
            changed |= _add("contradictions", "llm_verdict",      "VARCHAR(50)")
            changed |= _add("contradictions", "llm_confidence",   "REAL")
            changed |= _add("contradictions", "llm_explanation",  "TEXT")
            changed |= _add("contradictions", "composite_score",  "REAL")

        if changed:
            conn.commit()
            _log.info("AUTO-MIGRATE complete — DB columns are up to date")

        conn.close()

    except Exception as _e:
        _log.warning("AUTO-MIGRATE skipped: %s", _e)


_auto_migrate()

