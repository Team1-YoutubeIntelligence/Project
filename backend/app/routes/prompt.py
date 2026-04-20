import json
import logging
import sqlite3
import time
from flask import Blueprint, jsonify, request
from app.database import get_db

logger = logging.getLogger(__name__)

prompt_bp = Blueprint("prompt", __name__)

# ---------------------------------------------------------------------------
# Token Counting (Ported from Claims Service)
# ---------------------------------------------------------------------------

try:
    import tiktoken
    _encoding = tiktoken.get_encoding("cl100k_base")
    def count_tokens(text: str) -> int:
        return len(_encoding.encode(text))
except ImportError:
    def count_tokens(text: str) -> int:
        # Rough approximation: ~4 chars per token
        return len(text) // 4

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_NARRATIVES_PER_CREATOR = 20   # token management — cap before truncation
NER_MODEL                  = "openai/gpt-oss-20b" #CHANGE TO MODEL WE ARE USING---------------------
ANSWER_MODEL               = "openai/gpt-oss-20b" #CHANGE TO MODEL WE ARE USING---------------------
FUZZY_SCORE_CUTOFF         = 55   # minimum rapidfuzz WRatio score to accept a match

#TPM Parity constants
TPM_LIMIT = 8000
MAX_RETRIES = 5
RETRY_WAIT_ON_429 = 30

# Global usage log to track TPM across multiple requests in this process
# Format: list of (timestamp, token_count)
token_usage_log = []

# ---------------------------------------------------------------------------
# Groq helper — lazy-loaded so import errors surface clearly
# ---------------------------------------------------------------------------


_groq_client = None

def _get_groq():
    global _groq_client
    if _groq_client is None:
        from Config import GROQ_API
        from groq import Groq
        if not GROQ_API:
            raise RuntimeError("GROQ_API_KEY is not set in environment variables.")
        _groq_client = Groq(api_key=GROQ_API)
    return _groq_client


def _groq_chat(messages: list[dict], model: str = ANSWER_MODEL, max_tokens: int = 1024) -> str:
    client = _get_groq()

    #Estimate token usage for request and Combine content of all messages to estimate input tokens
    combined_content = "".join([m.get("content", "") for m in messages])
    input_tokens = count_tokens(combined_content)
    total_estimated_tokens = input_tokens + max_tokens

    while True:
        now = time.time()
        cutoff = now - 60
        #Prune old entries
        global token_usage_log
        token_usage_log[:] = [(ts, tokens) for ts, tokens in token_usage_log if ts > cutoff]
        tokens_used = sum(tokens for _, tokens in token_usage_log)

        if tokens_used + total_estimated_tokens <= TPM_LIMIT:
            break
        wait_step = 5
        logger.info(f"TPM limit reached ({tokens_used}/{TPM_LIMIT}). Waiting {wait_step}s...")
        time.sleep(wait_step)

    for attempt in range (MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.3,
            )

            token_usage_log.append((time.time(), total_estimated_tokens))
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            error_str = str(e).lower()
            #catch 429 or general Rate Limit strings used in your claims service
            is_rate_limit = "rate" in error_str or "429" in error_str or "exhausted" in error_str

            if is_rate_limit and attempt < MAX_RETRIES - 1:
                logger.warning(f"AI Insight hit 429. Attempt {attempt+1}/{MAX_RETRIES}. Waiting {RETRY_WAIT_ON_429}s...")
                time.sleep(RETRY_WAIT_ON_429)
                continue
            else:
                logger.error(f"LLM Call failed: {e}")
                raise RuntimeError(f"AI Insight request failed: {str(e)}")


# ---------------------------------------------------------------------------
# Step 1 — Entity Extraction (NER)
# ---------------------------------------------------------------------------

def _extract_creator_names(query: str) -> list[str]:
    """
    Ask the LLM to extract YouTube creator names/handles from the query.
    Returns a list of strings (may be empty).
    """
    system = (
        "You are a named-entity recognition system. "
        "Your only job is to extract YouTube creator names or channel handles from the user's text. "
        "Return ONLY a valid JSON array of strings — no explanation, no markdown, no extra text. "
        "Example: [\"MrBeast\", \"Linus Tech Tips\"]. "
        "If no creators are mentioned, return []."
    )
    user = f"Extract all YouTube creator names or handles from this text:\n\n{query}"

    raw = _groq_chat(
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        model=NER_MODEL,
        max_tokens=256,
    )

    # Parse JSON array from response
    try:
        # Strip any accidental markdown fences
        cleaned = raw.strip().strip("```json").strip("```").strip()
        names = json.loads(cleaned)
        if isinstance(names, list):
            return [str(n).strip() for n in names if str(n).strip()]
    except (json.JSONDecodeError, ValueError):
        logger.warning(f"NER response was not valid JSON: {raw!r}")

    return []


# ---------------------------------------------------------------------------
# Step 2 — Creator Mapping (fuzzy match against channels table)
# ---------------------------------------------------------------------------

def _map_creators_to_channels(names: list[str], conn) -> tuple[list[dict], list[str]]:
    """
    Fuzzy-match extracted names against the channels table.

    Returns:
        matched   — list of {name, channel_id, channel_name} dicts
        not_found — list of extracted names that had no DB match
    """
    from rapidfuzz import fuzz, process

    cur = conn.cursor()
    cur.execute("SELECT channel_id, name FROM channels")
    rows = cur.fetchall()

    if not rows:
        return [], names

    channel_names = [row["name"] for row in rows]
    channel_map   = {row["name"]: row["channel_id"] for row in rows}

    matched   = []
    not_found = []

    for name in names:
        result = process.extractOne(
            name,
            channel_names,
            scorer=fuzz.WRatio,
            score_cutoff=FUZZY_SCORE_CUTOFF,
        )
        if result:
            best_name, score, _ = result
            matched.append({
                "extracted_name":  name,
                "channel_id":      channel_map[best_name],
                "channel_name":    best_name,
                "match_score":     round(score / 100.0, 3),
            })
        else:
            not_found.append(name)

    return matched, not_found


