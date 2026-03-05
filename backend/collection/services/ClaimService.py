from concurrent.futures import ThreadPoolExecutor
import sqlite3
import os
import json
import time
from app.api.gemini_interface import GeminiInterface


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
    def __init__(self):
        self.gemini = GeminiInterface(model_name="gemma-3-12b-it")

    def _extract_claims_with_llm(self, transcript_text: str) -> list[str]:
        """Call the LLM and parse its JSON response into a list of claim strings.
        Raises on any failure so the caller can abort the transaction."""
        raw = self.gemini.send_prompt(
            CLAIM_EXTRACTION_PROMPT, transcript=transcript_text
        )

        if not raw or not raw.strip():
            raise ValueError("LLM returned an empty response.")

        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        claims = json.loads(raw)  # raises json.JSONDecodeError on bad output
        if not isinstance(claims, list):
            raise ValueError(f"Expected a JSON array, got: {type(claims)}")

        return [c.strip() for c in claims if isinstance(c, str) and c.strip()]

    def _process_transcripts_threaded(self, transcript_id, video_id, transcript_text):
        start = time.time()
        try:
            claims = self._extract_claims_with_llm(transcript_text)
        except Exception as e:
            print(f"  LLM error for transcript {transcript_id}: {e} — skipping.")
            return

        conn = sqlite3.connect(DB_PATH)
        try:
            cursor = conn.cursor()
            for claim_text in claims:
                cursor.execute("""
                    INSERT OR IGNORE INTO claims (video_id, claim_text)
                    VALUES (?, ?)
                """, (video_id, claim_text))

            cursor.execute("""
                UPDATE transcripts SET are_claims_extracted = 1 WHERE id = ?
            """, (transcript_id,))

            conn.commit()

            print (f"  Extracted {len(claims)} claims for transcript {transcript_id} (video: {video_id}) in {time.time() - start:.2f}s.")
        except Exception as e:
            conn.rollback()
            print(f"  DB error for transcript {transcript_id}: {e} — rolled back.")
        finally:
            conn.close()

    def _process_transcript(self, conn: sqlite3.Connection, transcript_id: int, video_id: str, transcript_text: str) -> bool:
        """
        Atomically extract claims from one transcript and mark it as processed.
        Inserts all claims and updates are_claims_extracted = 1 in a single transaction.
        Returns True on success, False if the LLM fails (transaction is rolled back).
        """
        start = time.time()
        try:
            claims = self._extract_claims_with_llm(transcript_text)
        except Exception as e:
            print(f"  LLM error for transcript {transcript_id}: {e} — skipping.")
            return False
        print(f"  Extracted {len(claims)} claims in {time.time() - start:.2f}s.")

        try:
            cursor = conn.cursor()
            for claim_text in claims:
                cursor.execute("""
                    INSERT OR IGNORE INTO claims (video_id, claim_text)
                    VALUES (?, ?)
                """, (video_id, claim_text))

            cursor.execute("""
                UPDATE transcripts SET are_claims_extracted = 1 WHERE id = ?
            """, (transcript_id,))

            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"  DB error for transcript {transcript_id}: {e} — rolled back.")
            return False

    def extract_claims_from_transcripts_with_no_claims(self) -> None:
        """For each unprocessed transcript, extract claims and mark it done — one transaction per transcript."""
        conn = sqlite3.connect(DB_PATH)
        transcripts = conn.execute("""
            SELECT id, video_id, transcript_text
            FROM transcripts
            WHERE are_claims_extracted = 0
            AND transcript_text IS NOT NULL
        """).fetchall()
        print(f"Found {len(transcripts)} transcripts to process.")
        conn.close()

        #for transcript_id, video_id, transcript_text in transcripts:
        #    print(f"Processing transcript {transcript_id} (video: {video_id})...")
        #    ClaimService._process_transcript(conn, transcript_id, video_id, transcript_text)
        #    time.sleep(2)  # stay within 30 req/min rate limit

        with ThreadPoolExecutor(max_workers=5) as executor:        
            futures = []
            for i, (transcript_id, video_id, transcript_text) in enumerate(transcripts):
                if i > 0:
                    print(f"  Waiting 3s before next dispatch...")
                    time.sleep(3)
                print(f"Submitting transcript {transcript_id} (video: {video_id}) for processing...")
                futures.append(executor.submit(self._process_transcripts_threaded, transcript_id, video_id, transcript_text))

            # Wait for all to complete
            for future in futures:
                future.result()  # we could also add a timeout here if desired




def extract_claims_from_transcripts_with_no_claims() -> None:
    service = ClaimService()
    service.extract_claims_from_transcripts_with_no_claims()
