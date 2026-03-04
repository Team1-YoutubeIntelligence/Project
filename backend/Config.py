from os import getenv
from dotenv import load_dotenv

load_dotenv()


YOUTUBE_API = getenv("YOUTUBE_API")
GEMINI_API = getenv("GEMINI_API")