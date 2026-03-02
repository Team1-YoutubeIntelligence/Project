import re
import sqlite3

class ClaimService:

    def extract_claims_from_transcripts_with_no_claims(self, transcript_text):
        """
        Takes raw transcript text and returns a list of claim objects.
        Each claim object contains:
        - claim_text
        - timestamp (optional, currently None)
        """

        # Handle empty or malformed transcripts
        if not transcript_text or transcript_text.strip() == "":
            return []

        # Split transcript into sentences using punctuation
        sentences = re.split(r'[.!?]\s+', transcript_text)

        claims = []
        for s in sentences:
            cleaned = s.strip()
            if cleaned:
                claims.append({
                    "claim_text": cleaned,
                    "timestamp": None  # placeholder for future timestamp extraction
                })

        return claims


    def claim_exists(self, cursor, video_id, claim_text):
        """
        Checks if a claim already exists for a given video.
        Prevents duplicates .
        """
        cursor.execute("""
            SELECT 1 FROM claims
            WHERE video_id = ? AND claim_text = ?
        """, (video_id, claim_text))

        return cursor.fetchone() is not None


    def insert_claim(self, cursor, video_id, claim_text, timestamp=None):
        """
        Inserts a new claim into the database.
        Links claim to video_id and stores optional timestamp metadata.
        """
        cursor.execute("""
            INSERT INTO claims (video_id, claim_text, timestamp)
            VALUES (?, ?, ?)
        """, (video_id, claim_text, timestamp))
