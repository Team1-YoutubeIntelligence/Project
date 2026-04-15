"""
Creator Summary route — generates and caches an AI overview of a creator
based on their aggregated narratives.

GET  /api/channels/<channel_id>/summary          — return cached or generate
POST /api/channels/<channel_id>/summary/refresh   — force regeneration
"""

import json
import logging
import sqlite3
from flask import Blueprint, jsonify, request
from app.database import get_db

logger = logging.getLogger(__name__)

creator_summary_bp = Blueprint("creator_summary", __name__)

# Regenerate summary when the creator has gained this many new narratives
# since the last generation.  Keeps costs low while staying reasonably fresh.
REGEN_THRESHOLD = 5

# ---------------------------------------------------------------------------
# Groq helper — reuses the same lazy pattern as prompt.py
# ---------------------------------------------------------------------------

_groq = None


def _get_groq():
    global _groq
    if _groq is None:
        from app.api.GroqInterface import GroqInterface
        _groq = GroqInterface()
    return _groq


# ---------------------------------------------------------------------------
# Narrative aggregation
# ---------------------------------------------------------------------------

def _fetch_creator_narratives(channel_id: str, conn) -> list[dict]:
    """
    Fetch all global narratives associated with a creator via the
    claims → claim_narrative_map → narratives join path.
    Returns dicts with id, narrative_label, description, claim_count,
    avg_sentiment, avg_toxicity.
    """
    cur = conn.cursor()
    cur.execute("""
        SELECT
            n.id,
            n.narrative_label,
            n.description,
            COUNT(DISTINCT cnm.claim_id) AS claim_count,
            AVG(c.sentiment)             AS avg_sentiment,
            AVG(c.toxicity)              AS avg_toxicity
        FROM narratives n
        JOIN claim_narrative_map cnm ON n.id = cnm.narrative_id
        JOIN claims c                ON cnm.claim_id = c.id
        JOIN videos v                ON c.video_id = v.video_id
        WHERE v.channel_id = ?
        GROUP BY n.id
        ORDER BY claim_count DESC
    """, (channel_id,))
    return [dict(r) for r in cur.fetchall()]


# ---------------------------------------------------------------------------
# LLM synthesis
# ---------------------------------------------------------------------------

SYNTHESIS_PROMPT = """You are a media analyst. Given the following narrative data extracted from a YouTube creator's videos, produce a concise "Quick Glance" creator summary.

NARRATIVES:
{narratives_block}

INSTRUCTIONS:
1. Write a summary paragraph (50-75 words) describing the creator's main areas of focus, recurring stances, and overall tone.
2. Then list exactly 3 "Key Themes" as short labels (3-6 words each).

FORMAT YOUR RESPONSE AS JSON ONLY — no markdown, no explanation:
{{
  "summary": "...",
  "themes": ["Theme 1", "Theme 2", "Theme 3"]
}}"""


def _build_narratives_block(narratives: list[dict]) -> str:
    lines = []
    for n in narratives[:30]:  # cap at 30 to stay within token budget
        label = n.get("narrative_label", "Unnamed")
        desc = n.get("description") or "No description."
        count = n.get("claim_count", 0)
        sent = round(float(n.get("avg_sentiment") or 0), 2)
        tox = round(float(n.get("avg_toxicity") or 0), 2)
        lines.append(f"- {label}: {desc} (claims: {count}, sentiment: {sent}, toxicity: {tox})")
    return "\n".join(lines)


def _generate_summary(narratives: list[dict]) -> dict:
    """
    Call the LLM to synthesize a creator summary from narrative data.
    Returns {"summary": str, "themes": [str, str, str]}.
    """
    block = _build_narratives_block(narratives)
    prompt = SYNTHESIS_PROMPT.format(narratives_block=block)

    raw = _get_groq().send_prompt(prompt)

    # Parse JSON from response
    cleaned = raw.strip().strip("```json").strip("```").strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning(f"Creator summary LLM response was not valid JSON: {raw[:300]}")
        # Fallback: use raw text as summary
        parsed = {"summary": cleaned[:300], "themes": []}

    return {
        "summary": parsed.get("summary", "")[:500],
        "themes": (parsed.get("themes") or [])[:3],
    }


# ---------------------------------------------------------------------------
# Cache read / write
# ---------------------------------------------------------------------------

def _get_cached_summary(channel_id: str, conn) -> dict | None:
    cur = conn.cursor()
    cur.execute("SELECT * FROM creator_summaries WHERE channel_id = ?", (channel_id,))
    row = cur.fetchone()
    if row is None:
        return None
    return dict(row)


