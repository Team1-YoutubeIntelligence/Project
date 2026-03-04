import sqlite3
import os
import json
import time
from app.api.gemini_interface import GeminiInterface
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'backend', '.env'))
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))


DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

CLAIM_EXTRACTION_PROMPT = """
You are a brand safety analyst. From the transcript, extract subjective statements that are risky, controversial, or strong opinions about products, brands, or people.

- EXTRACT: Strong opinions (e.g., "I hate this brand"), controversial statements (e.g., "This company is problematic"), and subjective assessments (e.g., "This product has great specs").
you MUST include the brand/product being mentioned in the claim based on the context if possible.
- IGNORE: Greetings, conversational filler, objective facts, questions, and sponsored disclosures.

Return ONLY a valid JSON array of strings.

Example:
["I hate this brand.", "This product is better than I expected.", "This company is problematic."]
"""


class ClaimService:

    @staticmethod
    def extract_claims_with_llm(transcript_text):
        if not transcript_text or not transcript_text.strip():
            return []
        try:
            gemini = GeminiInterface(model_name="gemma-3-4b-it")
            raw = gemini.send_prompt(CLAIM_EXTRACTION_PROMPT, transcript=transcript_text[:1000], max_tokens=4096)

            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()

            claims = json.loads(raw)
            if isinstance(claims, list):
                return [c.strip() for c in claims if isinstance(c, str) and c.strip()]
            return []
        except Exception as e:
            print(f"Gemini API error: {e}")
            return []

    @staticmethod
    def insert_claim(cursor, video_id, claim_text):
        cursor.execute("""
            INSERT OR IGNORE INTO claims (video_id, claim_text)
            VALUES (?, ?)
        """, (video_id, claim_text))

    @staticmethod
    def extract_claims_from_transcripts_with_no_claims():
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT t.id, t.video_id, t.transcript_text
            FROM transcripts t
            WHERE t.are_claims_extracted = 0
            AND t.transcript_text IS NOT NULL
        """)

        transcripts = cursor.fetchall()

        for transcript_id, video_id, transcript_text in transcripts:
            if not transcript_text:
                continue

            #time repsonse time
            start_time = time.time()
            try:
                claims = ClaimService.extract_claims_with_llm(transcript_text)
            except Exception as e:
                print(f"Failed to extract claims for transcript {transcript_id}: {e}")
                continue
            end_time = time.time()
            print(f"Claim extraction for transcript {transcript_id} took {end_time - start_time:.2f} seconds and found {len(claims)} claims.")
        

            for claim_text in claims:
                ClaimService.insert_claim(cursor, video_id, claim_text)

            cursor.execute("""
                UPDATE transcripts
                SET are_claims_extracted = 1
                WHERE id = ?
            """, (transcript_id,))

            conn.commit()
            time.sleep(2) #rate limit at 30 requests per minute

        conn.close()
