# -*- coding: utf-8 -*-
"""
backend/app/databases/init_test_db.py
--------------------------------------
Creates a clean yip_test.db for automated testing.

This script is intentionally self-contained — it imports nothing from the
app package. That means app/__init__.py, Config.py, and all singletons are
never touched, so this works even when the full Flask environment isn't set up.

Usage
-----
Via invoke (recommended, run from project root):
    invoke init-test-db

As a plain script (run from project root):
    python backend/app/databases/init_test_db.py

From a pytest fixture:
    from app.databases.init_test_db import init_test_db
    init_test_db()
"""

import os
import sqlite3
import sys

# ---------------------------------------------------------------------------
# Paths — derived from this file's location, no imports required
# ---------------------------------------------------------------------------
_THIS_DIR    = os.path.dirname(os.path.abspath(__file__))
TEST_DB_PATH = os.path.join(_THIS_DIR, "yip_test.db")
SCHEMA_PATH  = os.path.join(_THIS_DIR, "schema.sql")


# ---------------------------------------------------------------------------
# Step 1 — drop
# ---------------------------------------------------------------------------
def _drop_existing(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)
        print(f"  [drop]    Removed existing {os.path.basename(path)}")
    else:
        print(f"  [drop]    No existing test DB found — skipping")


# ---------------------------------------------------------------------------
# Step 2 — apply schema.sql
# ---------------------------------------------------------------------------
def _apply_schema(conn: sqlite3.Connection) -> None:
    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(
            f"schema.sql not found at {SCHEMA_PATH}\n"
            "Make sure you run this via 'invoke init-test-db' from the project root."
        )
    with open(SCHEMA_PATH, "r", encoding="utf-8") as fh:
        conn.executescript(fh.read())
    conn.commit()
    print(f"  [schema]  Applied schema.sql")


