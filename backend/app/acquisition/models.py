"""Database models for the Content Acquisition service (Phase 1).

These models are imported by the FastAPI router and are part of the global
SQLAlchemy ``Base`` metadata, so they will be created automatically when the
application starts (``backend/app/db_init.py`` calls ``Base.metadata.create_all``).

The design mirrors the schema described in the Phase 1 README:

* ``Video`` stores raw media metadata and a checksum for deduplication.
* ``Source`` stores user‑configured monitoring definitions (keywords, hashtags,
  accounts, etc.) and scheduling information.

Both tables are deliberately simple – additional columns can be added later
without breaking the existing schema because all new columns are nullable.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, JSON, Text
from sqlalchemy.dialects.postgresql import JSONB
# Import the global Base from the main app package. The models live in a subpackage
# (backend/app/acquisition), so we need a relative import that goes up one level.
from ..db import Base


class Source(Base):
    """User‑defined content source for periodic crawling.

    ``platform`` is a free‑form string (e.g. ``youtube``, ``facebook``, ``x``).
    ``query`` holds the search term, hashtag, or account identifier.
    ``frequency_minutes`` determines how often the scheduler should run the
    crawler for this source.
    """

    __tablename__ = "sources"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    platform = Column(String(50), nullable=False)
    query = Column(String(512), nullable=False)
    frequency_minutes = Column(Integer, nullable=False, default=60)
    enabled = Column(Boolean, default=True, nullable=False)
    last_run_at = Column(DateTime, nullable=True)
    config_json = Column(JSONB, nullable=True)


class Video(Base):
    """Metadata for an ingested video.

    ``checksum_sha256`` is used for deduplication – the column is declared as
    ``UNIQUE`` at the database level (see the README for the raw SQL).  The ORM
    model does not enforce the uniqueness constraint directly, but the DB will
    raise an ``IntegrityError`` which we can catch in the API layer.
    """

    __tablename__ = "videos"

    id = Column(Integer, primary_key=True)
    platform = Column(String(50), nullable=False)
    source_url = Column(String(512), nullable=False)
    title = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    publish_date = Column(DateTime, nullable=True)
    channel_id = Column(String(255), nullable=True)
    channel_name = Column(String(255), nullable=True)
    engagement_json = Column(JSONB, nullable=True)
    checksum_sha256 = Column(String(64), nullable=True, unique=True)
    storage_path = Column(String(512), nullable=False)
    discovered_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    metadata_json = Column(JSONB, nullable=True)
