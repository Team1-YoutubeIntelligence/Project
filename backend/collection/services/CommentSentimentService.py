"""
CommentSentimentService — Sentiment analysis for YouTube comments.

Processes comments in the `pending` sentiment state, sends batches to the LLM
for sentiment classification, and stores results. Computes aggregate sentiment
per video from individual comment scores.

Integrates with GroqInterface's automatic key rotation — when one key hits a
429, it transparently rotates to the next. When all keys are exhausted, the
service stops gracefully and resumes on the next run.
"""

import sqlite3
import os
import json
import time
import logging
from app.api.GroqInterface import GroqInterface
from collection.job_control import raise_if_cancelled, sleep_with_cancel

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

# Processing configuration
COMMENT_BATCH_SIZE = 20
REQUEST_DELAY = 2       # seconds between successful LLM calls
RATE_LIMIT_PAUSE = 30   # seconds to wait when all keys exhausted before retrying
MAX_ALL_KEYS_EXHAUSTED_RETRIES = 3  # stop after this many "all keys exhausted" events

SENTIMENT_PROMPT = """You are a sentiment and brand-safety analyst. Analyze each comment and return a JSON array.

For each comment, provide:
- "index": the 0-based index from the input list
- "sentiment_score": float from -1.0 (very negative) to 1.0 (very positive)
- "sentiment_label": one of "positive", "negative", "neutral", "mixed"
- "toxicity_score": float from 0.0 (safe) to 1.0 (very toxic)
- "brand_safety_flag": boolean, true if the comment contains brand-safety concerns (hate speech, slurs, threats, misinformation, controversial political statements)
- "emotional_intensity": float from 0.0 (calm) to 1.0 (highly emotional)

Return ONLY a valid JSON array. No explanation, no markdown.

Example output:
[{"index": 0, "sentiment_score": 0.8, "sentiment_label": "positive", "toxicity_score": 0.05, "brand_safety_flag": false, "emotional_intensity": 0.3}]

Comments to analyze:
"""


