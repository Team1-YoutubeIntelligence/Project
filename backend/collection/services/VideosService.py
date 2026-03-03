import sqlite3
import os
from Config import YOUTUBE_API
from app.API.MetadataGetter import MetadataGetter
from app.API.TranscriptGetter import TranscriptGetter

DB_PATH = os.getenv("DB_PATH", "app/databases/yip.db")


class VideosService:

    @staticmethod
    def video_exists(cursor, video_id):
        cursor.execute("SELECT 1 FROM videos WHERE video_id = ?", (video_id,))
        return cursor.fetchone() is not None

    @staticmethod
    def insert_video_metadata(cursor, video):
        cursor.execute("""
            INSERT INTO videos (
                video_id,
                title,
                channel,
                published_at,
                duration,
                view_count,
                comment_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            video["video_id"],
            video["title"],
            video["channel"],
            video["published_at"],
            video["duration"],
            video["view_count"],
            video["comment_count"]
        ))

    @staticmethod
    def insert_transcript_chunks(cursor, video_id, transcript_chunks):
        for chunk in transcript_chunks:
            cursor.execute("""
                INSERT INTO transcripts (video_id, transcript_text)
                VALUES (?, ?)
            """, (video_id, chunk))

    @staticmethod
    def fetch_new_videos(limit):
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
                video["channel"] = channel_id

                if VideosService.video_exists(cursor, video_id):
                    continue

                VideosService.insert_video_metadata(cursor, video)

                try:
                    transcript_chunks = transcript_getter.get_transcript(video_id)
                    VideosService.insert_transcript_chunks(cursor, video_id, transcript_chunks)
                except Exception as e:
                    print(f"Transcript failed for {video_id}: {e}")
                    continue

        conn.commit()
        conn.close()


def fetch_new_videos(limit):
    return VideosService.fetch_new_videos(limit)
