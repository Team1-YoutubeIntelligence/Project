import sqlite3
import os
import json
import time
import logging
#from app.api.gemini_interface import GeminiInterface
from app.api.GroqInterface import GroqInterface
from langchain_text_splitters import RecursiveCharacterTextSplitter
from Config import GROQ_TPM_LIMIT
from collection.job_control import raise_if_cancelled, sleep_with_cancel

try:
    import tiktoken
    _encoding = tiktoken.get_encoding("cl100k_base")
    def count_tokens(text: str) -> int:
        return len(_encoding.encode(text))
except ImportError:
    def count_tokens(text: str) -> int:
        # Rough approximation: ~4 chars per token
        return len(text) // 4

# Chunking configuration for sliding window
M = 2  # Number of chunks per window (reduced from 5)
window_stride = 1
chunk_size = 2500  # Reduced from 2000
chunk_overlap = 20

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

    def _try_recover_partial_json(self, raw: str) -> list | None:
        """
        Attempt to recover complete claim objects from truncated JSON.
        Looks for the last complete JSON object and tries to parse up to that point.
        
        Args:
            raw: The raw (possibly truncated) JSON string
            
        Returns:
            list of claims if recovery successful, None otherwise
        """
        if not raw or not raw.strip().startswith('['):
            return None
        
        # Find positions of all complete objects (ending with })
        # We'll try progressively shorter strings until we find valid JSON
        last_brace = raw.rfind('}')
        
        while last_brace > 0:
            # Try to close the array at this position
            attempt = raw[:last_brace + 1] + ']'
            try:
                claims = json.loads(attempt)
                if isinstance(claims, list) and len(claims) > 0:
                    return claims
            except json.JSONDecodeError:
                pass
            
            # Try the previous closing brace
            last_brace = raw.rfind('}', 0, last_brace)
        
        return None

    def _create_windows(self, transcript_text: str) -> list[str]:
        """Split transcript into overlapping windows using sliding window approach."""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            is_separator_regex=False,
        )

        raw_chunks = text_splitter.split_text(transcript_text)
        windows = []
        for i in range(0, len(raw_chunks), window_stride):
            window_group = raw_chunks[i : i + M]
            combined_text = "\n\n...[CHUNK BREAK]...\n\n".join(window_group)
            windows.append(combined_text)
            if i + M >= len(raw_chunks):
                break
        return windows

    def _estimate_transcript_tokens(self, transcript_text: str, max_completion_tokens: int = 1024) -> int:
        """
        Estimate total tokens needed to process a transcript with chunking.
        Returns the sum of tokens for all windows.
        """
        windows = self._create_windows(transcript_text)
        total_tokens = 0
        
        for i, window_text in enumerate(windows):
            full_prompt = CLAIM_EXTRACTION_PROMPT + f"\nTranscript Window ({i+1}/{len(windows)}):\n{window_text}"
            total_tokens += count_tokens(full_prompt) + max_completion_tokens
        
        return total_tokens

    def _extract_claims_with_llm(self, transcript_text: str, token_usage_log: list = None, tpm_limit: int = 8000, max_completion_tokens: int = 1024) -> tuple[list[dict], bool]:
        """
        Call the LLM using a sliding window approach and parse its JSON 
        responses into a combined list of claim dicts.
        Each dict has: claim_text (str), sentiment (float), toxicity (float).
        
        Args:
            transcript_text: The transcript to process
            token_usage_log: Shared list of (timestamp, token_count) for TPM tracking
            tpm_limit: Maximum tokens per minute
            max_completion_tokens: Buffer for completion tokens per window
            
        Returns:
            tuple: (list of claims, all_windows_succeeded bool)
        """
        windows = self._create_windows(transcript_text)
        logger.info(f"Split transcript into {len(windows)} windows.")
        
        all_claims = []
        windows_succeeded = 0
        windows_failed = 0

        # Track last request time to enforce minimum delay between requests
        # Groq has burst protection beyond just TPM limits
        last_request_time = 0.0
        min_request_interval = 8.0  # seconds between requests to avoid burst rejection

        for index, window_text in enumerate(windows):
            raise_if_cancelled()
            full_prompt = CLAIM_EXTRACTION_PROMPT + f"\nTranscript Window ({index+1}/{len(windows)}):\n{window_text}"
            input_tokens = count_tokens(full_prompt)
            window_tokens = input_tokens + max_completion_tokens
            logger.debug(f"Window {index+1}/{len(windows)} estimated tokens: {window_tokens}")

            # TPM rate limiting per window
            if token_usage_log is not None:
                while True:
                    raise_if_cancelled()
                    now = time.time()
                    cutoff = now - 60
                    # Prune old entries
                    token_usage_log[:] = [(ts, tokens) for ts, tokens in token_usage_log if ts > cutoff]
                    tokens_used = sum(tokens for _, tokens in token_usage_log)
                    
                    if tokens_used + window_tokens <= tpm_limit:
                        break
                    
                    wait_time = 5
                    logger.info(f"Window {index+1} waiting for TPM budget ({tokens_used}/{tpm_limit} used, need {window_tokens}). Waiting {wait_time}s...")
                    sleep_with_cancel(wait_time)

            # Enforce minimum inter-request delay to avoid burst rate limits
            if last_request_time > 0:
                elapsed = time.time() - last_request_time
                if elapsed < min_request_interval:
                    delay = min_request_interval - elapsed
                    logger.debug(f"Window {index+1} waiting {delay:.1f}s for min request interval.")
                    sleep_with_cancel(delay)

            # Retry loop for rate limit errors
            max_retries = 5
            retry_wait = 10  # seconds to wait on 429 error
            raw = None
            actual_tokens = window_tokens  # fallback to estimate if usage not available
            
            for attempt in range(max_retries):
                raise_if_cancelled()
                try:
                    last_request_time = time.time()  # Record BEFORE request
                    raw, usage = self.groq.send_prompt(full_prompt, return_usage=True)
                    actual_tokens = usage.get("total_tokens", window_tokens)
                    logger.debug(f"LLM response received for window {index+1}. Actual tokens: {actual_tokens} (estimated: {window_tokens})")
                    
                    # Log ACTUAL token usage after successful call
                    if token_usage_log is not None:
                        token_usage_log.append((time.time(), actual_tokens))
                    
                    # Reset exhausted keys after successful call
                    self.groq.reset_exhausted_keys()
                    break  # Success, exit retry loop
                    
                except Exception as e:
                    error_str = str(e).lower()
                    is_rate_limit = "rate" in error_str or "429" in error_str or "exhausted" in error_str
                    is_truncation = "truncated" in error_str
                    
                    if is_truncation:
                        # Truncation means response was cut off - don't retry, just warn and continue
                        logger.warning(f"Window {index+1}: Response truncated (too many claims). Skipping window.")
                        windows_failed += 1
                        raw = None
                        break
                    elif is_rate_limit and attempt < max_retries - 1:
                        logger.warning(f"Window {index+1} rate limited (attempt {attempt+1}/{max_retries}). Waiting {retry_wait}s before retry...")
                        # Reset exhausted keys so they can be tried again after waiting
                        self.groq.reset_exhausted_keys()
                        sleep_with_cancel(retry_wait)
                        continue
                    else:
                        logger.warning(f"LLM error on window {index+1}: {str(e)} — window failed after {attempt+1} attempts.")
                        windows_failed += 1
                        raw = None
                        break
            
            if raw is None:
                continue  # Move to next window

            if not raw.strip():
                logger.debug(f"Empty response for window {index+1}.")
                windows_succeeded += 1  # Empty response is still a valid completion
                continue

            # Clean markdown code blocks
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()

            try:
                claims = json.loads(raw)
            except json.JSONDecodeError as e:
                # Try to recover partial JSON - find last complete object
                logger.warning(f"JSON decode failed on window {index+1}. Attempting partial recovery...")
                claims = self._try_recover_partial_json(raw)
                if claims is None:
                    logger.warning(f"Could not recover any claims from window {index+1}. Raw output: {raw[:100]}...")
                    windows_failed += 1
                    continue
                logger.info(f"Recovered {len(claims)} claims from truncated response in window {index+1}.")

            if not isinstance(claims, list):
                logger.warning(f"Expected JSON array on window {index+1}, got {type(claims)}.")
                windows_failed += 1
                continue

            # Handle both old format (list of strings) and new format (list of dicts)
            for c in claims:
                if isinstance(c, str) and c.strip():
                    all_claims.append({"claim_text": c.strip(), "sentiment": 0.0, "toxicity": 0.0})
                elif isinstance(c, dict) and c.get("claim_text", "").strip():
                    try:
                        all_claims.append({
                            "claim_text": c["claim_text"].strip(),
                            "sentiment": float(c.get("sentiment", 0.0)),
                            "toxicity": float(c.get("toxicity", 0.0)),
                        })
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Skipping malformed claim in window {index+1}: {c}. Error: {e}")
            
            windows_succeeded += 1

        all_windows_succeeded = (windows_failed == 0)
        logger.info(f"Extracted {len(all_claims)} total claims from {len(windows)} windows. "
                   f"Succeeded: {windows_succeeded}, Failed: {windows_failed}")
        return all_claims, all_windows_succeeded

    def _process_transcript(self, conn: sqlite3.Connection, transcript_id: int, video_id: str, transcript_text: str, 
                            token_usage_log: list = None, tpm_limit: int = 8000, max_completion_tokens: int = 1024) -> bool:
        """
        Atomically extract claims from one transcript and mark it as processed.
        Uses chunking/sliding window for long transcripts.
        Only commits if ALL windows complete successfully - ensures no duplicate processing after crashes.
        Inserts all claims and updates are_claims_extracted = 1 in a single transaction.
        Returns True on success, False if any window fails (transaction is rolled back).
        """
        start_time = time.time()
        logger.info(f"Starting claim extraction for transcript {transcript_id} (video: {video_id}).")
        
        try:
            claims, all_windows_succeeded = self._extract_claims_with_llm(transcript_text, token_usage_log, tpm_limit, max_completion_tokens)
            logger.info(f"Extracted {len(claims)} claims in {time.time() - start_time:.2f}s.")
        except Exception as e:
            logger.error(f"LLM error for transcript {transcript_id}: {e}", exc_info=True)
            return False

        # Only commit if ALL windows succeeded - prevents partial processing
        if not all_windows_succeeded:
            logger.warning(f"Transcript {transcript_id}: Not all windows succeeded. Skipping commit to allow retry later.")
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

    def extract_claims_from_transcripts_with_no_claims(self, tpm_limit: int = None) -> None:
        """
        For each unprocessed transcript, extract claims and mark it done.
        Uses chunking/sliding window for long transcripts with TPM rate limiting per window.
        
        Args:
            tpm_limit: Maximum tokens per minute (default from GROQ_TPM_LIMIT env var, or 8000)
        """
        if tpm_limit is None:
            tpm_limit = GROQ_TPM_LIMIT
        logger.info(f"Starting claim extraction process for unprocessed transcripts. TPM limit: {tpm_limit}")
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

        # Shared TPM tracking: list of (timestamp, token_count) tuples
        # This is passed to _extract_claims_with_llm for per-window rate limiting
        token_usage_log: list[tuple[float, int]] = []
        # Estimate for pre-request budget check. Actual tokens are tracked after each request.
        # 2048 is conservative: typical claim responses are 500-1500 tokens.
        max_completion_tokens = 2048

        processed = 0
        
        for transcript_id, video_id, transcript_text in transcripts:
            raise_if_cancelled()
            windows_count = len(self._create_windows(transcript_text))
            logger.info(f"Processing transcript {transcript_id} (video: {video_id}, windows: {windows_count}). "
                       f"Progress: {processed}/{len(transcripts)}")
            
            success = self._process_transcript(
                conn, transcript_id, video_id, transcript_text,
                token_usage_log=token_usage_log, 
                tpm_limit=tpm_limit, 
                max_completion_tokens=max_completion_tokens
            )
            
            if success:
                processed += 1
                logger.info(f"Transcript {transcript_id} processed successfully.")
            else:
                logger.warning(f"Transcript {transcript_id} failed to process.")
        
        conn.close()
        logger.info(f"Claim extraction finished. Processed: {processed}, Total: {len(transcripts)}")


def extract_claims_from_transcripts_with_no_claims(tpm_limit: int = None) -> None:
    """Extract claims from unprocessed transcripts with TPM rate limiting."""
    service = ClaimService()
    service.extract_claims_from_transcripts_with_no_claims(tpm_limit)