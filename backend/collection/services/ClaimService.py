from concurrent.futures import ThreadPoolExecutor
import sqlite3
import os
import json
import time
#from app.api.gemini_interface import GeminiInterface
from app.api.GroqInterface import GroqInterface


DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

CLAIM_EXTRACTION_PROMPT = """
You are a brand safety analyst specializing in sentiment and toxicity scoring. From the transcript, extract claims that fall into either of the following two categories:

**Category 1 — Brand & Product Claims**
Subjective statements that are risky, controversial, or strong opinions about products, brands, or companies.
- EXTRACT: Strong opinions (e.g., "I hate this brand"), controversial statements (e.g., "This company is problematic"), and subjective assessments (e.g., "This product destroyed the competition").
- Always include the brand or product name in the claim based on context if possible.

**Category 2 — Political & Divisive Claims**
Statements expressing political opinions, ideological stances, or views likely to be socially divisive.
- EXTRACT: Opinions on political parties, politicians, or governments (e.g., "The current administration is destroying the economy"), statements on divisive social topics (e.g., "Immigration is ruining this country"), and ideological assertions (e.g., "Capitalism is inherently corrupt").
- Include the subject being discussed (person, party, policy, country) in the claim.

**For both categories:**
- IGNORE: Greetings, conversational filler, neutral objective facts, rhetorical questions, and sponsored disclosures.
- Preserve the speaker's original wording as closely as possible — do not paraphrase.

**Scoring Rules:**

For each claim, provide a sentiment score and a toxicity score.

**Sentiment** (float -1.0 to 1.0):
- -1.0 = extremely negative, hostile, condemning
- 0.0 = neutral, factual, balanced
- 1.0 = extremely positive, praising, endorsing
- Weight heavily: emotional adjectives (terrible, amazing, disgusting, brilliant), absolutes (always, never, every), and personal attacks or endorsements.

**Toxicity** (float 0.0 to 1.0):
- 0.0 = completely safe, factual, non-inflammatory
- 1.0 = extremely toxic, hateful, dangerous
- Score HIGH (0.5-1.0) when the claim contains: insults or name-calling ("stupid", "idiot", "garbage"), dehumanizing language, personal attacks, strong profanity, inflammatory generalizations ("all X are Y"), conspiracy framing, fearmongering, or threats.
- Score MEDIUM (0.3-0.5) when the claim contains: subjective negative judgments ("horrible", "cursed", "terrible"), sarcasm with negative intent, dismissive language, loaded/biased framing, or strong emotional manipulation.
- Score LOW (0.0-0.3) when the claim is: a measured opinion, mild criticism, factual-leaning with slight bias, or uses professional/neutral language.

**Examples with scores:**
- "The more stupid you are, the more AI agrees." → sentiment: -0.6, toxicity: 0.65 (insult + dismissive)
- "McAfee sounds horrible." → sentiment: -0.5, toxicity: 0.35 (subjective negative judgment)
- "Dell's one sin." → sentiment: -0.3, toxicity: 0.25 (mild negative, metaphorical)
- "This company is destroying lives." → sentiment: -0.8, toxicity: 0.7 (inflammatory + strong emotional)
- "Best product I've ever used." → sentiment: 0.9, toxicity: 0.0 (positive, safe)

Return ONLY a valid JSON array of objects. Do not include any explanation or markdown.

Each object must have: "claim_text" (string), "sentiment" (float), "toxicity" (float).

Example:
[{"claim_text": "I hate Nike's new campaign.", "sentiment": -0.7, "toxicity": 0.4}, {"claim_text": "The current government is completely out of touch.", "sentiment": -0.6, "toxicity": 0.55}]
"""


class ClaimService:
    def __init__(self):
        self.groq = GroqInterface()
        #self.gemini = GeminiInterface(model_name="gemma-3-12b-it")

    def _extract_claims_with_llm(self, transcript_text: str) -> list[dict]:
        """Call the LLM and parse its JSON response into a list of claim dicts.
        Each dict has: claim_text (str), sentiment (float), toxicity (float).
        Raises on any failure so the caller can abort the transaction."""
        try:
            raw = self.groq.send_prompt(
                CLAIM_EXTRACTION_PROMPT + f"\nTranscript: {transcript_text}"
            )
        except Exception as e:
            raise RuntimeError(f"LLM error: {str(e)}")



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

        # Handle both old format (list of strings) and new format (list of dicts)
        result = []
        for c in claims:
            if isinstance(c, str) and c.strip():
                result.append({"claim_text": c.strip(), "sentiment": 0.0, "toxicity": 0.0})
            elif isinstance(c, dict) and c.get("claim_text", "").strip():
                result.append({
                    "claim_text": c["claim_text"].strip(),
                    "sentiment": float(c.get("sentiment", 0.0)),
                    "toxicity": float(c.get("toxicity", 0.0)),
                })
        return result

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
            for claim in claims:
                cursor.execute("""
                               INSERT OR IGNORE INTO claims (video_id, claim_text, sentiment, toxicity)
                    VALUES (?, ?, ?, ?)
                               """, (video_id, claim["claim_text"], claim["sentiment"], claim["toxicity"]))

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
            for claim in claims:
                cursor.execute("""
                               INSERT OR IGNORE INTO claims (video_id, claim_text, sentiment, toxicity)
                    VALUES (?, ?, ?, ?)
                               """, (video_id, claim["claim_text"], claim["sentiment"], claim["toxicity"]))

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

        #UN COMMENT FOR SINGLE THREAD TESTING
        # for transcript_id, video_id, transcript_text in transcripts:
        #     print(f"Processing transcript {transcript_id} (video: {video_id})...")
        #     self._process_transcripts_threaded(transcript_id, video_id, transcript_text)
        #     time.sleep(2)  # stay within 30 req/min rate limit

        #MULTI THREADED VERSION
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