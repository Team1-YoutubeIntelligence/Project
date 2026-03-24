from flask import Blueprint, jsonify
from app.database import get_db

narratives_bp = Blueprint("narratives", __name__)


@narratives_bp.get("/api/narratives")
def get_narratives():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM narratives").fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        conn.close()