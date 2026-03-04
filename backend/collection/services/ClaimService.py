import sqlite3
import os
import json
import hashlib
from google import genai
from ...Config import GEMINI_API


class DailyQuotaExceededException(Exception):
    pass


PATH_TO_DATABASE = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

client = genai.Client(api_key=GEMINI_API)

CLAIM_EXTRACTION_PROMPT = """
You are a brand safety analyst. Read the following YouTube video transcript and extract all factual claims, opinions presented as facts, and potentially controversial statements made by the creator.

Return ONLY a valid JSON array of strings, where each string is a single claim. No explanation, no markdown, no extra text.

Example output format:
["Claim one here.", "Claim two here.", "Claim three here."]

Transcript:
{transcript}
"""


class ClaimService:

    @staticmethod
    def extract_claims_with_llm(transcript_text):
        """Send transcript to Gemini and return a list of extracted claims."""
        if not transcript_text or not transcript_text.strip():
            return []

        prompt = CLAIM_EXTRACTION_PROMPT.format(transcript=transcript_text)

        try:
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt
            )
            raw = response.text.strip()

            # Strip markdown code fences if Gemini wraps response in them
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()

            claims = json.loads(raw)

            if isinstance(claims, list):
                return [c.strip() for c in claims if isinstance(c, str) and c.strip()]
            return []

        except json.JSONDecodeError as e:
            print(f"Failed to parse Gemini response as JSON: {e}")
            return []
        except Exception as e:
            error_str = str(e)
            if "429" in error_str and "PerDay" in error_str:
                print("Daily Gemini quota exceeded. Please try again tomorrow.")
                raise DailyQuotaExceededException()
            print(f"Gemini API error: {e}")
            return []

    @staticmethod
    def claim_hash(video_id, claim_text):
        """Generate a hash for deduplication based on video_id + claim_text."""
        return hashlib.md5(f"{video_id}:{claim_text}".encode()).hexdigest()

    @staticmethod
    def claim_exists(cursor, video_id, claim_text):
        """Check if an identical claim already exists for this video."""
        cursor.execute("""
            SELECT 1 FROM claims
            WHERE video_id = ? AND claim_text = ?
        """, (video_id, claim_text))
        return cursor.fetchone() is not None

    @staticmethod
    def insert_claim(cursor, video_id, transcript_id, claim_text):
        """Insert a claim only if it doesn't already exist (idempotent)."""
        if ClaimService.claim_exists(cursor, video_id, claim_text):
            return
        cursor.execute("""
            INSERT INTO claims (video_id, claim_text)
            VALUES (?, ?)
        """, (video_id, claim_text))

    @staticmethod
    def extract_claims_from_transcripts_with_no_claims():
        """
        For every transcript not yet processed, extract claims via LLM
        and insert them into the claims table. Idempotent — skips duplicates.
        """
        conn = sqlite3.connect(PATH_TO_DATABASE)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, video_id, transcript_text
            FROM transcripts
            WHERE are_claims_extracted = 0
            AND transcript_text IS NOT NULL
        """)

        transcripts = cursor.fetchall()

        if not transcripts:
            print("No unprocessed transcripts found.")
            conn.close()
            return

        for transcript_id, video_id, transcript_text in transcripts:
            if not transcript_text or not transcript_text.strip():
                print(f"  Skipping transcript {transcript_id} — empty text.")
                continue

            print(f"Extracting claims for transcript {transcript_id} (video: {video_id})...")

            try:
                claims = ClaimService.extract_claims_with_llm(transcript_text)
            except DailyQuotaExceededException:
                print("Stopping claim extraction — daily quota exceeded. Try again tomorrow.")
                break
            except Exception as e:
                print(f"  Failed to extract claims for transcript {transcript_id}: {e}")
                continue

            if not claims:
                print(f"  No claims found for transcript {transcript_id}.")
                continue

            inserted = 0
            for claim_text in claims:
                ClaimService.insert_claim(cursor, video_id, transcript_id, claim_text)
                inserted += 1

            cursor.execute("""
                UPDATE transcripts
                SET are_claims_extracted = 1
                WHERE id = ?
            """, (transcript_id,))

            print(f"  Inserted {inserted} claims for transcript {transcript_id}.")

        conn.commit()
        conn.close()