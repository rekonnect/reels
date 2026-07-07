#!/usr/bin/env python3
"""
migrate_db_phase15.py — Phase 15.1 database migration.

PURPOSE:
    Create all Investigation domain tables.
    Add investigation_id and provenance fields to existing tables.
    Non-destructive — skips columns/tables that already exist.

USAGE:
    cd ~/reels
    python3 backend/migrate_db_phase15.py

WHAT IT CREATES:
    New tables:
        investigations
        investigation_topics
        investigation_keywords
        related_entities
        investigation_platforms
        investigation_sources
        investigation_findings
        timeline_events
        evidence_packages
        finding_evidence
        editorial_reviews

    Altered tables:
        statements  — adds: investigation_id, source_platform,
                            source_upload_date, source_channel,
                            speaker_label, speaker_confidence
        reels       — adds: investigation_id, finding_id
"""

import sqlite3
import sys
from pathlib import Path

GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


# ── Find the database ─────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent.resolve()

CANDIDATES = [
    SCRIPT_DIR / "reels.db",                             # backend/reels.db  ← REAL
    SCRIPT_DIR.parent / "reels.db",                      # ~/reels/reels.db
    Path.home() / "reels" / "backend" / "reels.db",
]

DB_PATH = None
for c in CANDIDATES:
    if c.exists() and c.stat().st_size > 1000:
        DB_PATH = c
        break

if DB_PATH is None:
    print(f"{RED}❌ reels.db not found. Start the server once first.{RESET}")
    sys.exit(1)

print(f"\n{BOLD}DATABASE: {DB_PATH}{RESET}")
print(f"Size:     {DB_PATH.stat().st_size // 1024} KB\n")

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cur = conn.cursor()


# ── Helpers ───────────────────────────────────────────────────────────────────

def table_exists(name: str) -> bool:
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,))
    return cur.fetchone() is not None


def get_columns(table: str) -> set:
    cur.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cur.fetchall()}


def add_column(table: str, col: str, col_type: str, default=None):
    if col in get_columns(table):
        print(f"  {YELLOW}SKIP{RESET}   {table}.{col}")
        return
    sql = f"ALTER TABLE {table} ADD COLUMN {col} {col_type}"
    if default is not None:
        sql += f" DEFAULT {default}"
    cur.execute(sql)
    print(f"  {GREEN}ADD{RESET}    {table}.{col}  ({col_type})")


def create_table(name: str, ddl: str):
    if table_exists(name):
        print(f"  {YELLOW}EXISTS{RESET}  {name}")
        return
    cur.execute(ddl)
    print(f"  {GREEN}CREATE{RESET} {name}")


# ── New tables ────────────────────────────────────────────────────────────────

print(f"{BOLD}── Creating investigation tables ──────────────────────────{RESET}")

create_table("investigations", """
    CREATE TABLE investigations (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        subject         VARCHAR(255) NOT NULL,
        heading         VARCHAR(512) NOT NULL,
        description     TEXT,
        start_date      DATE,
        end_date        DATE,
        status          VARCHAR(50)  NOT NULL DEFAULT 'draft',
        priority        INTEGER      NOT NULL DEFAULT 1,
        created_by      VARCHAR(255),
        created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at      DATETIME,
        videos_found         INTEGER NOT NULL DEFAULT 0,
        statements_extracted INTEGER NOT NULL DEFAULT 0,
        findings_count       INTEGER NOT NULL DEFAULT 0,
        reels_generated      INTEGER NOT NULL DEFAULT 0
    )
""")

create_table("investigation_topics", """
    CREATE TABLE investigation_topics (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        name             VARCHAR(255) NOT NULL,
        auto_generated   BOOLEAN NOT NULL DEFAULT 1,
        created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
""")

create_table("investigation_keywords", """
    CREATE TABLE investigation_keywords (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        topic_id         INTEGER REFERENCES investigation_topics(id) ON DELETE SET NULL,
        keyword          VARCHAR(255) NOT NULL,
        auto_generated   BOOLEAN NOT NULL DEFAULT 1,
        created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
""")

create_table("related_entities", """
    CREATE TABLE related_entities (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        name             VARCHAR(255) NOT NULL,
        entity_type      VARCHAR(100),
        notes            TEXT
    )
""")

create_table("investigation_platforms", """
    CREATE TABLE investigation_platforms (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        name             VARCHAR(100) NOT NULL,
        enabled          BOOLEAN NOT NULL DEFAULT 1,
        last_searched_at DATETIME,
        results_found    INTEGER NOT NULL DEFAULT 0
    )
""")

