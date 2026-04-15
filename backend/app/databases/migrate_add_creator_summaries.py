"""
Migration: Add creator_summaries table for cached AI-generated creator overviews.

Usage:
    cd backend
    python -m app.databases.migrate_add_creator_summaries

The table stores one cached summary per channel. It tracks the narrative count
at generation time so the system knows when to regenerate (threshold-based
staleness: regenerate when narrative_count has grown by >= REGEN_THRESHOLD).
"""

import sqlite3
import os
import sys

BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)

from Config import DATABASE_PATH

MIGRATION_SQL = """
CREATE TABLE IF NOT EXISTS creator_summaries (
    channel_id          TEXT PRIMARY KEY,
    summary_text        TEXT NOT NULL,
    themes              TEXT,                              -- JSON array of top 3 theme strings
    narrative_ids       TEXT,                              -- JSON array of narrative IDs used as sources
    narrative_count_at  INTEGER NOT NULL DEFAULT 0,        -- narrative count when summary was generated
    last_updated        TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (channel_id) REFERENCES channels(channel_id) ON DELETE CASCADE
);
"""


def migrate():
    conn = sqlite3.connect(DATABASE_PATH)
    try:
        conn.executescript(MIGRATION_SQL)
        conn.commit()
        print(f"[OK] creator_summaries table ensured in {DATABASE_PATH}")
    finally:
        conn.close()


if __name__ == "__main__":
    migrate()