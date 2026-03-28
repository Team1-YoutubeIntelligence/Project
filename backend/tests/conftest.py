import os
import sys
import pytest

# Put backend/ on the path so 'app' is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ))

# Must happen before any app import
os.environ["TESTING"] = "1"

from app.databases.init_test_db import init_test_db, TEST_DB_PATH

@pytest.fixture(scope="session", autouse=True)
def test_database():
    """Runs once per session — gives every test a clean seeded DB."""
    init_test_db(TEST_DB_PATH)

@pytest.fixture()
def db():
    """Per-test DB connection that rolls back after each test."""
    from app.database import get_db
    conn = get_db()
    conn.execute("BEGIN")
    yield conn
    conn.rollback()
    conn.close()

@pytest.fixture()
def client():
    """Flask test client wired to yip_test.db."""
    from app.app import create_app
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c