from os import getenv


YOUTUBE_API = getenv("YOUTUBE_API")
GEMINI_API = getenv("GEMINI_API_KEY")
GROQ_API = getenv("GROQ_API_KEY")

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
