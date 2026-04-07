import os
import sys
import sqlite3
import logging
from datetime import datetime
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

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
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("CollectionPipeline")

class Collection:
    @staticmethod
    def _set_worker_status(status: str) -> None:
        """updates the database so the admin UI knows if the worker is busy."""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursos()
            now = datetime.utcnow().isoformat()
            cursor.execute(
                "UPDATE system_status SET status = ?, last_run = ? WHERE id = 1",
                (status, now)
            )
            conn.commit()
        except sqlite3.OperationalError:
            pass
        except Exception as e:
            logger.error(f"Failed to update worker status to {status}: {e}")
        finally:
            if 'conn' in locals():
                conn.close()

    @staticmethod
    def update_data(recent_video_fetch_limit:int = 1) -> None:
        logger.info("Starting automated data update pipeline...")
        Collection._set_worker_status("ACTIVE")

        try:
            try:
                logger.info("Updating channels...")
                ChannelService.update_database_with_new_channels()
                logger.info(f"Fetching new videos (limit: {recent_video_fetch_limit})...")
                VideosService.fetch_new_videos(recent_video_fetch_limit)
            except Exception as e:
                logger.error(f"Error fetching channels/videos: {e}", exc_info=True)
            
            try:
                logger.info("Extracting claims...")
                _run_claim_extraction()
                logger.info("Extracting nairratives...")
                NarrativeService.extract_narratives_from_transcripts_with_no_narratives()
            except Exception as e:
                logger.error(f"Error Extracting claims/nairratives: {e}", exc_info=True)
            
            try:
                logger.info("Collecting comments...")
                _run_comment_collection()
            except Exception as e:
                logger.error(f"Error Collecting comments: {e}", exc_info=True)
            
            logger.info("Data update pipeline complete.")

        except Exception as e:
            logger.critical(f"Critical failure in update pipeline: {e}", exc_info=True)
        finally:
            Collection._set_worker_status("IDLE")
    
    @staticmethod
    def reset() -> None:
        logger.warning("resetting all collection data...")
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM channels")
            cursor.execute("DELETE FROM videos")
            cursor.execute("DELETE FROM transcripts")
            cursor.execute("DELETE FROM claims")
            cursor.execute("DELETE FROM narratives")
            cursor.execute("DELETE FROM comments")
            cursor.execute("DELETE FROM video_comment_sentiment")
            conn.commit()
            conn.close()
            logger.info("data reset complete.")
        except Exception as e:
            logger.error(f"Error resetting data: {e}", exc_info=True)

    @staticmethod
    def collect_claims_only() -> None:
        logger.info("starting claims-only data collection...")
        try:    
            _run_claim_extraction()
            logger.info("Claims-only data collection complete.")
        except Exception as e:
            logger.error(f"Error extracting claims: {e}", exc_info=True)

    @staticmethod
    def collect_narratives_only() -> None:
        logger.info("starting narrative-only data collection...")
        try:    
            NarrativeService.extract_narratives_from_transcripts_with_no_narratives()
            logger.info("narrative-only data collection complete.")
        except Exception as e:
            logger.error(f"Error extracting narratives: {e}", exc_info=True)

    @staticmethod
    def collect_comments_only() -> None:
        logger.info("starting comment-only collection...")
        try:    
            _run_comment_collection()
            logger.info("comment-only data collection complete.")
        except Exception as e:
            logger.error(f"Error extracting comments: {e}", exc_info=True)

    @staticmethod
    def backfill_comments(batch_limit: int = 0) -> None:
        logger.info(f"starting comment backfill (batch_limits: {batch_limit})...")
        try:    
            _run_comment_backfill(batch_limit)
            logger.info("comment backfill complete.")
        except Exception as e:
            logger.error(f"Error backfilling comments: {e}", exc_info=True)

    @staticmethod
    def analyze_comment_sentiment(batch_limit: int = 0) -> None:
        logger.info(f"starting comment sentiment analysis (batch_limits: {batch_limit})...")
        try:    
            _run_comment_sentiment(batch_limit)
            _run_sentiment_aggregates()
            logger.info("comment sentiment analysis complete.")
        except Exception as e:
            logger.error(f"Error analyzing comment sentiment: {e}", exc_info=True)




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