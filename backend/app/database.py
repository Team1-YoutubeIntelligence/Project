import os
import sqlite3

DATABASE_PATH = os.path.join(os.path.dirname(__file__), "databases", "yip.db")


def get_db():
    """Open a new database connection with row factory enabled."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn