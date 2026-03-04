import sqlite3
import os
from ...Config import YOUTUBE_API
from ...app.API.MetadataGetter import MetadataGetter
from ...app.API.TranscriptGetter import TranscriptGetter

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')


class VideosService:

    @staticmethod
    def video_exists(cursor: sqlite3.Cursor, video_id: str) -> bool:
        """Check if a video already exists in the DB to prevent duplicates."""
        cursor.execute("SELECT 1 FROM videos WHERE video_id = ?", (video_id,))
        return cursor.fetchone() is not None

    @staticmethod
    def insert_video_metadata(cursor, video):
        """Insert video metadata — maps YouTube API fields to DB schema."""
        cursor.execute("""
            INSERT INTO videos (
                video_id,
                channel_id,
                title,
                description,
                published_at,
                view_count,
                comment_count
            )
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
    def insert_transcript(cursor: sqlite3.Cursor, video_id: str, transcript_text: str) -> None:
        """Store the full transcript text linked to its video."""
        cursor.execute("""
            INSERT INTO transcripts (video_id, transcript_text)
            VALUES (?, ?)
        """, (video_id, transcript_text))

    @staticmethod
    def fetch_new_videos(limit: int) -> None:
        """
        For each channel in the DB, fetch the N most recent videos from YouTube.
        For each new video, insert metadata and fetch + store its transcript.
        Skips videos already in the DB. Logs and continues on transcript errors.
        """
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        metadata_getter = MetadataGetter(YOUTUBE_API)
        transcript_getter = TranscriptGetter()

        cursor.execute("SELECT channel_id FROM channels")
        channel_ids = [row[0] for row in cursor.fetchall()]

        for channel_id in channel_ids:
            try:
                videos = metadata_getter.get_n_recent_videos_from(channel_id, limit)
            except Exception as e:
                print(f"Failed to fetch videos for channel {channel_id}: {e}")
                continue

            for video in videos:
                video_id = video["video_id"]
                video["channel_id"] = channel_id

                # Skip if already stored
                if VideosService.video_exists(cursor, video_id):
                    continue

                VideosService.insert_video_metadata(cursor, video)
                print(f"  Inserted video {video_id}")

                # Fetch and store transcript — log error and continue if it fails
                try:
                    transcript_text = transcript_getter.get_transcript_text_only(video_id)
                    if transcript_text:
                        VideosService.insert_transcript(cursor, video_id, transcript_text)
                        print(f"  Inserted transcript for {video_id}")
                    else:
                        print(f"  No transcript available for {video_id}")
                except Exception as e:
                    print(f"  Transcript failed for {video_id}: {e}")
                    continue

        conn.commit()
        conn.close()


def fetch_new_videos(limit):
    return VideosService.fetch_new_videos(limit)