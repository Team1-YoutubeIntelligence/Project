import os
from os import getenv

YOUTUBE_API = getenv("YOUTUBE_API")
GEMINI_API  = getenv("GEMINI_API_KEY")
GROQ_API    = getenv("GROQ_API_KEY")

# ---------------------------------------------------------------------------
# Database paths
# ---------------------------------------------------------------------------
_DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "databases")

_DEV_DB_PATH  = os.path.join(_DB_DIR, "yip.db")
_TEST_DB_PATH = os.path.join(_DB_DIR, "yip_test.db")

# Set TESTING=1 (or true/yes) in the environment to point the whole app at
# yip_test.db.  Every other invocation uses yip.db — no code changes needed.
_testing = os.environ.get("TESTING", "").strip().lower() in ("1", "true", "yes")

DATABASE_PATH = _TEST_DB_PATH if _testing else _DEV_DB_PATH