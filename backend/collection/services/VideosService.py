import sqlite3
from app.API.ClaimService import ClaimService
from app.API.TranscriptGetter import TranscriptGetter
from app.API.MetadataGetter import MetadataGetter


class VideosService:

    def __init__(self, db_path="app/databases/yip.db"):
        self.db_path = db_path

        # ---------------------------------------------------------
        # IMPORTANT: Insert your YouTube API key here
        # ---------------------------------------------------------
        YOUTUBE_API_KEY = "!!!!!!!!!!!!!YOUR_YOUTUBE_API_KEY!!!!!!!!"
        # ---------------------------------------------------------

        # Initialize services
        self.metadata_getter = MetadataGetter(YOUTUBE_API_KEY)
        self.claim_service = ClaimService()
        self.transcript_getter = TranscriptGetter()

    def process_video(self, video_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 1. Fetch metadata
        metadata = self.metadata_getter.get_video_metadata(video_id)

        # Insert video metadata if not exists
        cursor.execute("""
            INSERT OR IGNORE INTO videos (video_id, title, channel, publish_date)
            VALUES (?, ?, ?, ?)
        """, (
            video_id,
            metadata.get("title"),
            metadata.get("channel"),   # or metadata.get("description") depending on your schema
            metadata.get("published_at")
        ))

        # 2. Fetch transcript
        raw_transcript = self.transcript_getter.get_transcript(video_id)

        # Convert list of chunks into one big string
        if isinstance(raw_transcript, list):
            transcript_text = " ".join([chunk["text"] for chunk in raw_transcript])
        else:
            transcript_text = raw_transcript

        # 3. Extract claims
        claims = self.claim_service.extract_claims_from_transcripts_with_no_claims(transcript_text)

        # 4. Insert claims with dedupe
        for c in claims:
            claim_text = c["claim_text"]
            timestamp = c["timestamp"]

            if not self.claim_service.claim_exists(cursor, video_id, claim_text):
                self.claim_service.insert_claim(cursor, video_id, claim_text, timestamp)

        conn.commit()
        conn.close()

        return {
            "video_id": video_id,
            "claims_added": len(claims)
        }

    def video_exists(self, video_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT 1 FROM videos WHERE video_id = ?", (video_id,))
        exists = cursor.fetchone() is not None

        conn.close()
        return exists
        
    def insert_video_metadata(self, video, channel_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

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
                channel_id,
                video["published_at"],
                video["duration"],
                video["view_count"],
                video["comment_count"]
            ))

        conn.commit()
        conn.close()

    def insert_transcript(self, video_id, transcript_chunks):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for i, chunk in enumerate(transcript_chunks):
            cursor.execute("""
                INSERT INTO transcripts (video_id, chunk_index, text)
                VALUES (?, ?, ?)
            """, (video_id, i, chunk["text"]))

        conn.commit()
        conn.close()

    def fetch_new_videos(self, channel_id, nCount):
        # 1. Fetch the N most recent videos from the channel
        videos = self.metadata_getter.get_n_recent_videos_from(channel_id, nCount)

        new_videos_added = 0

        for video in videos:
            video_id = video["video_id"]

            # 2. Skip if video already exists (idempotency)
            if self.video_exists(video_id):
                continue

            # 3. Insert metadata for the new video
            self.insert_video_metadata(video, channel_id)

            # 4. Fetch transcript (error‑resilient)
            try:
                transcript_chunks = self.transcript_getter.get_transcript(video_id)
            except Exception as e:
                print(f"[ERROR] Transcript fetch failed for {video_id}: {e}")
                continue

            # 5. Insert transcript chunks
            self.insert_transcript(video_id, transcript_chunks)

            new_videos_added += 1

        return {
            "requested": nCount,
            "processed": len(videos),
            "new_videos_added": new_videos_added
        }