import logging
import os
import sqlite3
from flask import Blueprint, jsonify, request
from app.database import get_db

logger = logging.getLogger(__name__)

narrative_search_bp = Blueprint("narrative_search", __name__)

CHROMA_PATH = os.path.join(os.path.dirname(__file__), '..', 'databases', 'chroma_db')

# ---------------------------------------------------------------------------
# ChromaDB client — initialized on-demand
# ---------------------------------------------------------------------------
_chroma_collection = None


def _get_chroma_collection():
    """
    Lazy-load ChromaDB collection. Returns None if ChromaDB is unavailable.
    This function attempts to connect on each call if the collection is not already loaded.
    """
    global _chroma_collection

    if _chroma_collection is not None:
        return _chroma_collection

    try:
        import chromadb
        from chromadb.utils import embedding_functions

        emb_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="all-MiniLM-L6-v2"
        )
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        _chroma_collection = client.get_or_create_collection(
            name="video_claims",
            embedding_function=emb_fn
        )
        logger.info("ChromaDB collection loaded successfully.")
        return _chroma_collection
    except Exception as e:
        logger.warning(f"ChromaDB unavailable, falling back to SQLite fuzzy search: {e}")
        _chroma_collection = None  # Ensure we retry next time
        return None


# ---------------------------------------------------------------------------
# SQLite fuzzy search using rapidfuzz for typo tolerance & partial matching
# ---------------------------------------------------------------------------

def _fuzzy_search_narratives(query_text: str, limit: int):
    """
    Search narratives in SQLite using rapidfuzz for fuzzy matching.
    Handles partial queries like "linus" matching "Linus Tech Tips",
    small typos like "narratve" matching "narrative", etc.
    """
    from rapidfuzz import fuzz, process

    conn = get_db()
    try:
        cur = conn.cursor()

        # Pull all narratives with their linked claims and videos
        cur.execute("""
                    SELECT
                        n.id, n.narrative_label, n.description, n.claims_involved, n.created_at,
                        GROUP_CONCAT(DISTINCT c.claim_text) as claim_texts,
                        GROUP_CONCAT(DISTINCT v.title) as video_titles,
                        GROUP_CONCAT(DISTINCT c.id) as claim_ids,
                        GROUP_CONCAT(DISTINCT v.video_id) as video_ids,
                        COUNT(DISTINCT c.id) as claim_count,
                        COUNT(DISTINCT v.video_id) as video_count,
                        AVG(c.sentiment) as avg_sentiment,
                        AVG(c.toxicity) as avg_toxicity
                    FROM narratives n
                             LEFT JOIN claim_narrative_map cnm ON n.id = cnm.narrative_id
                             LEFT JOIN claims c ON cnm.claim_id = c.id
                             LEFT JOIN videos v ON c.video_id = v.video_id
                    GROUP BY n.id
                    """)
        rows = cur.fetchall()

        if not rows:
            return []

        # Build searchable corpus: combine label + description + claim texts
        candidates = []
        for row in rows:
            row_dict = dict(row)
            searchable = " ".join(filter(None, [
                row_dict.get("narrative_label", ""),
                row_dict.get("description", ""),
                row_dict.get("claim_texts", ""),
                row_dict.get("video_titles", ""),
            ]))
            candidates.append((row_dict, searchable))

        # Use rapidfuzz to score all candidates against the query
        # WRatio handles partial matches, token reordering, and typos well
        searchable_strings = [c[1] for c in candidates]
        matches = process.extract(
            query_text,
            searchable_strings,
            scorer=fuzz.WRatio,
            limit=limit,
            score_cutoff=40  # minimum 40% similarity to include
        )

        results = []
        for match_text, score, idx in matches:
            row_dict = candidates[idx][0]

            # Parse claim_ids and video_ids from GROUP_CONCAT
            claim_ids = [int(cid) for cid in (row_dict.get("claim_ids") or "").split(",") if cid.strip().isdigit()]
            video_ids = [vid for vid in (row_dict.get("video_ids") or "").split(",") if vid.strip()]

            # Fetch individual claims with their video info
            claims_detail = []
            if claim_ids:
                placeholders = ",".join("?" * len(claim_ids))
                cur.execute(f"""
                    SELECT c.id, c.claim_text, c.sentiment, c.toxicity, c.timestamp,
                           v.title as video_title, v.video_id, v.view_count
                    FROM claims c
                    LEFT JOIN videos v ON c.video_id = v.video_id
                    WHERE c.id IN ({placeholders})
                """, claim_ids)
                for claim_row in cur.fetchall():
                    cd = dict(claim_row)
                    cd["sentiment"] = float(cd.get("sentiment") or 0)
                    cd["toxicity"] = float(cd.get("toxicity") or 0)
                    cd["view_count"] = int(cd.get("view_count") or 0)
                    claims_detail.append(cd)

            results.append({
                "narrative_id": row_dict["id"],
                "narrative_label": row_dict["narrative_label"],
                "description": row_dict.get("description", ""),
                "claims_involved": row_dict.get("claims_involved", 0),
                "created_at": row_dict.get("created_at", ""),
                "match_score": round(score / 100.0, 4),
                "claim_count": row_dict.get("claim_count", 0),
                "video_count": row_dict.get("video_count", 0),
                "avg_sentiment": round(float(row_dict.get("avg_sentiment") or 0), 4),
                "avg_toxicity": round(float(row_dict.get("avg_toxicity") or 0), 4),
                "claims": claims_detail,
                "video_ids": video_ids,
            })

        return results

    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------