class CommentSentimentService:
    """Runs sentiment analysis on stored comments with automatic key rotation."""

    def __init__(self):
        self.groq = GroqInterface()

    def _parse_response_json_array(self, raw: str) -> list[dict]:
        """
        Parse LLM output into a JSON array.
        Handles common model formatting noise (code fences / trailing text).
        """
        text = (raw or "").strip()
        if not text:
            raise ValueError("LLM returned empty response.")

        # Strip markdown fences if present
        if text.startswith("```"):
            parts = text.split("```")
            if len(parts) >= 2:
                text = parts[1].strip()
            if text.startswith("json"):
                text = text[4:].strip()

        # Fast path for clean JSON
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass

        # Recovery path: parse first JSON value from the first '[' onwards,
        # ignoring any trailing prose or accidental extra tokens.
        decoder = json.JSONDecoder()
        start = text.find("[")
        while start != -1:
            try:
                parsed, _ = decoder.raw_decode(text[start:])
                if isinstance(parsed, list):
                    return parsed
            except json.JSONDecodeError:
                pass
            start = text.find("[", start + 1)

        raise ValueError("LLM output did not contain a valid JSON array.")

    def _mark_batch_failed(self, comments: list[dict], reason: str) -> None:
        """Mark a failed batch so it does not remain stuck in 'pending'."""
        if not comments:
            return

        ids = [c["id"] for c in comments if c.get("id") is not None]
        if not ids:
            return

        conn = sqlite3.connect(DB_PATH)
        try:
            placeholders = ",".join(["?"] * len(ids))
            conn.execute(
                f"UPDATE comments SET sentiment_status = 'failed' WHERE id IN ({placeholders})",
                ids,
            )
            conn.commit()
            logger.error(
                "  Marked %s comments as failed (%s) to avoid infinite reprocessing.",
                len(ids),
                reason,
            )
        except Exception as e:
            conn.rollback()
            logger.error(f"  Failed to mark comments as failed: {e}")
        finally:
            conn.close()

    def _analyze_batch(self, comments: list[dict]) -> list[dict]:
        """Send a batch of comments to the LLM for sentiment analysis."""
        comment_list = "\n".join(
            f"[{i}] {c['comment_text'][:500]}"
            for i, c in enumerate(comments)
        )

        try:
            raw = self.groq.send_prompt(SENTIMENT_PROMPT + comment_list)
        except Exception as e:
            raise RuntimeError(f"LLM error: {str(e)}")

        return self._parse_response_json_array(raw)

    def _process_batch(self, comments: list[tuple]) -> tuple[int, bool]:
        """
        Process a batch of comments: analyze via LLM, store results.
        comments is a list of (id, comment_id, video_id, comment_text) tuples.
        Returns (number_updated, all_keys_exhausted).
        """
        comment_dicts = [
            {"id": c[0], "comment_id": c[1], "video_id": c[2], "comment_text": c[3]}
            for c in comments
        ]

        try:
            results = self._analyze_batch(comment_dicts)
        except RuntimeError as e:
            error_str = str(e)
            if "All" in error_str and "rate-limited" in error_str:
                return 0, True  # all keys exhausted
            if "429" in error_str or "rate_limit" in error_str:
                return 0, True
            logger.error(f"  Batch analysis failed: {e}")
            return 0, False
        except ValueError as e:
            logger.error(f"  Batch analysis failed: {e}")
            self._mark_batch_failed(comment_dicts, "invalid_llm_json")
            return 0, False
        except Exception as e:
            logger.error(f"  Batch analysis failed: {e}")
            self._mark_batch_failed(comment_dicts, "unexpected_batch_error")
            return 0, False

        conn = sqlite3.connect(DB_PATH)
        updated = 0
        try:
            cursor = conn.cursor()
            for result in results:
                idx = result.get("index")
                if idx is None or idx >= len(comment_dicts):
                    continue

                comment = comment_dicts[idx]
                cursor.execute("""
                    UPDATE comments SET
                        sentiment_score = ?,
                        sentiment_label = ?,
                        toxicity_score = ?,
                        brand_safety_flag = ?,
                        emotional_intensity = ?,
                        sentiment_status = 'completed'
                    WHERE id = ?
                """, (
                    result.get("sentiment_score", 0.0),
                    result.get("sentiment_label", "neutral"),
                    result.get("toxicity_score", 0.0),
                    1 if result.get("brand_safety_flag") else 0,
                    result.get("emotional_intensity", 0.0),
                    comment["id"],
                ))
                updated += 1

            conn.commit()
            logger.info("  Batch persisted: %s/%s comments marked completed.", updated, len(comments))
            if updated < len(comments):
                logger.warning(
                    "  Batch result count mismatch: %s rows returned for %s input comments.",
                    updated,
                    len(comments),
                )
        except Exception as e:
            conn.rollback()
            logger.error(f"  DB error storing sentiment results: {e}")
        finally:
            conn.close()

        return updated, False

    # -------------------------------------------------------------------
    # Public methods
    # -------------------------------------------------------------------

    def analyze_pending_comments(self, batch_limit: int = 0) -> None:
        """
        Process comments with sentiment_status = 'pending'.

        - Only touches unscored comments (resumable — safe to run repeatedly)
        - GroqInterface auto-rotates API keys on 429 errors
        - When all keys are exhausted, pauses and retries up to 3 times
        - Optional batch_limit: max comments to process this run (0 = all)
        """
        conn = sqlite3.connect(DB_PATH)
        query = """
            SELECT id, comment_id, video_id, comment_text
            FROM comments
            WHERE sentiment_status = 'pending'
            AND comment_text IS NOT NULL AND comment_text != ''
            ORDER BY id
        """
        if batch_limit > 0:
            query += f" LIMIT {batch_limit}"

        pending = conn.execute(query).fetchall()
        conn.close()

        if not pending:
            logger.info("No pending comments for sentiment analysis.")
            print("No pending comments for sentiment analysis.")
            return

        start_time = time.time()
        total = len(pending)
        total_batches = (total + COMMENT_BATCH_SIZE - 1) // COMMENT_BATCH_SIZE
        num_keys = len(self.groq.keys)
        logger.info(
            "Starting sentiment analysis: %s comments in %s batches (%s API keys, batch_limit=%s).",
            total,
            total_batches,
            num_keys,
            batch_limit if batch_limit > 0 else "all",
        )
        print(f"Analyzing sentiment for {total} comments in {total_batches} batches ({num_keys} API keys available)...")
        if batch_limit > 0:
            print(f"  (Limited to {batch_limit} comments this run)")

        # Reset key rotation state for this run
        self.groq.reset_exhausted_keys()

        processed = 0
        all_keys_exhausted_count = 0

        for i in range(0, total, COMMENT_BATCH_SIZE):
            raise_if_cancelled()
            batch = pending[i:i + COMMENT_BATCH_SIZE]
            batch_num = (i // COMMENT_BATCH_SIZE) + 1
            pct = (batch_num / total_batches) * 100

            logger.info(
                "Batch %s/%s (%.1f%%): %s comments on %s.",
                batch_num,
                total_batches,
                pct,
                len(batch),
                self.groq._active_key_label,
            )

            print(f"  Batch {batch_num}/{total_batches} ({len(batch)} comments) [using {self.groq._active_key_label}]...")
            updated, all_exhausted = self._process_batch(batch)
            processed += updated

            if all_exhausted:
                all_keys_exhausted_count += 1
                logger.warning(
                    "All keys exhausted on batch %s/%s (attempt %s/%s).",
                    batch_num,
                    total_batches,
                    all_keys_exhausted_count,
                    MAX_ALL_KEYS_EXHAUSTED_RETRIES,
                )
                if all_keys_exhausted_count >= MAX_ALL_KEYS_EXHAUSTED_RETRIES:
                    logger.error(
                        "Stopping sentiment run after %s all-keys-exhausted events. Processed=%s, remaining~%s.",
                        MAX_ALL_KEYS_EXHAUSTED_RETRIES,
                        processed,
                        total - i - len(batch),
                    )
                    print(f"\n  ⛔ All {num_keys} API keys exhausted {MAX_ALL_KEYS_EXHAUSTED_RETRIES} times.")
                    print(f"  Stopping gracefully. {processed} comments scored so far.")
                    print(f"  Remaining: {total - i - len(batch)} comments still pending.")
                    print(f"  Run again later — it will resume from where it left off.")
                    break

                print(f"  ⚠ All keys exhausted (attempt {all_keys_exhausted_count}/{MAX_ALL_KEYS_EXHAUSTED_RETRIES}). Pausing {RATE_LIMIT_PAUSE}s then resetting keys...")
                sleep_with_cancel(RATE_LIMIT_PAUSE)
                self.groq.reset_exhausted_keys()
            else:
                all_keys_exhausted_count = 0  # reset on success
                logger.info(
                    "Batch %s/%s complete: updated=%s, cumulative=%s/%s.",
                    batch_num,
                    total_batches,
                    updated,
                    processed,
                    total,
                )
                sleep_with_cancel(REQUEST_DELAY)

        elapsed = time.time() - start_time
        conn = sqlite3.connect(DB_PATH)
        try:
            remaining_pending = conn.execute(
                "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'pending' AND comment_text IS NOT NULL AND comment_text != ''"
            ).fetchone()[0]
            failed_count = conn.execute(
                "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'failed'"
            ).fetchone()[0]
        finally:
            conn.close()

        logger.info(
            "Sentiment run finished in %.1fs: processed=%s/%s, remaining_pending=%s, failed=%s.",
            elapsed,
            processed,
            total,
            remaining_pending,
            failed_count,
        )
        print(f"Sentiment analysis complete: {processed}/{total} comments analyzed.")

    def compute_video_sentiment_aggregates(self) -> None:
        """
        Compute aggregate sentiment metrics per video from individual comment scores.
        Stores results in the video_comment_sentiment table.
        """
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS video_comment_sentiment (
                    video_id TEXT PRIMARY KEY,
                    total_comments INTEGER DEFAULT 0,
                    analyzed_comments INTEGER DEFAULT 0,
                    avg_sentiment REAL DEFAULT 0.0,
                    avg_toxicity REAL DEFAULT 0.0,
                    avg_emotional_intensity REAL DEFAULT 0.0,
                    positive_pct REAL DEFAULT 0.0,
                    negative_pct REAL DEFAULT 0.0,
                    neutral_pct REAL DEFAULT 0.0,
                    mixed_pct REAL DEFAULT 0.0,
                    brand_safety_flags INTEGER DEFAULT 0,
                    computed_at TEXT,
                    FOREIGN KEY (video_id) REFERENCES videos(video_id)
                )
            """)

            rows = conn.execute("""
                SELECT
                    c.video_id,
                    COUNT(*) as total,
                    COUNT(CASE WHEN c.sentiment_status = 'completed' THEN 1 END) as analyzed,
                    AVG(CASE WHEN c.sentiment_status = 'completed' THEN c.sentiment_score END) as avg_sent,
                    AVG(CASE WHEN c.sentiment_status = 'completed' THEN c.toxicity_score END) as avg_tox,
                    AVG(CASE WHEN c.sentiment_status = 'completed' THEN c.emotional_intensity END) as avg_emo,
                    SUM(CASE WHEN c.sentiment_label = 'positive' THEN 1 ELSE 0 END) as pos_count,
                    SUM(CASE WHEN c.sentiment_label = 'negative' THEN 1 ELSE 0 END) as neg_count,
                    SUM(CASE WHEN c.sentiment_label = 'neutral' THEN 1 ELSE 0 END) as neu_count,
                    SUM(CASE WHEN c.sentiment_label = 'mixed' THEN 1 ELSE 0 END) as mix_count,
                    SUM(CASE WHEN c.brand_safety_flag = 1 THEN 1 ELSE 0 END) as flags
                FROM comments c
                GROUP BY c.video_id
            """).fetchall()

            from datetime import datetime, timezone
            now = datetime.now(timezone.utc).isoformat()

            for row in rows:
                vid_id, total, analyzed = row[0], row[1], row[2]
                if analyzed == 0:
                    continue

                conn.execute("""
                    INSERT OR REPLACE INTO video_comment_sentiment
                    (video_id, total_comments, analyzed_comments, avg_sentiment, avg_toxicity,
                     avg_emotional_intensity, positive_pct, negative_pct, neutral_pct, mixed_pct,
                     brand_safety_flags, computed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    vid_id, total, analyzed,
                    round(row[3] or 0, 4),
                    round(row[4] or 0, 4),
                    round(row[5] or 0, 4),
                    round((row[6] or 0) / analyzed * 100, 1),
                    round((row[7] or 0) / analyzed * 100, 1),
                    round((row[8] or 0) / analyzed * 100, 1),
                    round((row[9] or 0) / analyzed * 100, 1),
                    row[10] or 0,
                    now,
                ))

            conn.commit()
            print(f"Computed sentiment aggregates for {len(rows)} videos.")

        except Exception as e:
            conn.rollback()
            logger.error(f"Error computing aggregates: {e}")
        finally:
            conn.close()

    def get_video_sentiment(self, video_id: str) -> dict:
        """Query aggregate sentiment for a specific video."""
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute(
                "SELECT * FROM video_comment_sentiment WHERE video_id = ?",
                (video_id,)
            ).fetchone()
            return dict(row) if row else {}
        finally:
            conn.close()

    def get_flagged_comments(self, video_id: str = None) -> list[dict]:
        """Get comments flagged for brand-safety concerns."""
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            if video_id:
                rows = conn.execute(
                    "SELECT * FROM comments WHERE brand_safety_flag = 1 AND video_id = ? ORDER BY toxicity_score DESC",
                    (video_id,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM comments WHERE brand_safety_flag = 1 ORDER BY toxicity_score DESC LIMIT 100"
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# Module-level convenience functions
# ---------------------------------------------------------------------------

def analyze_pending_comments(batch_limit: int = 0) -> None:
    service = CommentSentimentService()
    service.analyze_pending_comments(batch_limit)


def compute_video_sentiment_aggregates() -> None:
    service = CommentSentimentService()
    service.compute_video_sentiment_aggregates()
