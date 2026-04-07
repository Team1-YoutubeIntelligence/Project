import os
import sqlite3
import logging

logger = logging.getLogger(__name__)

DATABASE_PATH = os.path.join(os.path.dirname(__file__), "databases", "yip.db")


def get_db():
    """
    Open a new SQLite connection.

    The database file is determined by Config.DATABASE_PATH, which reads the
    TESTING environment variable at import time:
        TESTING=1  ->  yip_test.db
        (unset)    ->  yip.db

    All existing callers work without any changes.
    """
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_worker_status():
    """
    Creates the system_status table if it doesn't exist.
    Initializes it with one 'IDLE' row to track the background worker.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(""" CREATE TABLE IF NOT EXISTS system_status(
                    id INTEGER PRIMARY KEY,
                    status TEXT NOT NULL,
                    last_run TEXT
                    )
                """)
        cur.execute("""INSERT OR IGNORE INTO system_status (id, status, last_run)
                    VALUES (1, 'IDLE', NULL)
        """)
        conn.commit()
    except Exception as e:
        logger.error(f"Error initializing worker status table: {e}")
    finally:
        conn.close()