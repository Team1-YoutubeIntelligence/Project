import sqlite3
import os
from Config import YOUTUBE_API
from app.api.MetadataGetter import MetadataGetter
from app.api.TranscriptGetter import TranscriptGetter

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')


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
        transcript_text = TranscriptGetter().get_transcript_text_only(video["video_id"])
        if not transcript_text:
            print(f"  Skipping {video['video_id']}: no transcript available.")
            return False

        conn = sqlite3.connect(DB_PATH)
        try:
            cursor = conn.cursor()
            VideosService._insert_video(cursor, video)
            VideosService._insert_transcript(cursor, video["video_id"], transcript_text)
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"  Failed to insert {video['video_id']}: {e}")
            return False
        finally:
            conn.close()

    @staticmethod
    def fetch_new_videos(limit: int) -> None:
        """Fetch the N most recent videos per channel and store each with its transcript."""
        metadata_getter = MetadataGetter(YOUTUBE_API)

        conn = sqlite3.connect(DB_PATH)
        channel_ids = [row[0] for row in conn.execute("SELECT channel_id FROM channels").fetchall()]
        conn.close()

        for channel_id in channel_ids:
            try:
                videos = metadata_getter.get_n_recent_videos_from(channel_id, limit)
            except Exception as e:
                print(f"Failed to fetch videos for channel {channel_id}: {e}")
                continue

            for video in videos:
                video["channel_id"] = channel_id
                video_id = video["video_id"]

                conn = sqlite3.connect(DB_PATH)
                already_exists = VideosService._video_exists(conn.cursor(), video_id)
                conn.close()

                if already_exists:
                    continue

                if VideosService.insert_video_with_transcript(video):
                    print(f"  Inserted {video_id}.")


def fetch_new_videos(limit: int) -> None:
    return VideosService.fetch_new_videos(limit)