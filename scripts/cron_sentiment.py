#!/usr/bin/env python3
"""
cron_sentiment.py — Automated daily comment sentiment analysis.

Designed to run as a cron job. Processes pending comments in batches,
using all available Groq API keys in rotation. Each key handles ~200
comments per day (Groq free tier: 200K tokens/day ≈ 200 comments).

With 6 keys: 6 × 200 = 1,200 comments/day automatically.

Usage:
    python3 cron_sentiment.py                  # default: 200 per key
    python3 cron_sentiment.py --per-key 300    # 300 per key
    python3 cron_sentiment.py --total 500      # 500 total regardless of keys

Cron example (run daily at 2 AM):
    0 2 * * * cd /data/apps/backend && /data/apps/backend/venv/bin/python3 scripts/cron_sentiment.py >> /data/logs/cron_sentiment.log 2>&1

Setup:
    Set environment variables in /data/apps/backend/.env:
        GROQ_API_KEY_1=gsk_...
        GROQ_API_KEY_2=gsk_...
        GROQ_API_KEY_3=gsk_...
        GROQ_API_KEY_4=gsk_...
        GROQ_API_KEY_5=gsk_...
        GROQ_API_KEY_6=gsk_...
"""

import os
import sys
import argparse
import logging
from datetime import datetime, timezone

# Ensure backend is importable
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'backend'))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Load .env if python-dotenv is available
try:
    from dotenv import load_dotenv
    env_path = os.path.join(BACKEND_DIR, '.env')
    if os.path.exists(env_path):
        load_dotenv(env_path)
except ImportError:
    pass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Daily comment sentiment analysis cron job")
    parser.add_argument('--per-key', type=int, default=200,
                        help='Comments to process per API key (default: 200)')
    parser.add_argument('--total', type=int, default=0,
                        help='Total comments to process (overrides --per-key)')
    args = parser.parse_args()

    now = datetime.now(timezone.utc).isoformat()
    logger.info(f"═══ Cron sentiment analysis started at {now} ═══")

    # Calculate batch limit
    from Config import GROQ_API_KEYS
    num_keys = len(GROQ_API_KEYS)

    if num_keys == 0:
        logger.error("No Groq API keys configured. Set GROQ_API_KEY_1 through GROQ_API_KEY_6.")
        sys.exit(1)

    if args.total > 0:
        batch_limit = args.total
    else:
        batch_limit = args.per_key * num_keys

    logger.info(f"  Keys available: {num_keys}")
    logger.info(f"  Comments per key: {args.per_key}")
    logger.info(f"  Total batch limit: {batch_limit}")

    # Check pending count
    import sqlite3
    DB_PATH = os.path.join(BACKEND_DIR, 'app', 'databases', 'yip.db')
    conn = sqlite3.connect(DB_PATH)
    pending_count = conn.execute(
        "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'pending' AND comment_text IS NOT NULL AND comment_text != ''"
    ).fetchone()[0]
    conn.close()

    logger.info(f"  Pending comments: {pending_count}")

    if pending_count == 0:
        logger.info("  No pending comments. Exiting.")
        return

    actual_limit = min(batch_limit, pending_count)
    logger.info(f"  Processing: {actual_limit} comments this run")

    # Run analysis
    from collection.services.CommentSentimentService import analyze_pending_comments, compute_video_sentiment_aggregates

    try:
        analyze_pending_comments(batch_limit=actual_limit)
        compute_video_sentiment_aggregates()
        logger.info("  ✅ Cron job completed successfully.")
    except Exception as e:
        logger.error(f"  ❌ Cron job failed: {e}")
        sys.exit(1)

    # Log remaining
    conn = sqlite3.connect(DB_PATH)
    remaining = conn.execute(
        "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'pending' AND comment_text IS NOT NULL AND comment_text != ''"
    ).fetchone()[0]
    completed = conn.execute(
        "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'completed'"
    ).fetchone()[0]
    conn.close()

    logger.info(f"  Remaining pending: {remaining}")
    logger.info(f"  Total completed: {completed}")

    if remaining > 0:
        days_remaining = remaining // batch_limit + (1 if remaining % batch_limit else 0)
        logger.info(f"  Estimated days to complete all: {days_remaining}")

    logger.info(f"═══ Cron sentiment analysis finished ═══")


if __name__ == "__main__":
    main()