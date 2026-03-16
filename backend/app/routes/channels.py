from flask import Blueprint, jsonify
from app.database import get_db

channels_bp = Blueprint("channels", __name__)


@channels_bp.get("/api/channels")
def get_channels():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM channels").fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        conn.close()