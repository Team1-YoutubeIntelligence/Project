import logging
from flask import Blueprint, jsonify, request
import sys, os 
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))
from collection.services.NarrativeService import NarrativeService

logger = logging.getLogger(__name__)

narrative_search_bp = Blueprint("narrative_search", __name__)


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
                "narrative_id": 1,
                "narrative_label": "...",
                "description": "...",
                "distance": 0.15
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
        results = NarrativeService.search_narratives(query_text, limit)
        return jsonify({"results": results, "count": len(results)}), 200

    except Exception as e:
        logger.exception("Error during narrative search")
        return jsonify({"error": "Internal server error during search.", "detail": str(e)}), 500