# ---------------------------------------------------------------------------
# Step 3 — Context Assembly
# ---------------------------------------------------------------------------

def _fetch_narratives_for_channel(channel_id: str, query: str, conn) -> list[dict]:
    """
    Fetch narratives linked to a channel's claims.
    If > MAX_NARRATIVES_PER_CREATOR, rank by claim count (proxy for relevance)
    and truncate — token management per acceptance criteria.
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

    rows = cur.fetchall()
    narratives = [dict(r) for r in rows]

    # Token management: truncate if over limit
    if len(narratives) > MAX_NARRATIVES_PER_CREATOR:
        logger.info(
            f"Channel {channel_id} has {len(narratives)} narratives — "
            f"truncating to top {MAX_NARRATIVES_PER_CREATOR} by claim count."
        )
        narratives = narratives[:MAX_NARRATIVES_PER_CREATOR]

    return narratives


def _build_context_block(matched: list[dict], query: str, conn) -> str:
    """
    Build the structured context string to inject into the LLM system prompt.
    Format per acceptance criteria:
        Creator: [Name]
        Narratives: [list of summaries]
    """
    blocks = []

    for creator in matched:
        narratives = _fetch_narratives_for_channel(creator["channel_id"], query, conn)

        if not narratives:
            blocks.append(
                f"Creator: {creator['channel_name']}\n"
                f"Narratives: No narrative data available for this creator yet."
            )
            continue

        nar_lines = []
        for n in narratives:
            label       = n.get("narrative_label", "Unnamed")
            description = n.get("description") or "No description."
            claim_count = n.get("claim_count", 0)
            avg_sent    = round(float(n.get("avg_sentiment") or 0), 2)
            avg_tox     = round(float(n.get("avg_toxicity") or 0), 2)
            nar_lines.append(
                f"  - {label}: {description} "
                f"(claims: {claim_count}, avg sentiment: {avg_sent}, avg toxicity: {avg_tox})"
            )

        blocks.append(
            f"Creator: {creator['channel_name']}\n"
            f"Narratives:\n" + "\n".join(nar_lines)
        )

    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------
# Step 4 — RAG-Augmented Final Answer
# ---------------------------------------------------------------------------

def _generate_answer(query: str, context_block: str, not_found: list[str]) -> str:
    """
    Call the LLM with the assembled context to generate a grounded answer.
    """
    # Build hallucination guard notice
    guard = ""
    if not_found:
        names_str = ", ".join(f'"{n}"' for n in not_found)
        guard = (
            f"\n\nNOTE: The following creator(s) were mentioned in the query but are NOT in the database: "
            f"{names_str}. You must inform the user about this and do not speculate about them."
        )

    system = (
        "You are a brand safety analyst assistant. "
        "You have been given structured narrative data retrieved from a database about YouTube creators. "
        "Use ONLY the provided context to answer the user's question. "
        "Do not invent or hallucinate information about creators not in the context. "
        "If a creator is missing from the context, explicitly tell the user you don't have data for them yet."
        + guard
    )

    user = (
        f"Context:\n{context_block}\n\n"
        f"User question: {query}"
    ) if context_block else (
        f"User question: {query}\n\n"
        f"Note: No narrative data was found in the database for the creators mentioned."
    )

    return _groq_chat(
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        model=ANSWER_MODEL,
        max_tokens=1024,
    )


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------

@prompt_bp.post("/api/prompt")
def prompt_query():
    """
    POST /api/prompt

    Request body:
    {
        "query": "Is MrBeast a good fit for Nike?"
    }

    Response:
    {
        "answer":      "string — LLM response grounded in DB narratives",
        "creators": {
            "matched":    [ { extracted_name, channel_id, channel_name, match_score } ],
            "not_found":  [ "Name1", "Name2" ]
        },
        "query": "original query string"
    }
    """
    body = request.get_json(silent=True)
    if not body:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    query = (body.get("query") or "").strip()
    if not query:
        return jsonify({"error": "'query' is required and must be a non-empty string."}), 400

    if len(query) > 2000:
        return jsonify({"error": "Query too long. Maximum 2000 characters."}), 400

    conn = get_db()
    try:
        # Step 1 — NER
        logger.info(f"[Prompt] Extracting creator names from: {query!r}")
        extracted_names = _extract_creator_names(query)
        logger.info(f"[Prompt] Extracted names: {extracted_names}")

        # Step 2 — Creator mapping
        matched, not_found = _map_creators_to_channels(extracted_names, conn)
        logger.info(f"[Prompt] Matched: {[m['channel_name'] for m in matched]}, Not found: {not_found}")

        # Step 3 — Context assembly
        context_block = _build_context_block(matched, query, conn) if matched else ""

        # Step 4 — RAG-augmented answer
        answer = _generate_answer(query, context_block, not_found)

        return jsonify({
            "answer": answer,
            "creators": {
                "matched":   matched,
                "not_found": not_found,
            },
            "query": query,
        }), 200

    except RuntimeError as exc:
        # Groq API errors (missing key, rate limit, etc.)
        logger.error(f"[Prompt] Groq error: {exc}")
        return jsonify({"error": str(exc)}), 429

    except Exception as exc:
        logger.exception("[Prompt] Unexpected error")
        return jsonify({"error": "An unexpected error occurred.", "detail": str(exc)}), 500

    finally:
        conn.close()