def _upsert_summary(channel_id: str, summary: str, themes: list[str],
                     narrative_ids: list[int], narrative_count: int, conn):
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO creator_summaries (channel_id, summary_text, themes, narrative_ids, narrative_count_at, last_updated)
        VALUES (?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(channel_id) DO UPDATE SET
            summary_text       = excluded.summary_text,
            themes             = excluded.themes,
            narrative_ids      = excluded.narrative_ids,
            narrative_count_at = excluded.narrative_count_at,
            last_updated       = excluded.last_updated
    """, (
        channel_id,
        summary,
        json.dumps(themes),
        json.dumps(narrative_ids),
        narrative_count,
    ))
    conn.commit()


# ---------------------------------------------------------------------------
# Core logic: get-or-generate
# ---------------------------------------------------------------------------

def _get_or_generate_summary(channel_id: str, conn, force: bool = False) -> dict:
    """
    Returns the summary dict. Generates a new one if:
    - No cached summary exists, OR
    - force=True, OR
    - Narrative count has grown by >= REGEN_THRESHOLD since last generation.
    """
    narratives = _fetch_creator_narratives(channel_id, conn)
    current_count = len(narratives)

    if current_count == 0:
        return {
            "channel_id": channel_id,
            "summary_text": "No narrative data available for this creator yet.",
            "themes": [],
            "narrative_ids": [],
            "narrative_count_at": 0,
            "last_updated": None,
            "source": "none",
        }

    cached = _get_cached_summary(channel_id, conn)

    if cached and not force:
        cached_count = cached.get("narrative_count_at", 0)
        if current_count - cached_count < REGEN_THRESHOLD:
            # Cache is fresh enough
            result = dict(cached)
            try:
                result["themes"] = json.loads(result.get("themes") or "[]")
            except (json.JSONDecodeError, TypeError):
                result["themes"] = []
            try:
                result["narrative_ids"] = json.loads(result.get("narrative_ids") or "[]")
            except (json.JSONDecodeError, TypeError):
                result["narrative_ids"] = []
            result["source"] = "cache"
            return result

    # Generate new summary
    logger.info(f"Generating creator summary for {channel_id} ({current_count} narratives)")
    generated = _generate_summary(narratives)
    narrative_ids = [n["id"] for n in narratives[:30]]

    _upsert_summary(
        channel_id,
        generated["summary"],
        generated["themes"],
        narrative_ids,
        current_count,
        conn,
    )

    # Re-read to get the last_updated timestamp from DB
    fresh = _get_cached_summary(channel_id, conn)
    result = dict(fresh) if fresh else {
        "channel_id": channel_id,
        "summary_text": generated["summary"],
        "themes": generated["themes"],
        "narrative_ids": narrative_ids,
        "narrative_count_at": current_count,
        "last_updated": None,
    }

    try:
        result["themes"] = json.loads(result["themes"]) if isinstance(result["themes"], str) else result["themes"]
    except (json.JSONDecodeError, TypeError):
        result["themes"] = []
    try:
        result["narrative_ids"] = json.loads(result["narrative_ids"]) if isinstance(result["narrative_ids"], str) else result["narrative_ids"]
    except (json.JSONDecodeError, TypeError):
        result["narrative_ids"] = []

    result["source"] = "generated"
    return result


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@creator_summary_bp.get("/api/channels/<channel_id>/summary")
def get_creator_summary(channel_id: str):
    """
    Return the AI-generated creator summary (cached or freshly generated).
    """
    conn = get_db()
    try:
        # Verify channel exists
        cur = conn.cursor()
        cur.execute("SELECT channel_id FROM channels WHERE channel_id = ?", (channel_id,))
        if cur.fetchone() is None:
            return jsonify({"error": f"Channel '{channel_id}' not found."}), 404

        # Ensure table exists (auto-migration for dev convenience)
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS creator_summaries (
                channel_id          TEXT PRIMARY KEY,
                summary_text        TEXT NOT NULL,
                themes              TEXT,
                narrative_ids       TEXT,
                narrative_count_at  INTEGER NOT NULL DEFAULT 0,
                last_updated        TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (channel_id) REFERENCES channels(channel_id) ON DELETE CASCADE
            );
        """)

        result = _get_or_generate_summary(channel_id, conn)
        return jsonify(result), 200

    except RuntimeError as exc:
        logger.error(f"[CreatorSummary] LLM error: {exc}")
        return jsonify({"error": str(exc)}), 503
    except sqlite3.Error as exc:
        logger.exception("[CreatorSummary] Database error")
        return jsonify({"error": "Internal database error.", "detail": str(exc)}), 500
    except Exception as exc:
        logger.exception("[CreatorSummary] Unexpected error")
        return jsonify({"error": "An unexpected error occurred.", "detail": str(exc)}), 500
    finally:
        conn.close()


@creator_summary_bp.post("/api/channels/<channel_id>/summary/refresh")
def refresh_creator_summary(channel_id: str):
    """
    Force-regenerate the creator summary.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT channel_id FROM channels WHERE channel_id = ?", (channel_id,))
        if cur.fetchone() is None:
            return jsonify({"error": f"Channel '{channel_id}' not found."}), 404

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS creator_summaries (
                channel_id          TEXT PRIMARY KEY,
                summary_text        TEXT NOT NULL,
                themes              TEXT,
                narrative_ids       TEXT,
                narrative_count_at  INTEGER NOT NULL DEFAULT 0,
                last_updated        TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (channel_id) REFERENCES channels(channel_id) ON DELETE CASCADE
            );
        """)

        result = _get_or_generate_summary(channel_id, conn, force=True)
        return jsonify(result), 200

    except RuntimeError as exc:
        logger.error(f"[CreatorSummary] LLM error: {exc}")
        return jsonify({"error": str(exc)}), 503
    except Exception as exc:
        logger.exception("[CreatorSummary] Unexpected error")
        return jsonify({"error": "An unexpected error occurred.", "detail": str(exc)}), 500
    finally:
        conn.close()