create_table("investigation_sources", """
    CREATE TABLE investigation_sources (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        url              TEXT NOT NULL,
        source_type      VARCHAR(100),
        publisher        VARCHAR(255),
        publication_date DATE,
        acquired_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        acquired_by      VARCHAR(255),
        trust_score      REAL NOT NULL DEFAULT 0.5,
        checksum         VARCHAR(128)
    )
""")

create_table("investigation_findings", """
    CREATE TABLE investigation_findings (
        id                INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id  INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        finding_type      VARCHAR(100) NOT NULL DEFAULT 'NeedsHumanReview',
        confidence        INTEGER NOT NULL DEFAULT 0,
        explanation       TEXT,
        llm_reasoning     TEXT,
        statement_a_id    INTEGER REFERENCES statements(id) ON DELETE SET NULL,
        statement_b_id    INTEGER REFERENCES statements(id) ON DELETE SET NULL,
        contradiction_id  INTEGER REFERENCES contradictions(id) ON DELETE SET NULL,
        status            VARCHAR(50) NOT NULL DEFAULT 'pending',
        reviewer_notes    TEXT,
        reviewed_by       VARCHAR(255),
        reviewed_at       DATETIME,
        editorial_summary TEXT,
        reel_id           INTEGER REFERENCES reels(id) ON DELETE SET NULL,
        created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at        DATETIME
    )
""")

create_table("finding_evidence", """
    CREATE TABLE finding_evidence (
        id                    INTEGER PRIMARY KEY AUTOINCREMENT,
        finding_id            INTEGER NOT NULL REFERENCES investigation_findings(id) ON DELETE CASCADE,
        evidence_type         VARCHAR(100) NOT NULL,
        url                   TEXT,
        local_path            VARCHAR(512),
        title                 VARCHAR(512),
        publisher             VARCHAR(255),
        published_at          DATE,
        video_timestamp_start REAL,
        video_timestamp_end   REAL,
        acquired_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        acquired_by           VARCHAR(255),
        trust_score           REAL NOT NULL DEFAULT 0.5,
        checksum              VARCHAR(128)
    )
""")

create_table("timeline_events", """
    CREATE TABLE timeline_events (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        event_date       DATE,
        event_details    TEXT NOT NULL,
        event_type       VARCHAR(100),
        source_url       TEXT,
        source_title     VARCHAR(512),
        publisher        VARCHAR(255),
        statement_id     INTEGER REFERENCES statements(id) ON DELETE SET NULL,
        finding_id       INTEGER REFERENCES investigation_findings(id) ON DELETE SET NULL,
        created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
""")

create_table("evidence_packages", """
    CREATE TABLE evidence_packages (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        title            VARCHAR(512),
        package_path     VARCHAR(512),
        package_format   VARCHAR(50),
        item_count       INTEGER NOT NULL DEFAULT 0,
        created_by       VARCHAR(255),
        created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        checksum         VARCHAR(128)
    )
""")

create_table("editorial_reviews", """
    CREATE TABLE editorial_reviews (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        finding_id       INTEGER REFERENCES investigation_findings(id) ON DELETE SET NULL,
        reel_id          INTEGER REFERENCES reels(id) ON DELETE SET NULL,
        review_target    VARCHAR(100) NOT NULL,
        decision         VARCHAR(50)  NOT NULL,
        notes            TEXT,
        edited_content   TEXT,
        reviewed_by      VARCHAR(255),
        reviewed_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
""")


# ── Indexes ───────────────────────────────────────────────────────────────────

print(f"\n{BOLD}── Creating indexes ───────────────────────────────────────{RESET}")

indexes = [
    ("idx_inv_status",          "investigations",          "status"),
    ("idx_inv_subject",         "investigations",          "subject"),
    ("idx_topics_inv",          "investigation_topics",    "investigation_id"),
    ("idx_keywords_inv",        "investigation_keywords",  "investigation_id"),
    ("idx_keywords_topic",      "investigation_keywords",  "topic_id"),
    ("idx_platforms_inv",       "investigation_platforms", "investigation_id"),
    ("idx_sources_inv",         "investigation_sources",   "investigation_id"),
    ("idx_findings_inv",        "investigation_findings",  "investigation_id"),
    ("idx_findings_status",     "investigation_findings",  "status"),
    ("idx_findings_type",       "investigation_findings",  "finding_type"),
    ("idx_findings_stmt_a",     "investigation_findings",  "statement_a_id"),
    ("idx_findings_stmt_b",     "investigation_findings",  "statement_b_id"),
    ("idx_evidence_finding",    "finding_evidence",        "finding_id"),
    ("idx_timeline_inv",        "timeline_events",         "investigation_id"),
    ("idx_timeline_date",       "timeline_events",         "event_date"),
    ("idx_packages_inv",        "evidence_packages",       "investigation_id"),
    ("idx_reviews_inv",         "editorial_reviews",       "investigation_id"),
    ("idx_reviews_finding",     "editorial_reviews",       "finding_id"),
]

