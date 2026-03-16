"""
Migration: Add comments tables and are_comments_scraped column.

Run from backend/ directory:
    python -u -m app.databases.migrate_add_comments

Safe to run multiple times — all statements use IF NOT EXISTS / IF NOT EXISTS patterns.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'yip.db')


def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("Running migration: add comments tables...")

    # Add are_comments_scraped to videos if it doesn't exist
    try:
        cursor.execute("ALTER TABLE videos ADD COLUMN are_comments_scraped BOOLEAN DEFAULT 0")
        print("  Added are_comments_scraped to videos table.")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print("  are_comments_scraped column already exists, skipping.")
        else:
            raise

    # Create comments table
    cursor.execute("""
                   CREATE TABLE IF NOT EXISTS comments (
                                                           id INTEGER PRIMARY KEY AUTOINCREMENT,
                                                           comment_id TEXT UNIQUE NOT NULL,
                                                           video_id TEXT NOT NULL,
                                                           author_name TEXT,
                                                           comment_text TEXT NOT NULL,
                                                           like_count INTEGER DEFAULT 0,
                                                           published_at TEXT,
                                                           scraped_at TEXT,
                                                           sort_rank INTEGER DEFAULT 0,
                                                           platform TEXT DEFAULT 'youtube',
                                                           sentiment_status TEXT DEFAULT 'pending',
                                                           sentiment_score REAL,
                                                           sentiment_label TEXT,
                                                           toxicity_score REAL,
                                                           brand_safety_flag BOOLEAN DEFAULT 0,
                                                           emotional_intensity REAL,
                                                           FOREIGN KEY (video_id) REFERENCES videos(video_id)
                       )
                   """)
    print("  Created comments table.")

    # Create video_comment_sentiment table
    cursor.execute("""
                   CREATE TABLE IF NOT EXISTS video_comment_sentiment (
                                                                          video_id TEXT PRIMARY KEY,
                                                                          total_comments INTEGER DEFAULT 0,
                                                                          analyzed_comments INTEGER DEFAULT 0,
                                                                          avg_sentiment REAL DEFAULT 0.0,
                                                                          avg_toxicity REAL DEFAULT 0.0,
                                                                          avg_emotional_intensity REAL DEFAULT 0.0,
                                                                          positive_pct REAL DEFAULT 0.0,
                                                                          negative_pct REAL DEFAULT 0.0,
                                                                          neutral_pct REAL DEFAULT 0.0,
                                                                          mixed_pct REAL DEFAULT 0.0,
                                                                          brand_safety_flags INTEGER DEFAULT 0,
                                                                          computed_at TEXT,
                                                                          FOREIGN KEY (video_id) REFERENCES videos(video_id)
                       )
                   """)
    print("  Created video_comment_sentiment table.")

    # Create indexes for query performance
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_comments_video_id ON comments(video_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_comments_sentiment_status ON comments(sentiment_status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_comments_brand_safety ON comments(brand_safety_flag)")
    print("  Created indexes.")

    conn.commit()
    conn.close()
    print("Migration complete.")


if __name__ == "__main__":
    migrate()
