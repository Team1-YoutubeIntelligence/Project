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
        YOUTUBE_API_KEY = "HERE_IS_WHERE_YOU_PUT_YOUR_KEY"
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
            metadata.get("description"),   # or metadata.get("channel") depending on your schema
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
