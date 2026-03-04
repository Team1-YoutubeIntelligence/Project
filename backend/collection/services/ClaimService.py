import sqlite3
import os
import re


PATH_TO_DATABASE = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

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
            INSERT OR IGNORE INTO claims (video_id, id, claim_text)
            VALUES (?, ?, ?)
        """, (video_id, transcript_id, claim_text))

    @staticmethod
    def extract_claims_from_transcripts_with_no_claims():
        conn = sqlite3.connect(PATH_TO_DATABASE)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, video_id, transcript_text
            FROM transcripts 
            WHERE are_claims_extracted = 0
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

            cursor.execute("""
                UPDATE transcripts
                SET are_claims_extracted = 1
                WHERE id = ?
            """, (transcript_id,))

        conn.commit()
        conn.close()