for idx_name, table, col in indexes:
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND name=?", (idx_name,)
    )
    if cur.fetchone():
        print(f"  {YELLOW}SKIP{RESET}   {idx_name}")
    else:
        cur.execute(f"CREATE INDEX {idx_name} ON {table}({col})")
        print(f"  {GREEN}ADD{RESET}    {idx_name}")


# ── Alter existing tables ─────────────────────────────────────────────────────

print(f"\n{BOLD}── Altering statements table ──────────────────────────────{RESET}")

if table_exists("statements"):
    add_column("statements", "investigation_id",   "INTEGER REFERENCES investigations(id)")
    add_column("statements", "source_platform",    "VARCHAR(100)")   # "youtube" | "twitter" | "telegram"
    add_column("statements", "source_upload_date", "DATE")           # real upload date from metadata
    add_column("statements", "source_channel",     "VARCHAR(255)")   # channel/uploader name
    add_column("statements", "speaker_label",      "VARCHAR(100)")   # diarizer label e.g. "SPEAKER_00"
    add_column("statements", "speaker_confidence", "REAL")           # diarizer confidence 0–1
else:
    print(f"  {YELLOW}statements table not found — skipping{RESET}")

print(f"\n{BOLD}── Altering reels table ───────────────────────────────────{RESET}")

if table_exists("reels"):
    add_column("reels", "investigation_id", "INTEGER REFERENCES investigations(id)")
    add_column("reels", "finding_id",       "INTEGER REFERENCES investigation_findings(id)")
else:
    print(f"  {YELLOW}reels table not found — skipping{RESET}")


# ── Commit ────────────────────────────────────────────────────────────────────

conn.commit()
conn.close()


# ── Verification ──────────────────────────────────────────────────────────────

print(f"\n{BOLD}── Verification ───────────────────────────────────────────{RESET}")

conn2 = sqlite3.connect(DB_PATH)
cur2  = conn2.cursor()

expected_tables = [
    "investigations", "investigation_topics", "investigation_keywords",
    "related_entities", "investigation_platforms", "investigation_sources",
    "investigation_findings", "finding_evidence", "timeline_events",
    "evidence_packages", "editorial_reviews",
]

errors = 0
for t in expected_tables:
    cur2.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,))
    if cur2.fetchone():
        print(f"  {GREEN}✅{RESET} {t}")
    else:
        print(f"  {RED}❌{RESET} {t}  MISSING")
        errors += 1

# Check new columns on statements
if table_exists("statements"):
    cur2.execute("PRAGMA table_info(statements)")
    stmt_cols = {r[1] for r in cur2.fetchall()}
    for col in ["investigation_id", "source_platform", "source_upload_date",
                "source_channel", "speaker_label", "speaker_confidence"]:
        icon = f"{GREEN}✅{RESET}" if col in stmt_cols else f"{RED}❌{RESET}"
        print(f"  {icon} statements.{col}")
        if col not in stmt_cols:
            errors += 1

# Check new columns on reels
if table_exists("reels"):
    cur2.execute("PRAGMA table_info(reels)")
    reel_cols = {r[1] for r in cur2.fetchall()}
    for col in ["investigation_id", "finding_id"]:
        icon = f"{GREEN}✅{RESET}" if col in reel_cols else f"{RED}❌{RESET}"
        print(f"  {icon} reels.{col}")
        if col not in reel_cols:
            errors += 1

conn2.close()

print()
if errors == 0:
    print(f"{GREEN}{BOLD}✅ Phase 15.1 migration complete — 0 errors{RESET}")
    print(f"\n   Restart the server:")
    print(f"   cd ~/reels && PYTHONPATH=. ../.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload")
else:
    print(f"{RED}{BOLD}❌ {errors} problem(s) found{RESET}")

sys.exit(0 if errors == 0 else 1)
