#!/usr/bin/env python3
"""
migrate_db.py  -  Add new columns to existing reels.db without data loss.
Run from ~/reels:  python3 backend/migrate_db.py
Safe to run multiple times - skips columns that already exist.
"""

import sqlite3
import sys
import logging
from pathlib import Path
from urllib.parse import urlparse

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
RESET  = "\033[0m"

# Import config to get centralized DATABASE_URL
try:
    from app.config import settings
    DATABASE_URL = settings.DATABASE_URL
except ImportError:
    try:
        from backend.app.config import settings
        DATABASE_URL = settings.DATABASE_URL
    except ImportError:
        DATABASE_URL = "sqlite:///./reels.db"

logger.info(f"Using DATABASE_URL: {DATABASE_URL}")

# Parse SQLite database path from URL
def get_db_path(db_url: str) -> Path:
    """Extract file path from SQLite connection string."""
    if db_url.startswith("sqlite:///"):
        path_str = db_url.replace("sqlite:///", "")
        return Path(path_str)
    elif db_url.startswith("sqlite://"):
        path_str = db_url.replace("sqlite://", "")
        return Path(path_str)
    else:
        return Path("reels.db")

DB_PATH = get_db_path(DATABASE_URL)

if not DB_PATH.exists():
    print(f"{YELLOW}Database not found at {DB_PATH} - will be created on first server run.{RESET}")
    logger.warning(f"Database not found at {DB_PATH}")
    sys.exit(0)

print(f"\nDatabase: {DB_PATH}")
print(f"Size:     {DB_PATH.stat().st_size // 1024} KB\n")
logger.info(f"Migration started for database: {DB_PATH} ({DB_PATH.stat().st_size // 1024} KB)")


def get_columns(cursor, table):
    cursor.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cursor.fetchall()}


def add_column(cursor, table, column, col_type, default=None):
    existing = get_columns(cursor, table)
    if column in existing:
        msg = f"Column {table}.{column} already exists - skipping"
        print(f"  {YELLOW}SKIP{RESET}  {table}.{column} - already exists")
        logger.debug(msg)
        return False
    sql = (f"ALTER TABLE {table} ADD COLUMN {column} {col_type} DEFAULT {default}"
           if default else
           f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
    cursor.execute(sql)
    msg = f"Added column {table}.{column} ({col_type})"
    print(f"  {GREEN}ADD {RESET}  {table}.{column}  ({col_type})")
    logger.info(msg)
    return True


def check_table_exists(cursor, table):
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
    return cursor.fetchone() is not None


def run():
    logger.info("Starting database migration")
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    print("-" * 50)
    print("MIGRATING: statements table")
    print("-" * 50)
    logger.info("Checking statements table")
    if not check_table_exists(cur, "statements"):
        msg = "Table 'statements' does not exist - skipping"
        print(f"  {YELLOW}Table 'statements' does not exist - skipping{RESET}")
        logger.warning(msg)
    else:
        cols = get_columns(cur, "statements")
        print(f"  Existing columns: {sorted(cols)}\n")
        logger.debug(f"Existing columns in statements: {sorted(cols)}")
        add_column(cur, "statements", "video_path",     "VARCHAR(512)")
        add_column(cur, "statements", "video_timestamp", "REAL")
        add_column(cur, "statements", "video_timestamp_end", "REAL")
        add_column(cur, "statements", "asr_confidence", "REAL")
        add_column(cur, "statements", "diarization_confidence", "REAL")

    print()
    print("-" * 50)
    print("MIGRATING: contradictions table")
    print("-" * 50)
    logger.info("Checking contradictions table")
    if not check_table_exists(cur, "contradictions"):
        msg = "Table 'contradictions' does not exist - skipping"
        print(f"  {YELLOW}Table 'contradictions' does not exist - skipping{RESET}")
        logger.warning(msg)
    else:
        cols = get_columns(cur, "contradictions")
        print(f"  Existing columns: {sorted(cols)}\n")
        logger.debug(f"Existing columns in contradictions: {sorted(cols)}")
        add_column(cur, "contradictions", "nli_score",       "REAL")
        add_column(cur, "contradictions", "llm_verdict",     "VARCHAR(50)")
        add_column(cur, "contradictions", "llm_confidence",  "REAL")
        add_column(cur, "contradictions", "llm_explanation", "TEXT")
        add_column(cur, "contradictions", "composite_score", "REAL")
        add_column(cur, "contradictions", "status", "VARCHAR(50)", default="'pending'")

    conn.commit()
    conn.close()
    logger.info("Database migration completed successfully")

    print()
    print("-" * 50)
    print(f"{GREEN}Migration complete.{RESET}")
    print()

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()
    for table in ("statements", "contradictions", "reels", "publish_jobs"):
        if check_table_exists(cur, table):
            cols = sorted(get_columns(cur, table))
            print(f"  {table}: {cols}")
            logger.info(f"Final schema for {table}: {cols}")
    conn.close()
    print()
    logger.info("Database schema verification complete")


if __name__ == "__main__":
    run()
