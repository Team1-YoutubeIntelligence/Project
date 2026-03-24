from flask import Blueprint, jsonify
from app.database import get_db

claims_bp = Blueprint("claims", __name__)


@claims_bp.get("/api/claims")
def get_claims():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM claims").fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        conn.close()