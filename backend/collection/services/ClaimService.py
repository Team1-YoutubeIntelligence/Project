import sqlite3
import os
import json
import time
import logging
#from app.api.gemini_interface import GeminiInterface
from app.api.GroqInterface import GroqInterface

try:
    import tiktoken
    _encoding = tiktoken.get_encoding("cl100k_base")
    def count_tokens(text: str) -> int:
        return len(_encoding.encode(text))
except ImportError:
    def count_tokens(text: str) -> int:
        # Rough approximation: ~4 chars per token
        return len(text) // 4



DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

logger = logging.getLogger(__name__)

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
        Raises on any failure so the caller can abort the transaction."""

        full_prompt = CLAIM_EXTRACTION_PROMPT + f"\nTranscript: {transcript_text}"
        token_count = count_tokens(full_prompt)
        print (f"Prompt token count: {token_count} tokens (transcript: {count_tokens(transcript_text)} tokens)")
        logger.info(f"Prompt token count: {token_count} tokens (transcript: {count_tokens(transcript_text)} tokens)")
        # Groq TPM limit (8000) includes input + max_completion_tokens (2048)
        # Using cl100k_base tokenizer which may undercount, so be conservative
        if(token_count > 5000):
            logger.warning("Transcript is too long for LLM processing. Skipping.")
            return []
        logger.debug("Sending transcript to LLM for claim extraction.")
        logger.info(full_prompt)
        try:
            raw = self.groq.send_prompt(full_prompt)
            logger.debug("LLM response received.")
        except Exception as e:
            logger.error(f"LLM API call failed: {e}", exc_info=True)
            raise RuntimeError(f"LLM error: {str(e)}")

        if not raw or not raw.strip():
            logger.warning("LLM returned an empty or whitespace-only response.")
            raise ValueError("LLM returned an empty response.")

        # Clean the raw response
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        try:
            claims = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode JSON from LLM response: {e}", exc_info=True)
            logger.debug(f"Raw LLM response was: {raw}")
            raise ValueError(f"LLM returned invalid JSON: {e}")

        if not isinstance(claims, list):
            logger.warning(f"LLM response was not a JSON array, but type {type(claims)}.")
            raise ValueError(f"Expected a JSON array, got: {type(claims)}")

        # Validate and structure the claims
        result = []
        for i, c in enumerate(claims):
            if isinstance(c, str) and c.strip():
                claim_obj = {"claim_text": c.strip(), "sentiment": 0.0, "toxicity": 0.0}
                result.append(claim_obj)
                logger.debug(f"Processed claim {i+1} (string format): {claim_obj}")
            elif isinstance(c, dict) and c.get("claim_text", "").strip():
                try:
                    claim_obj = {
                        "claim_text": c["claim_text"].strip(),
                        "sentiment": float(c.get("sentiment", 0.0)),
                        "toxicity": float(c.get("toxicity", 0.0)),
                    }
                    result.append(claim_obj)
                    logger.debug(f"Processed claim {i+1} (dict format): {claim_obj}")
                except (ValueError, TypeError) as e:
                    logger.warning(f"Skipping malformed claim object at index {i}: {c}. Error: {e}")
            else:
                logger.warning(f"Skipping invalid item in claims array at index {i}: {c}")
        
        logger.info(f"Successfully extracted {len(result)} valid claims from LLM response.")
        return result

    def _process_transcript(self, conn: sqlite3.Connection, transcript_id: int, video_id: str, transcript_text: str) -> bool:
        """
        Atomically extract claims from one transcript and mark it as processed.
        Inserts all claims and updates are_claims_extracted = 1 in a single transaction.
        Returns True on success, False if the LLM fails (transaction is rolled back).
        """
        start_time = time.time()
        logger.info(f"Starting single-threaded claim extraction for transcript {transcript_id} (video: {video_id}).")
        
        try:
            claims = self._extract_claims_with_llm(transcript_text)
            logger.info(f"Extracted {len(claims)} claims in {time.time() - start_time:.2f}s.")
        except Exception as e:
            logger.error(f"LLM error for transcript {transcript_id}: {e}", exc_info=True)
            return False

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
            logger.info(f"DB commit successful for transcript {transcript_id}. Total time: {time.time() - start_time:.2f}s.")
            return True
        except sqlite3.Error as e:
            logger.error(f"Database error for transcript {transcript_id}: {e}", exc_info=True)
            conn.rollback()
            logger.warning(f"Transaction rolled back for transcript {transcript_id}.")
            return False

    def extract_claims_from_transcripts_with_no_claims(self, tpm_limit: int = 8000) -> None:
        """
        For each unprocessed transcript, extract claims and mark it done.
        Uses single-threaded processing with TPM rate limiting.
        Optimizes throughput by picking transcripts that fit in the current token window.
        
        Args:
            tpm_limit: Maximum tokens per minute (default 8000, conservative for Groq's 8000 limit)
        """
        logger.info("Starting claim extraction process for unprocessed transcripts.")
        try:
            conn = sqlite3.connect(DB_PATH)
            transcripts = conn.execute("""
                SELECT id, video_id, transcript_text
                FROM transcripts
                WHERE are_claims_extracted = 0
                  AND transcript_text IS NOT NULL
            """).fetchall()
            logger.info(f"Found {len(transcripts)} transcripts to process.")
        except sqlite3.Error as e:
            logger.error(f"Failed to fetch transcripts from database: {e}", exc_info=True)
            return

        if not transcripts:
            logger.info("No new transcripts to process for claims.")
            conn.close()
            return

        # TPM tracking: list of (timestamp, token_count) tuples
        token_usage_log: list[tuple[float, int]] = []
        # Claim extraction output is small JSON (~500 tokens), use 1024 as buffer
        max_completion_tokens = 1024
        
        def get_tokens_used_last_minute() -> int:
            """Sum tokens used in the last 60 seconds, pruning old entries."""
            nonlocal token_usage_log
            now = time.time()
            cutoff = now - 60
            # Prune old entries
            token_usage_log = [(ts, tokens) for ts, tokens in token_usage_log if ts > cutoff]
            return sum(tokens for _, tokens in token_usage_log)

        # Pre-calculate token counts for all transcripts
        # Each entry: (transcript_id, video_id, transcript_text, estimated_total)
        transcript_queue: list[tuple[int, str, str, int]] = []
        skipped = 0
        
        for transcript_id, video_id, transcript_text in transcripts:
            full_prompt = CLAIM_EXTRACTION_PROMPT + f"\nTranscript: {transcript_text}"
            input_tokens = count_tokens(full_prompt)
            estimated_total = input_tokens + max_completion_tokens
            
            print(f"Transcript {transcript_id}: input={input_tokens}, estimated_total={estimated_total}, limit={tpm_limit}")
            
            # Skip transcripts that can never fit in TPM limit (even with 0 tokens used)
            if estimated_total > tpm_limit:
                logger.warning(f"Transcript {transcript_id} too large ({estimated_total} estimated tokens > {tpm_limit} TPM limit). Skipping.")
                skipped += 1
                continue
            
            transcript_queue.append((transcript_id, video_id, transcript_text, estimated_total))
        
        # Sort by estimated_total ascending (smallest first for better packing)
        transcript_queue.sort(key=lambda x: x[3])
        logger.info(f"Queued {len(transcript_queue)} transcripts for processing (skipped {skipped} too large).")

        processed = 0
        
        while transcript_queue:
            tokens_used = get_tokens_used_last_minute()
            available_tokens = tpm_limit - tokens_used
            
            # Find a transcript that fits in the current window
            selected_idx = None
            for i, (transcript_id, video_id, transcript_text, estimated_total) in enumerate(transcript_queue):
                if estimated_total <= available_tokens:
                    selected_idx = i
                    break
            
            if selected_idx is None:
                # No transcript fits, wait for token window to clear
                wait_time = 5
                logger.info(f"No transcript fits in current window ({tokens_used}/{tpm_limit} used, "
                           f"smallest needs {transcript_queue[0][3]}). Waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
            
            # Pop the selected transcript from queue
            transcript_id, video_id, transcript_text, estimated_total = transcript_queue.pop(selected_idx)
            
            # Process the transcript
            logger.info(f"Processing transcript {transcript_id} (video: {video_id}). "
                       f"Estimated tokens: {estimated_total}, TPM used: {tokens_used}/{tpm_limit}, "
                       f"Remaining in queue: {len(transcript_queue)}")
            
            success = self._process_transcript(conn, transcript_id, video_id, transcript_text)
            
            if success:
                # Log token usage (use estimated since we don't get actual from API)
                token_usage_log.append((time.time(), estimated_total))
                processed += 1
                logger.info(f"Transcript {transcript_id} processed successfully. "
                           f"Progress: {processed}/{len(transcripts) - skipped}")
            else:
                logger.warning(f"Transcript {transcript_id} failed to process.")
        
        conn.close()
        logger.info(f"Claim extraction finished. Processed: {processed}, Skipped: {skipped}, Total: {len(transcripts)}")


def extract_claims_from_transcripts_with_no_claims(tpm_limit: int = 8000) -> None:
    """Extract claims from unprocessed transcripts with TPM rate limiting."""
    service = ClaimService()
    service.extract_claims_from_transcripts_with_no_claims(tpm_limit)