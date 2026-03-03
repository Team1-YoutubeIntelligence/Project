import sqlite3
import os
import re

DB_PATH = os.getenv("DB_PATH", "app/databases/yip.db")


class ClaimService:

    @staticmethod
    def extract_sentences(text):
        if not text:
            return []
        sentences = re.split(r'[.!?]\s+', text)
        return [s.strip() for s in sentences if s.strip()]

    @staticmethod
    def insert_claim(cursor, video_id, transcript_id, claim_text, timestamp=None):
        cursor.execute("""
            INSERT OR IGNORE INTO claims (video_id, transcript_id, claim_text, timestamp)
            VALUES (?, ?, ?, ?)
        """, (video_id, transcript_id, claim_text, timestamp))

    @staticmethod
    def extract_claims_from_transcripts_with_no_claims():
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT t.id, t.video_id, t.transcript_text
            FROM transcripts t
            LEFT JOIN claims c ON c.transcript_id = t.id
            WHERE c.id IS NULL
        """)

        transcripts = cursor.fetchall()

        for transcript_id, video_id, transcript_text in transcripts:
            if not transcript_text:
                continue

            try:
                claims = ClaimService.extract_sentences(transcript_text)
            except Exception as e:
                print(f"Failed to extract claims for transcript {transcript_id}: {e}")
                continue

            for claim_text in claims:
                ClaimService.insert_claim(
                    cursor,
                    video_id,
                    transcript_id,
                    claim_text,
                    timestamp=None
                )

        conn.commit()
        conn.close()
