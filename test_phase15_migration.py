#!/usr/bin/env python3
"""
Simple test to verify Phase 15 database migration was successful.
"""

import sqlite3
from pathlib import Path

def test_migration():
    # Connect to the database
    db_path = Path("backend/reels.db")
    if not db_path.exists():
        print("❌ Database not found")
        return False

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Check if investigation tables exist
    required_tables = [
        "investigations", "investigation_topics", "investigation_keywords",
        "related_entities", "investigation_platforms", "investigation_sources",
        "investigation_findings", "timeline_events", "evidence_packages"
    ]

    print("🔍 Checking investigation tables...")
    all_tables_exist = True
    for table in required_tables:
        cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
        exists = cursor.fetchone() is not None
        if exists:
            print(f"  ✅ {table}")
        else:
            print(f"  ❌ {table} (missing)")
            all_tables_exist = False

    # Check statements table columns
    print("\n🔍 Checking statements table columns...")
    cursor.execute("PRAGMA table_info(statements)")
    columns = {row[1] for row in cursor.fetchall()}

    investigation_columns = [
        'investigation_id', 'source_platform', 'source_channel',
        'source_trust_score', 'acquisition_method', 'acquisition_timestamp',
        'automated_tags', 'is_approved_for_findings'
    ]

    all_columns_exist = True
    for col in investigation_columns:
        if col in columns:
            print(f"  ✅ {col}")
        else:
            print(f"  ❌ {col} (missing)")
            all_columns_exist = False

    # Check reels table
    print("\n🔍 Checking reels table...")
    cursor.execute("PRAGMA table_info(reels)")
    reel_columns = {row[1] for row in cursor.fetchall()}
    if 'investigation_id' in reel_columns:
        print(f"  ✅ investigation_id")
    else:
        print(f"  ❌ investigation_id (missing)")

    conn.close()

    success = all_tables_exist and all_columns_exist
    print(f"\n{'🎉 SUCCESS' if success else '❌ FAILED'}: Phase 15 migration {'completed' if success else 'incomplete'}")
    return success

if __name__ == "__main__":
    test_migration()