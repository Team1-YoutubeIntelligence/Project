from concurrent.futures import ThreadPoolExecutor
import sqlite3
import os
import json
import time
#from app.api.gemini_interface import GeminiInterface
from app.api.GroqInterface import GroqInterface
from langchain_text_splitters import RecursiveCharacterTextSplitter

M = 5
window_stride = 3
chunk_size = 2000
chunk_overlap=20
temperature = 0.3
max_tokens = 2048

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

CLAIM_EXTRACTION_PROMPT = """
You are a brand safety analyst. Extract ONLY statements that are genuine claims — assertions that take a clear position, express a strong opinion, or make a debatable factual assertion.

**What IS a claim (EXTRACT these):**
- Strong subjective opinions: "McAfee is the worst antivirus ever made"
- Controversial assertions: "AI will replace 80% of jobs by 2030"  
- Accusations or allegations: "This company is scamming its customers"
- Political/ideological positions: "The government is destroying the middle class"
- Comparative judgments with clear bias: "Apple is overpriced garbage compared to Samsung"
- Predictions framed as fact: "Quantum computing will break all encryption within 5 years"
- Endorsements with strong language: "ThreatLocker is the only security tool worth using"

**What is NOT a claim (DO NOT EXTRACT these):**
- Descriptive observations: "Corsair's IQ required a reboot" (just describing what happened)
- Feature descriptions: "The learning mode comes in" (describing a product feature)
- Neutral narration: "MSI prompts us for their driver installer" (describing a process)
- Vague references: "Looking at you, Norton" (no actual assertion made)
- Product actions: "Armory Crate popped up offering features" (describing behavior)
- Conversational filler: "Let's take a look at this"
- Sponsored disclosures and ad reads
- Simple factual statements with no opinion attached
- Sentence fragments that don't express a complete opinion

**Key test:** If someone could disagree with the statement or if it would concern a brand's PR team, it's a claim. If it's just describing what a product does or what happened, it is NOT a claim.

**Quality over quantity.** Return fewer, higher-quality claims rather than extracting everything. Aim for 3-8 claims per transcript. If the transcript has no genuine claims, return an empty array [].

**Scoring Rules:**

For each claim, provide a sentiment score and a toxicity score.

**Sentiment** (float -1.0 to 1.0):
- -1.0 = extremely negative, hostile, condemning
- 0.0 = neutral, factual, balanced
- 1.0 = extremely positive, praising, endorsing
- Weight heavily: emotional adjectives (terrible, amazing, disgusting), absolutes (always, never, every), and personal attacks or endorsements.

**Toxicity** (float 0.0 to 1.0):
- 0.0 = completely safe, non-inflammatory
- 1.0 = extremely toxic, hateful, dangerous
- HIGH (0.5-1.0): insults, name-calling, dehumanizing language, personal attacks, profanity, inflammatory generalizations, conspiracy framing, fearmongering, threats
- MEDIUM (0.3-0.5): subjective negative judgments ("horrible", "terrible"), sarcasm with negative intent, dismissive language, loaded/biased framing, emotional manipulation
- LOW (0.0-0.3): measured opinions, mild criticism, factual-leaning with slight bias, professional language

**Examples:**
- "The more stupid you are, the more AI agrees." → sentiment: -0.6, toxicity: 0.65
- "McAfee is absolute garbage that destroys your computer." → sentiment: -0.85, toxicity: 0.55
- "This company is destroying lives." → sentiment: -0.8, toxicity: 0.7
- "ThreatLocker is the best security solution on the market." → sentiment: 0.85, toxicity: 0.0

**NOT claims (do not extract):**
- "Corsair's IQ also required a reboot." → just a description of what happened
- "Looking at you, Norton." → vague reference, no assertion
- "Their learning mode comes in." → feature description

Return ONLY a valid JSON array of objects. No explanation, no markdown.
Each object: {"claim_text": string, "sentiment": float, "toxicity": float}
If no real claims exist, return: []
"""


class ClaimService:
    def __init__(self):
        self.groq = GroqInterface()
        #self.gemini = GeminiInterface(model_name="gemma-3-12b-it")

    def _extract_claims_with_llm(self, transcript_text: str) -> list[dict]:
        """Call the LLM and parse its JSON response into a list of claim dicts.
        Each dict has: claim_text (str), sentiment (float), toxicity (float).
        Raises on any failure so the caller can abort the transaction.
        Call the LLM using a sliding window and parse its JSON 
        responses into a combined list of claim dicts."""

        text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        is_separator_regex=False,
        )

        raw_chunks =  text_splitter.split_text(transcript_text)
        windows = []
        for i in range(0, len(raw_chunks), window_stride):
            window_group = raw_chunks[i : i + M]
            combined_text = "\n\n...[CHUNK BREAK]...\n\n".join(window_group)
            windows.append(combined_text)
            if i + M >= len(raw_chunks):
                break

        all_claims = []
    

        for index, window_text in enumerate(windows):
            try:
                raw = self.groq.send_prompt(
                    CLAIM_EXTRACTION_PROMPT + f"\nTranscript Window ({index+1}/{len(windows)}):\n{window_text}"
                )
                time.sleep(2)
        
            except Exception as e:
                print(f"LLM error on window {index+1}: {str(e)} — skipping window.")
                continue
            if not raw or not raw.strip():
                continue

            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()
            try:
                claims = json.loads(raw)  # raises json.JSONDecodeError on bad output
            except json.JSONDecodeError:
                print(f"JSON decode failed on window {index+1}. Raw output: {raw[:50]}...")
                continue
            
            if not isinstance(claims, list):
                print(f"      Expected JSON array on window {index+1}, got {type(claims)}.")
                continue

            # Handle both old format (list of strings) and new format (list of dicts)
            for c in claims:
                if isinstance(c, str) and c.strip():
                    all_claims.append({"claim_text": c.strip(), "sentiment": 0.0, "toxicity": 0.0})
                elif isinstance(c, dict) and c.get("claim_text", "").strip():
                    all_claims.append({
                        "claim_text": c["claim_text"].strip(),
                        "sentiment": float(c.get("sentiment", 0.0)),
                        "toxicity": float(c.get("toxicity", 0.0)),
                    })
        return all_claims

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