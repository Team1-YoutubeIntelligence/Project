import sqlite3
import os
import logging
import re

from Config import YOUTUBE_API
from app.api.MetadataGetter import MetadataGetter
from app.api.TranscriptGetter import TranscriptGetter
from collection.job_control import raise_if_cancelled

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')
logger = logging.getLogger(__name__)

# Maximum video duration in seconds (1 hour = 3600 seconds)
MAX_VIDEO_DURATION_SECONDS = 3600


def parse_iso8601_duration(duration_str: str) -> int:
    """
    Parse ISO 8601 duration string (e.g., PT1H5M20S) to total seconds.
    Returns 0 if parsing fails.
    """
    if not duration_str:
        return 0
    
    # Match hours, minutes, seconds from ISO 8601 duration
    # Format: PT[nH][nM][nS] where n is a number
    pattern = r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?'
    match = re.match(pattern, duration_str)
    
    if not match:
        return 0
    
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    
    return hours * 3600 + minutes * 60 + seconds

class VideosService:

    @staticmethod
    def _video_exists(cursor: sqlite3.Cursor, video_id: str) -> bool:
        cursor.execute("SELECT 1 FROM videos WHERE video_id = ?", (video_id,))
        return cursor.fetchone() is not None

    @staticmethod
    def _insert_video(cursor: sqlite3.Cursor, video: dict) -> None:
        cursor.execute("""
            INSERT INTO videos (video_id, channel_id, title, description, published_at, view_count, comment_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            video["video_id"],
            video["channel_id"],
            video.get("title", ""),
            video.get("description", ""),
            video.get("published_at", ""),
            video.get("view_count", 0),
            video.get("comment_count", 0),
        ))

    @staticmethod
    def _insert_transcript(cursor: sqlite3.Cursor, video_id: str, transcript_text: str) -> None:
        cursor.execute("""
            INSERT INTO transcripts (video_id, transcript_text)
            VALUES (?, ?)
        """, (video_id, transcript_text))

    @staticmethod
    def insert_video_with_transcript(video: dict) -> bool:
        """
        Atomically insert a video row and its transcript row in a single transaction.
        If the transcript cannot be fetched or either insert fails, nothing is written.
        Returns True on success, False if skipped or failed.
        """
        video_id = video.get("video_id")
        logger.debug(f"Attempting to insert video with transcript: {video_id}")
        raise_if_cancelled()

        try:
            transcript_text = TranscriptGetter().get_transcript_text_only(video_id)
            if not transcript_text:
                logger.info(f"Skipping video {video_id}: No transcript available.")
                return False
        except Exception as e:
            logger.error(f"Error fetching transcript for {video_id}: {e}", exc_info=True)
            return False

        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            logger.debug(f"Starting transaction for video {video_id}.")
            VideosService._insert_video(cursor, video)
            VideosService._insert_transcript(cursor, video_id, transcript_text)
            conn.commit()
            
            logger.info(f"Successfully inserted video and transcript for {video_id}.")
            return True
        except sqlite3.Error as e:
            logger.error(f"Database error for video {video_id}: {e}", exc_info=True)
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    @staticmethod
    def fetch_new_videos(limit: int) -> None:
        """Fetch the N most recent videos per channel and store each with its transcript."""
        logger.info(f"Starting video fetch process with a limit of {limit} per channel.")
        metadata_getter = MetadataGetter(YOUTUBE_API)

        try:
            conn = sqlite3.connect(DB_PATH)
            channel_ids = [row[0] for row in conn.execute("SELECT channel_id FROM channels").fetchall()]
            conn.close()
            logger.info(f"Found {len(channel_ids)} channels to process.")
        except sqlite3.Error as e:
            logger.error(f"Failed to fetch channel IDs from the database: {e}", exc_info=True)
            return

        for channel_id in channel_ids:
            raise_if_cancelled()
            logger.info(f"Fetching up to {limit} recent videos for channel: {channel_id}")
            try:
                videos = metadata_getter.get_n_recent_videos_from(channel_id, limit)
                logger.debug(f"API returned {len(videos)} videos for channel {channel_id}.")
            except Exception as e:
                logger.error(f"Failed to fetch videos for channel {channel_id} from API: {e}", exc_info=True)
                continue

            for video in videos:
                raise_if_cancelled()
                video["channel_id"] = channel_id
                video_id = video.get("video_id")

                if not video_id:
                    logger.warning(f"Skipping a video record for channel {channel_id} due to missing video_id.")
                    continue

                # Skip videos longer than MAX_VIDEO_DURATION_SECONDS (default 1 hour)
                duration_str = video.get("duration", "")
                duration_seconds = parse_iso8601_duration(duration_str)
                if duration_seconds > MAX_VIDEO_DURATION_SECONDS:
                    logger.info(f"Skipping video {video_id}: Duration {duration_str} ({duration_seconds}s) exceeds {MAX_VIDEO_DURATION_SECONDS}s limit.")
                    continue

                try:
                    conn = sqlite3.connect(DB_PATH)
                    already_exists = VideosService._video_exists(conn.cursor(), video_id)
                    conn.close()

                    if already_exists:
                        logger.debug(f"Video {video_id} already exists in the database. Skipping.")
                        continue

                    if VideosService.insert_video_with_transcript(video):
                        logger.info(f"Successfully processed and inserted new video: {video_id}.")
                    else:
                        logger.warning(f"Failed to process or insert video: {video_id}.")

                except sqlite3.Error as e:
                    logger.error(f"Database check failed for video {video_id}: {e}", exc_info=True)
                except Exception as e:
                    logger.error(f"An unexpected error occurred while processing video {video_id}: {e}", exc_info=True)
        
        logger.info("Video fetch process finished.")


def fetch_new_videos(limit: int) -> None:
    return VideosService.fetch_new_videos(limit)