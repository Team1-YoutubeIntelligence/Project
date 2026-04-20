import os
from os import getenv


YOUTUBE_API = getenv("YOUTUBE_API")
GEMINI_API = getenv("GEMINI_API_KEY")
GROQ_API = getenv("GROQ_API_KEY")
COLLECTION_LOG_FILE_NAME = "collection.log"

# Database paths
_DB_DIR       = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "databases")
_DEV_DB_PATH  = os.path.join(_DB_DIR, "yip.db")
_TEST_DB_PATH = os.path.join(_DB_DIR, "yip_test.db")

_testing = os.environ.get("TESTING", "").strip().lower() in ("1", "true", "yes")

DATABASE_PATH = _TEST_DB_PATH if _testing else _DEV_DB_PATH

# Multi-key rotation: GROQ_API_KEY_1 through GROQ_API_KEY_6
# Falls back to single GROQ_API_KEY if numbered keys aren't set
GROQ_API_KEYS = []
for i in range(1, 7):
    key = getenv(f"GROQ_API_KEY_{i}")
    if key:
        GROQ_API_KEYS.append(key)

# If no numbered keys, use the single key
if not GROQ_API_KEYS and GROQ_API:
    GROQ_API_KEYS.append(GROQ_API)

# Groq TPM (tokens per minute) limit - default 8000
# Set GROQ_TPM_LIMIT environment variable to override
_tpm_env = getenv("GROQ_TPM_LIMIT", "8000")
try:
    GROQ_TPM_LIMIT = int(_tpm_env)
except ValueError:
    GROQ_TPM_LIMIT = 8000
