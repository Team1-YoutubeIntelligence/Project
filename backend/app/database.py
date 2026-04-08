import sqlite3
from Config import DATABASE_PATH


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