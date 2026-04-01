from flask import Blueprint, jsonify
from app.database import get_db

transcripts_bp = Blueprint("transcripts", __name__)


@transcripts_bp.get("/api/transcripts")
def get_transcripts():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM transcripts").fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        conn.close()