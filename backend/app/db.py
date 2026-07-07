"""
db.py — SQLAlchemy database engine and session factory.

This file was missing. Every module that does:
    from app.db import SessionLocal, Base, engine
now has it.

DATABASE_URL is read from .env:
    DATABASE_URL=sqlite:////home/emmanuel/reels/backend/reels.db

Default (if .env not found): sqlite:///./reels.db in cwd.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# ── Load DATABASE_URL from environment / .env ─────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./reels.db")

# ── Engine ────────────────────────────────────────────────────────────────────
# check_same_thread=False is required for SQLite with FastAPI
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,          # set True to log all SQL (useful for debugging)
)

# ── Session factory ───────────────────────────────────────────────────────────
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# ── Declarative base (all ORM models inherit from this) ───────────────────────
Base = declarative_base()


# ── FastAPI dependency ────────────────────────────────────────────────────────
def get_db():
    """Yield a DB session, closing it when the request finishes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
