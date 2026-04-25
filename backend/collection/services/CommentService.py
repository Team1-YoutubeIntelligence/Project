"""
CommentService — YouTube comment ingestion service.

Runs alongside the existing collection pipeline. Fetches the top 50 comments
for each video via the YouTube Data API v3. Supports:
  - New video ingestion (called after VideosService fetches videos)
  - Backfill for all existing videos missing comments
  - Resumable, idempotent execution
  - Rate-limited with exponential backoff
  - Batch progress tracking via `are_comments_scraped` on the videos table
"""

import sqlite3
import os
import time
import logging
import json
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from Config import YOUTUBE_API
from app.api.MetadataGetter import MetadataGetter
from collection.job_control import raise_if_cancelled, sleep_with_cancel

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

# ---------------------------------------------------------------------------
# Rate limiting configuration
# ---------------------------------------------------------------------------
COMMENTS_PER_VIDEO = 25  # reduce to 25 to stay well within quota limits, especially for backfills
MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 2.0
REQUEST_DELAY_SECONDS = 0.5  # minimum delay between API calls
MAX_CONCURRENT_WORKERS = 3
BATCH_SIZE = 10  # number of videos to process before logging progress


class CommentService:
    """Fetches and stores YouTube comments for videos in the database."""

    def __init__(self):
        if not YOUTUBE_API:
            raise ValueError("YOUTUBE_API environment variable is required.")
        self.metadata_getter = MetadataGetter(YOUTUBE_API)
        self._request_count = 0
        self._start_time = time.time()

    # -------------------------------------------------------------------
    # Rate limiting & retry
    # -------------------------------------------------------------------

    def _rate_limit_delay(self):
        """Enforce minimum delay between API requests."""
        sleep_with_cancel(REQUEST_DELAY_SECONDS)
        self._request_count += 1
        # Every 50 requests, add an extra pause to stay safe
        if self._request_count % 50 == 0:
            elapsed = time.time() - self._start_time
            logger.info(f"  Rate limiter: {self._request_count} API calls in {elapsed:.1f}s")
            sleep_with_cancel(2.0)

    def _fetch_with_retry(self, video_id: str) -> list[dict]:
        """Fetch comments with exponential backoff retry."""
        for attempt in range(MAX_RETRIES):
            raise_if_cancelled()
            try:
                self._rate_limit_delay()
                comments = self.metadata_getter.get_video_comments(
                    video_id, max_comments=COMMENTS_PER_VIDEO
                )
                return comments
            except Exception as e:
                error_str = str(e)
                # Don't retry on "comments disabled" or "not found"
                if "commentsDisabled" in error_str or "videoNotFound" in error_str:
                    logger.info(f"  Comments unavailable for {video_id}: {error_str}")
                    return []
                # Rate limit error — back off harder
                if "quotaExceeded" in error_str or "rateLimitExceeded" in error_str:
                    wait = BASE_BACKOFF_SECONDS * (4 ** attempt)
                    logger.warning(f"  Rate limited on {video_id}, waiting {wait:.0f}s (attempt {attempt + 1}/{MAX_RETRIES})")
                    sleep_with_cancel(wait)
                    continue
                # Other errors — standard exponential backoff
                wait = BASE_BACKOFF_SECONDS * (2 ** attempt)
                logger.warning(f"  Error fetching comments for {video_id}: {e} — retrying in {wait:.1f}s (attempt {attempt + 1}/{MAX_RETRIES})")
                sleep_with_cancel(wait)

        logger.error(f"  Failed to fetch comments for {video_id} after {MAX_RETRIES} attempts.")
        return []

    # -------------------------------------------------------------------
    # Database operations
    # -------------------------------------------------------------------

    @staticmethod
    def _insert_comments(conn: sqlite3.Connection, video_id: str, comments: list[dict]) -> int:
        """
        Insert comments for a video. Uses INSERT OR IGNORE for idempotency.
        Returns the number of new comments inserted.
        """
        cursor = conn.cursor()
        inserted = 0
        now = datetime.now(timezone.utc).isoformat()

        for rank, comment in enumerate(comments, start=1):
            # Build a deterministic comment_id from video + author + timestamp
            comment_id = f"{video_id}_{comment.get('published_at', '')}_{rank}"

            try:
                cursor.execute("""
                               INSERT OR IGNORE INTO comments
                    (comment_id, video_id, author_name, comment_text, like_count,
                     published_at, scraped_at, sort_rank, platform, sentiment_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'youtube', 'pending')
                               """, (
                                   comment_id,
                                   video_id,
                                   comment.get("author", ""),
                                   comment.get("text", ""),
                                   comment.get("like_count", 0),
                                   comment.get("published_at", ""),
                                   now,
                                   rank,
                               ))
                if cursor.rowcount > 0:
                    inserted += 1
            except sqlite3.IntegrityError:
                pass  # duplicate — idempotent

        return inserted

    @staticmethod
    def _mark_video_comments_scraped(conn: sqlite3.Connection, video_id: str):
        """Mark a video as having its comments scraped."""
        conn.execute(
            "UPDATE videos SET are_comments_scraped = 1 WHERE video_id = ?",
            (video_id,)
        )

    @staticmethod
    def _get_videos_without_comments(conn: sqlite3.Connection, limit: int = 0) -> list[tuple]:
        """Get video_ids that haven't had comments scraped yet."""
        query = """
                SELECT video_id, title FROM videos
                WHERE are_comments_scraped = 0 OR are_comments_scraped IS NULL
                ORDER BY published_at DESC \
                """
        if limit > 0:
            query += f" LIMIT {limit}"
        return conn.execute(query).fetchall()

    # -------------------------------------------------------------------
    # Single video processing
    # -------------------------------------------------------------------

    def _process_video(self, video_id: str, video_title: str = "") -> bool:
        """
        Fetch and store comments for a single video.
        Returns True on success, False on failure.
        """
        title_display = video_title[:50] if video_title else video_id
        logger.info(f"Processing video: '{title_display}' ({video_id})")
        raise_if_cancelled()
        
        comments = self._fetch_with_retry(video_id)
        if not comments:
            # If fetch returns empty, it could be due to disabled comments or repeated failures.
            # Mark as scraped to avoid retrying indefinitely.
            logger.warning(f"No comments fetched for {video_id}. Marking as scraped.")
            conn = sqlite3.connect(DB_PATH)
            try:
                self._mark_video_comments_scraped(conn, video_id)
                conn.commit()
            except sqlite3.Error as e:
                logger.error(f"DB error while marking {video_id} as scraped: {e}", exc_info=True)
                conn.rollback()
            finally:
                conn.close()
            return False # Indicate that no comments were added.

        conn = sqlite3.connect(DB_PATH)
        try:
            inserted = self._insert_comments(conn, video_id, comments)
            self._mark_video_comments_scraped(conn, video_id)
            conn.commit()

            logger.info(f"Successfully stored {inserted} new comments for '{title_display}' from {len(comments)} fetched.")
            return True
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Database error processing comments for {video_id}: {e}", exc_info=True)
            return False
        finally:
            conn.close()

    # -------------------------------------------------------------------
    # Public methods
    # -------------------------------------------------------------------

    def collect_comments_for_new_videos(self) -> None:
        """
        Fetch comments for all videos that don't have comments yet.
        Called after VideosService.fetch_new_videos() in the pipeline.
        """
        logger.info("Starting comment collection for new videos.")
        try:
            conn = sqlite3.connect(DB_PATH)
            videos = self._get_videos_without_comments(conn)
            conn.close()
        except sqlite3.Error as e:
            logger.error(f"Failed to get videos needing comments: {e}", exc_info=True)
            return

        if not videos:
            logger.info("No new videos require comment collection.")
            return

        total_videos = len(videos)
        logger.info(f"Found {total_videos} videos to process for comments.")
        
        success_count = 0
        for i, (video_id, title) in enumerate(videos):
            raise_if_cancelled()
            if i > 0 and i % BATCH_SIZE == 0:
                logger.info(f"Progress: {i}/{total_videos} videos processed ({success_count} successful).")

            if self._process_video(video_id, title):
                success_count += 1
        
        logger.info(f"Comment collection finished. Successfully processed {success_count}/{total_videos} videos.")

    def backfill_comments(self, batch_limit: int = 0) -> None:
        logger.info(f"Starting comment backfill process with batch limit: {'None' if batch_limit == 0 else batch_limit}.")
        try:
            conn = sqlite3.connect(DB_PATH)
            videos = self._get_videos_without_comments(conn, limit=batch_limit)
            conn.close()
        except sqlite3.Error as e:
            logger.error(f"Failed to get videos for backfill: {e}", exc_info=True)
            return

        if not videos:
            logger.info("No videos found that need comment backfill.")
            return

        total = len(videos)
        logger.info(f"Found {total} videos to backfill comments for.")

        success_count = 0
        for i, (video_id, title) in enumerate(videos):
            raise_if_cancelled()
            if i > 0 and i % BATCH_SIZE == 0:
                logger.info(f"Backfill Progress: {i}/{total} videos processed ({success_count} successful).")

            if self._process_video(video_id, title):
                success_count += 1

        logger.info(f"Comment backfill finished. Successfully processed {success_count}/{total} videos.")
        print(f"Backfill complete: {success_count}/{total} videos processed.")

    def refresh_comments(self, video_id: str) -> None:
        """
        Force re-fetch comments for a specific video, even if already scraped.
        Useful for refreshing stale data.
        """
        conn = sqlite3.connect(DB_PATH)
        # Reset the flag so it gets processed
        conn.execute("UPDATE videos SET are_comments_scraped = 0 WHERE video_id = ?", (video_id,))
        # Delete existing comments for clean re-fetch
        conn.execute("DELETE FROM comments WHERE video_id = ?", (video_id,))
        conn.commit()
        conn.close()

        print(f"Refreshing comments for {video_id}...")
        self._process_video(video_id)

    def get_stats(self) -> dict:
        """Return comment collection statistics."""
        conn = sqlite3.connect(DB_PATH)
        try:
            total_videos = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
            scraped = conn.execute(
                "SELECT COUNT(*) FROM videos WHERE are_comments_scraped = 1"
            ).fetchone()[0]
            total_comments = conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0]
            pending_sentiment = conn.execute(
                "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'pending'"
            ).fetchone()[0]
            return {
                "total_videos": total_videos,
                "videos_with_comments": scraped,
                "videos_without_comments": total_videos - scraped,
                "total_comments": total_comments,
                "pending_sentiment_analysis": pending_sentiment,
            }
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# Module-level convenience functions (for Collection.py integration)
# ---------------------------------------------------------------------------

def collect_comments_for_new_videos() -> None:
    service = CommentService()
    service.collect_comments_for_new_videos()


def backfill_comments(batch_limit: int = 0) -> None:
    service = CommentService()
    service.backfill_comments(batch_limit)


def refresh_comments(video_id: str) -> None:
    service = CommentService()
    service.refresh_comments(video_id)