@narrative_search_bp.post("/api/query/narrative_search")
def narrative_search():
    """
    POST /api/query/narrative_search

    Request body:
    {
        "query_text": "string (required)",
        "limit": 10  (optional, default 10, max 50)
    }

    Response:
    {
        "results": [...],
        "count": int,
        "search_method": "chroma" | "fuzzy"
    }

    Supports:
      - Semantic vector search via ChromaDB (when available)
      - Fuzzy text search via rapidfuzz (typo-tolerant, partial matches)
      - Falls back to fuzzy if ChromaDB is unavailable or empty
    """
    body = request.get_json(silent=True)

    if not body:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    query_text = body.get("query_text", "").strip()

    if not query_text:
        return jsonify({"error": "'query_text' is required and must be a non-empty string."}), 400

    if not isinstance(query_text, str):
        return jsonify({"error": "'query_text' must be a string."}), 400

    limit = body.get("limit", 10)
    if not isinstance(limit, int) or limit < 1:
        return jsonify({"error": "'limit' must be a positive integer."}), 400
    limit = min(limit, 50)

    try:
        # Attempt ChromaDB semantic search first
        collection = _get_chroma_collection()
        chroma_results = None

        if collection is not None:
            try:
                count = collection.count()
                logger.info(f"[NarrativeSearch] ChromaDB collection has {count} documents")
                if count > 0:
                    chroma_results = collection.query(
                        query_texts=[query_text],
                        n_results=min(limit, count)
                    )
                    logger.info(f"[NarrativeSearch] ChromaDB returned {len(chroma_results.get('ids', [[]])[0])} results")
                else:
                    logger.info("[NarrativeSearch] ChromaDB empty, falling back to fuzzy")
            except Exception as e:
                logger.warning(f"ChromaDB query failed, falling back to fuzzy: {e}")
        else:
            logger.info("[NarrativeSearch] ChromaDB not available, using fuzzy search")

        # If ChromaDB returned results, enrich them with SQLite data
        # NOTE: ChromaDB stores claim embeddings, so IDs are claim IDs.
        # We resolve claim → narrative via claim_narrative_map.
        if chroma_results and chroma_results.get("ids") and len(chroma_results["ids"][0]) > 0:
            conn = get_db()
            try:
                cur = conn.cursor()

                # Collect all unique narratives found through claims
                seen_narratives = {}  # narrative_id -> {narrative data + claims + score}

                for i in range(len(chroma_results["ids"][0])):
                    claim_id = chroma_results["ids"][0][i]
                    distance = chroma_results["distances"][0][i]
                    match_score = round(1.0 - min(distance, 1.0), 4)

                    if not claim_id or not str(claim_id).isdigit():
                        continue

                    # Find narratives linked to this claim
                    cur.execute("""
                                SELECT n.id, n.narrative_label, n.description, n.claims_involved, n.created_at
                                FROM narratives n
                                         JOIN claim_narrative_map cnm ON n.id = cnm.narrative_id
                                WHERE cnm.claim_id = ?
                                """, (int(claim_id),))
                    nar_rows = cur.fetchall()

                    # Get claim details
                    cur.execute("""
                                SELECT c.id, c.claim_text, c.sentiment, c.toxicity, c.timestamp,
                                       v.title as video_title, v.video_id, v.view_count
                                FROM claims c
                                         LEFT JOIN videos v ON c.video_id = v.video_id
                                WHERE c.id = ?
                                """, (int(claim_id),))
                    claim_row = cur.fetchone()
                    claim_detail = None
                    if claim_row:
                        cd = dict(claim_row)
                        cd["sentiment"] = float(cd.get("sentiment") or 0)
                        cd["toxicity"] = float(cd.get("toxicity") or 0)
                        cd["view_count"] = int(cd.get("view_count") or 0)
                        claim_detail = cd

                    for nar_row in nar_rows:
                        nar = dict(nar_row)
                        nar_id = nar["id"]

                        if nar_id not in seen_narratives:
                            # Get full claim and video counts
                            cur.execute("""
                                        SELECT COUNT(DISTINCT cnm.claim_id) as claim_count,
                                               COUNT(DISTINCT c.video_id) as video_count,
                                               AVG(c.sentiment) as avg_sentiment,
                                               AVG(c.toxicity) as avg_toxicity
                                        FROM claim_narrative_map cnm
                                                 JOIN claims c ON cnm.claim_id = c.id
                                        WHERE cnm.narrative_id = ?
                                        """, (nar_id,))
                            stats = dict(cur.fetchone())

                            seen_narratives[nar_id] = {
                                "narrative_id": nar_id,
                                "narrative_label": nar.get("narrative_label", ""),
                                "description": nar.get("description", ""),
                                "claims_involved": nar.get("claims_involved", 0),
                                "created_at": nar.get("created_at", ""),
                                "match_score": match_score,
                                "claim_count": stats.get("claim_count", 0),
                                "video_count": stats.get("video_count", 0),
                                "avg_sentiment": round(float(stats.get("avg_sentiment") or 0), 4),
                                "avg_toxicity": round(float(stats.get("avg_toxicity") or 0), 4),
                                "claims": [],
                                "video_ids": [],
                            }
                        else:
                            # Keep the best (highest) match score
                            if match_score > seen_narratives[nar_id]["match_score"]:
                                seen_narratives[nar_id]["match_score"] = match_score

                        if claim_detail:
                            if claim_detail not in seen_narratives[nar_id]["claims"]:
                                seen_narratives[nar_id]["claims"].append(claim_detail)
                            if claim_detail.get("video_id") and claim_detail["video_id"] not in seen_narratives[nar_id]["video_ids"]:
                                seen_narratives[nar_id]["video_ids"].append(claim_detail["video_id"])

                formatted = sorted(seen_narratives.values(), key=lambda x: x["match_score"], reverse=True)[:limit]
                logger.info(f"[NarrativeSearch] ChromaDB path found {len(formatted)} narratives from claims")

            finally:
                conn.close()

            # If ChromaDB found claims but no narrative mappings, fall back to fuzzy search
            if len(formatted) > 0:
                return jsonify({
                    "results": formatted,
                    "count": len(formatted),
                    "search_method": "chroma"
                }), 200
            else:
                logger.info("[NarrativeSearch] ChromaDB found claims but no narrative mappings, falling back to fuzzy")

        # Fallback: fuzzy search on SQLite narratives
        logger.info(f"[NarrativeSearch] Using fuzzy search for query: '{query_text}'")
        fuzzy_results = _fuzzy_search_narratives(query_text, limit)
        logger.info(f"[NarrativeSearch] Fuzzy search found {len(fuzzy_results)} results")

        return jsonify({
            "results": fuzzy_results,
            "count": len(fuzzy_results),
            "search_method": "fuzzy"
        }), 200

    except Exception as e:
        logger.exception("Error during narrative search")
        return jsonify({"error": "Internal server error during search.", "detail": str(e)}), 500