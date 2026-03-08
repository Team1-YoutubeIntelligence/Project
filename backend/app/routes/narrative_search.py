import logging
import os
import sys
import chromadb
from chromadb.utils import embedding_functions
from flask import Blueprint, jsonify, request

logger = logging.getLogger(__name__)

narrative_search_bp = Blueprint("narrative_search", __name__)

CHROMA_PATH = os.path.join(os.path.dirname(__file__), '..', 'databases', 'chroma_db')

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
        "results": [
            {
                "narrative_id": "...",
                "distance": 0.15,
                "metadata": { "video_id": "..." }
            }
        ],
        "count": 1
    }
    """
    body = request.get_json(silent=True)

    # 400 - malformed JSON
    if not body:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    query_text = body.get("query_text", "").strip()

    # 400 - missing or empty query_text
    if not query_text:
        return jsonify({"error": "'query_text' is required and must be a non-empty string."}), 400

    if not isinstance(query_text, str):
        return jsonify({"error": "'query_text' must be a string."}), 400

    limit = body.get("limit", 10)
    if not isinstance(limit, int) or limit < 1:
        return jsonify({"error": "'limit' must be a positive integer."}), 400
    limit = min(limit, 50)

    try:
        emb_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="all-MiniLM-L6-v2"
        )
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        collection = client.get_or_create_collection(
            name="video_claims",
            embedding_function=emb_fn
        )

        results = collection.query(
            query_texts=[query_text],
            n_results=limit
        )

        formatted = []
        for i in range(len(results["ids"][0])):
            formatted.append({
                "narrative_id": results["ids"][0][i],
                "distance": round(results["distances"][0][i], 6),
                "metadata": results["metadatas"][0][i]
            })

        return jsonify({"results": formatted, "count": len(formatted)}), 200

    except Exception as e:
        logger.exception("Error during narrative search")
        return jsonify({"error": "Internal server error during search.", "detail": str(e)}), 500