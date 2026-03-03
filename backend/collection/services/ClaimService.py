import sqlite3
import os

DB_PATH = os.getenv("DB_PATH", "app/databases/yip.db")


class ClaimService:

    @staticmethod
    def extract_claims_from_transcripts_with_no_claims():
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # Find transcripts that have no claims yet
        cursor.execute("""
            SELECT t.video_id, t.transcript_text
            FROM transcripts t
            LEFT JOIN claims c ON t.video_id = c.video_id
            WHERE c.video_id IS NULL
        """)

        rows = cursor.fetchall()

        for video_id, transcript_text in rows:
            # Placeholder claim extraction logic
            claim = f"Extracted claim from transcript of {video_id}"

            cursor.execute("""
                INSERT INTO claims (video_id, claim_text)
                VALUES (?, ?)
            """, (video_id, claim))

        conn.commit()
        conn.close()


# MODULE-LEVEL WRAPPER REQUIRED BY Collection.py
def extract_claims_from_transcripts_with_no_claims():
    return ClaimService.extract_claims_from_transcripts_with_no_claims()
