import logging
import os
import sqlite3
from flask import Blueprint, jsonify, request
from app.database import get_db

logger = logging.getLogger(__name__)

narrative_search_bp = Blueprint("narrative_search", __name__)

CHROMA_PATH = os.path.join(os.path.dirname(__file__), '..', 'databases', 'chroma_db')

# ---------------------------------------------------------------------------
# Cached ChromaDB client — initialized once, reused across requests
# ---------------------------------------------------------------------------
_chroma_collection = None
_chroma_available = None


def _get_chroma_collection():
    """Lazy-load ChromaDB collection. Returns None if ChromaDB is unavailable."""
    global _chroma_collection, _chroma_available

    if _chroma_available is False:
        return None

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
        _chroma_available = True
        logger.info("ChromaDB collection loaded successfully.")
        return _chroma_collection
    except Exception as e:
        _chroma_available = False
        logger.warning(f"ChromaDB unavailable, falling back to SQLite fuzzy search: {e}")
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
                if count > 0:
                    chroma_results = collection.query(
                        query_texts=[query_text],
                        n_results=min(limit, count)
                    )
            except Exception as e:
                logger.warning(f"ChromaDB query failed, falling back to fuzzy: {e}")

        # If ChromaDB returned results, enrich them with SQLite data
        if chroma_results and chroma_results.get("ids") and len(chroma_results["ids"][0]) > 0:
            formatted = []
            conn = get_db()
            try:
                cur = conn.cursor()
                for i in range(len(chroma_results["ids"][0])):
                    entry = {
                        "narrative_id": chroma_results["ids"][0][i],
                        "distance": round(chroma_results["distances"][0][i], 6),
                        "match_score": round(1.0 - min(chroma_results["distances"][0][i], 1.0), 4),
                        "metadata": chroma_results["metadatas"][0][i] if chroma_results.get("metadatas") else {},
                    }

                    # Try to enrich with SQLite narrative data
                    nar_id = entry["narrative_id"]
                    if nar_id and str(nar_id).isdigit():
                        cur.execute("SELECT * FROM narratives WHERE id = ?", (int(nar_id),))
                        nar_row = cur.fetchone()
                        if nar_row:
                            nar = dict(nar_row)
                            entry["narrative_label"] = nar.get("narrative_label", "")
                            entry["description"] = nar.get("description", "")
                            entry["created_at"] = nar.get("created_at", "")

                    formatted.append(entry)
            finally:
                conn.close()

            return jsonify({
                "results": formatted,
                "count": len(formatted),
                "search_method": "chroma"
            }), 200

        # Fallback: fuzzy search on SQLite narratives
        fuzzy_results = _fuzzy_search_narratives(query_text, limit)

        return jsonify({
            "results": fuzzy_results,
            "count": len(fuzzy_results),
            "search_method": "fuzzy"
        }), 200

    except Exception as e:
        logger.exception("Error during narrative search")
        return jsonify({"error": "Internal server error during search.", "detail": str(e)}), 500