# ---------------------------------------------------------------------------
# Step 3 — migrations
#
# DDL is inlined here instead of importing migrate_add_comments.py.
# Importing that module would trigger app/__init__.py via the package system.
# When a new migration is added to the project, copy its DDL into a new
# function here and call it from _run_migrations().
# ---------------------------------------------------------------------------
def _migration_add_comments(cursor: sqlite3.Cursor) -> None:
    """Mirror of migrate_add_comments.py — safe to run on a fresh DB."""

    # are_comments_scraped is already in schema.sql; ALTER TABLE is harmless
    # if it already exists and keeps this in sync if schema.sql is ever reset.
    try:
        cursor.execute(
            "ALTER TABLE videos ADD COLUMN are_comments_scraped BOOLEAN DEFAULT 0"
        )
        print("  [migrate] Added are_comments_scraped column")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print("  [migrate] are_comments_scraped already exists — skipped")
        else:
            raise

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            comment_id          TEXT    UNIQUE NOT NULL,
            video_id            TEXT    NOT NULL,
            author_name         TEXT,
            comment_text        TEXT    NOT NULL,
            like_count          INTEGER DEFAULT 0,
            published_at        TEXT,
            scraped_at          TEXT,
            sort_rank           INTEGER DEFAULT 0,
            platform            TEXT    DEFAULT 'youtube',
            sentiment_status    TEXT    DEFAULT 'pending',
            sentiment_score     REAL,
            sentiment_label     TEXT,
            toxicity_score      REAL,
            brand_safety_flag   BOOLEAN DEFAULT 0,
            emotional_intensity REAL,
            FOREIGN KEY (video_id) REFERENCES videos(video_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS video_comment_sentiment (
            video_id                TEXT PRIMARY KEY,
            total_comments          INTEGER DEFAULT 0,
            analyzed_comments       INTEGER DEFAULT 0,
            avg_sentiment           REAL    DEFAULT 0.0,
            avg_toxicity            REAL    DEFAULT 0.0,
            avg_emotional_intensity REAL    DEFAULT 0.0,
            positive_pct            REAL    DEFAULT 0.0,
            negative_pct            REAL    DEFAULT 0.0,
            neutral_pct             REAL    DEFAULT 0.0,
            mixed_pct               REAL    DEFAULT 0.0,
            brand_safety_flags      INTEGER DEFAULT 0,
            computed_at             TEXT,
            FOREIGN KEY (video_id) REFERENCES videos(video_id)
        )
    """)

    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_comments_video_id "
        "ON comments(video_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_comments_sentiment_status "
        "ON comments(sentiment_status)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_comments_brand_safety "
        "ON comments(brand_safety_flag)"
    )
    print("  [migrate] migrate_add_comments — done")


def _run_migrations(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()
    _migration_add_comments(cursor)
    # Add future migration calls here, e.g.:
    #   _migration_add_xyz(cursor)
    conn.commit()


# ---------------------------------------------------------------------------
# Step 4 — seed data
#
# Minimal, deterministic rows — enough for every route and service to have
# something to query without hitting any external API.
#
# ID naming convention: <table_prefix>_test_<NNN>
# This makes assertions readable: assert row["video_id"] == "vid_test_001"
#
# State coverage:
#   vid_test_001 — claims + narratives extracted       (happy path)
#   vid_test_002 — transcript present, no claims yet   (unprocessed path)
#   vid_test_003 — comments scraped                    (comment pipeline)
# ---------------------------------------------------------------------------
def _seed(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    # channels
    cur.executemany(
        """
        INSERT INTO channels
            (channel_id, name, description, profile_picture_url,
             subscriber_count, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "chan_test_001", "Test Channel Alpha",
                "Primary test channel.",
                "https://example.com/alpha.jpg",
                1_500_000, "2020-01-01T00:00:00Z",
            ),
            (
                "chan_test_002", "Test Channel Beta",
                "Zero-subscriber edge case.",
                "https://example.com/beta.jpg",
                0, "2021-06-15T00:00:00Z",
            ),
        ],
    )

    # videos
    cur.executemany(
        """
        INSERT INTO videos
            (video_id, channel_id, title, description, published_at,
             view_count, like_count, comment_count, are_comments_scraped)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "vid_test_001", "chan_test_001",
                "Test Video One - Claims Present",
                "Transcript fully processed.",
                "2024-01-10T12:00:00Z", 250_000, 8_000, 300, 0,
            ),
            (
                "vid_test_002", "chan_test_001",
                "Test Video Two - No Claims Yet",
                "Transcript not yet processed.",
                "2024-02-20T09:30:00Z", 50_000, 1_200, 60, 0,
            ),
            (
                "vid_test_003", "chan_test_002",
                "Test Video Three - Comments Scraped",
                "Has comments in the DB.",
                "2024-03-05T18:00:00Z", 10_000, 500, 20, 1,
            ),
        ],
    )

    # transcripts
    cur.executemany(
        """
        INSERT INTO transcripts
            (video_id, transcript_text, text_chunk, chunk_index,
             are_claims_extracted, are_narratives_extracted)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            ("vid_test_001",
             "Sample transcript for video one with extractable claims.",
             None, 0, 1, 1),
            ("vid_test_002",
             "Sample transcript for video two - claims not yet extracted.",
             None, 0, 0, 0),
            ("vid_test_003",
             "Short transcript for video three.",
             None, 0, 1, 0),
        ],
    )

    # claims — vid_test_001 only (are_claims_extracted = 1)
    cur.executemany(
        "INSERT INTO claims (video_id, claim_text, sentiment, toxicity) "
        "VALUES (?, ?, ?, ?)",
        [
            ("vid_test_001",
             "Brand X has the highest customer satisfaction.", 0.8, 0.0),
            ("vid_test_001",
             "This product causes serious health problems.", -0.9, 0.85),
            ("vid_test_001",
             "The company was founded in 1995.", 0.0, 0.0),
        ],
    )

    # narrative + claim_narrative_map
    cur.execute(
        "INSERT INTO narratives (narrative_label, description, claims_involved) "
        "VALUES (?, ?, ?)",
        ("Brand Reputation", "Claims relating to brand image.", 2),
    )
    narrative_id = cur.lastrowid
    cur.executemany(
        "INSERT INTO claim_narrative_map (claim_id, narrative_id) VALUES (?, ?)",
        [(1, narrative_id), (2, narrative_id)],
    )

    # comments — vid_test_003 only (are_comments_scraped = 1)
    cur.executemany(
        """
        INSERT INTO comments
            (comment_id, video_id, author_name, comment_text, like_count,
             published_at, scraped_at, sort_rank, platform,
             sentiment_status, sentiment_score, sentiment_label,
             toxicity_score, brand_safety_flag, emotional_intensity)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "comment_test_001", "vid_test_003", "TestUser1",
                "Great video, really informative!", 42,
                "2024-03-06T10:00:00Z", "2024-03-06T11:00:00Z",
                1, "youtube", "analyzed", 0.9, "positive", 0.05, 0, 0.3,
            ),
            (
                "comment_test_002", "vid_test_003", "TestUser2",
                "This is completely wrong and misleading.", 5,
                "2024-03-06T12:00:00Z", "2024-03-06T13:00:00Z",
                2, "youtube", "analyzed", -0.7, "negative", 0.65, 1, 0.8,
            ),
            (
                "comment_test_003", "vid_test_003", "TestUser3",
                "Pending comment - not yet analysed.", 0,
                "2024-03-07T08:00:00Z", "2024-03-07T09:00:00Z",
                3, "youtube", "pending", None, None, None, 0, None,
            ),
        ],
    )

    # video_comment_sentiment aggregate for vid_test_003
    cur.execute(
        """
        INSERT INTO video_comment_sentiment
            (video_id, total_comments, analyzed_comments,
             avg_sentiment, avg_toxicity, avg_emotional_intensity,
             positive_pct, negative_pct, neutral_pct, mixed_pct,
             brand_safety_flags, computed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """,
        ("vid_test_003", 3, 2, 0.1, 0.35, 0.55, 50.0, 50.0, 0.0, 0.0, 1),
    )

    conn.commit()
    print(
        "  [seed]    2 channels | 3 videos | 3 transcripts | "
        "3 claims | 1 narrative | 3 comments | 1 sentiment aggregate"
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def init_test_db(db_path: str = TEST_DB_PATH) -> str:
    """
    Drop, recreate, and seed the test database.

    Returns the absolute path to the freshly-created file so callers
    (pytest fixtures, CI scripts) can use it directly.
    """
    print(f"\nInitialising test database: {db_path}")

    _drop_existing(db_path)

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        _apply_schema(conn)
        _run_migrations(conn)
        _seed(conn)
    except Exception:
        conn.close()
        if os.path.exists(db_path):
            os.remove(db_path)   # never leave a half-built file
        raise

    conn.close()
    print(f"  [done]    {db_path}\n")
    return db_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Optional: pass a custom path as the first argument
    #   python backend/app/databases/init_test_db.py /tmp/custom.db
    target = sys.argv[1] if len(sys.argv) > 1 else TEST_DB_PATH
    init_test_db(target)