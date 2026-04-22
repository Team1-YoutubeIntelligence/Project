import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import sqlite3
import logging

from Config import COLLECTION_LOG_FILE_NAME
from .job_control import raise_if_cancelled

from .services import ChannelService
from .services import VideosService
from .services import ClaimService
from .services.ClaimService import extract_claims_from_transcripts_with_no_claims as _run_claim_extraction
from .services import NarrativeService
from .services.CommentService import collect_comments_for_new_videos as _run_comment_collection
from .services.CommentService import backfill_comments as _run_comment_backfill
from .services.CommentSentimentService import analyze_pending_comments as _run_comment_sentiment
from .services.CommentSentimentService import compute_video_sentiment_aggregates as _run_sentiment_aggregates

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'app', 'databases', 'yip.db')

logging.basicConfig(
    filename=os.path.join(os.path.dirname(__file__), COLLECTION_LOG_FILE_NAME),
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
)


class Collection:


    def update_data(recent_video_fetch_limit:int) -> None:
        logging.info("Starting data update...")
        raise_if_cancelled()
        ChannelService.update_database_with_new_channels()
        raise_if_cancelled()
        VideosService.fetch_new_videos(recent_video_fetch_limit)
        raise_if_cancelled()
        _run_claim_extraction()
        raise_if_cancelled()
        NarrativeService.extract_narratives_from_transcripts_with_no_narratives()
        raise_if_cancelled()
        _run_comment_collection()
        logging.info("Data update complete.")

    def reset() -> None:
        logging.info("Resetting collection data...")
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM narrative_topics")
        cursor.execute("DELETE FROM topics")
        cursor.execute("DELETE FROM claim_narrative_map")
        cursor.execute("DELETE FROM claims")
        cursor.execute("DELETE FROM narratives")
        cursor.execute("DELETE FROM creator_summaries")
        cursor.execute("DELETE FROM video_comment_sentiment")
        cursor.execute("DELETE FROM comments")
        cursor.execute("DELETE FROM transcripts")
        cursor.execute("DELETE FROM videos")
        cursor.execute("DELETE FROM channels")
        conn.commit()
        conn.close()
        logging.info("Data reset complete.")

    def collect_claims_only() -> None:
        logging.info("Starting claims-only data collection...")
        raise_if_cancelled()
        _run_claim_extraction()
        logging.info("Claims-only data collection complete.")

    def collect_narratives_only() -> None:
        logging.info("Starting narrative-only data collection...")
        raise_if_cancelled()
        NarrativeService.extract_narratives_from_transcripts_with_no_narratives()
        logging.info("Narrative-only data collection complete.")

    def collect_comments_only() -> None:
        logging.info("Starting comments-only collection...")
        raise_if_cancelled()
        _run_comment_collection()
        logging.info("Comments-only collection complete.")

    def backfill_comments(batch_limit: int = 0) -> None:
        logging.info("Starting comment backfill...")
        raise_if_cancelled()
        _run_comment_backfill(batch_limit)
        logging.info("Comment backfill complete.")

    def analyze_comment_sentiment(batch_limit: int = 0) -> None:
        logging.info("Starting comment sentiment analysis...")
        raise_if_cancelled()
        _run_comment_sentiment()
        raise_if_cancelled()
        _run_sentiment_aggregates()
        logging.info("Comment sentiment analysis complete.")





if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python collection.py [command] [options]")
        print("Commands:")
        print("  collect [n]              - Full pipeline: channels, videos, claims, narratives, comments (default n=1)")
        print("  reset                    - Reset all collection data")
        print("  collect_claims_only      - Extract claims from unprocessed transcripts")
        print("  collect_narratives_only  - Extract narratives from unprocessed videos")
        print("  collect_comments_only    - Fetch comments for videos missing them")
        print("  backfill_comments [n]    - Backfill comments for existing videos (optional batch limit)")
        print("  analyze_comments         - Run sentiment analysis on pending comments + compute aggregates")
        sys.exit(1)

    command = sys.argv[1]

    if command == "collect":
        limit = 1  # Default value
        if len(sys.argv) > 2:
            try:
                limit = int(sys.argv[2])
            except ValueError:
                print(f"Invalid number '{sys.argv[2]}'. Using default limit of {limit}.")
        Collection.update_data(recent_video_fetch_limit=limit)

    elif command == "reset":
        Collection.reset()

    elif command == "collect_claims_only":
        Collection.collect_claims_only()

    elif command == "collect_narratives_only":
        Collection.collect_narratives_only()

    elif command == "collect_comments_only":
        Collection.collect_comments_only()

    elif command == "backfill_comments":
        batch_limit = 0
        if len(sys.argv) > 2:
            try:
                batch_limit = int(sys.argv[2])
            except ValueError:
                print(f"Invalid number '{sys.argv[2]}'. Processing all.")
        Collection.backfill_comments(batch_limit)

    elif command == "analyze_comments":
        batch_limit = 0
        if len(sys.argv) > 2:
            try:
                batch_limit = int(sys.argv[2])
            except ValueError:
                print(f"Invalid number '{sys.argv[2]}'. Processing all pending.")
        Collection.analyze_comment_sentiment(batch_limit)

    else:
        print(f"Unknown command: '{command}'")
        sys.exit(1)