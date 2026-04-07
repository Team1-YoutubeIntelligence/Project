from flask import Blueprint, jsonify
from app.database import get_db

health_bp = Blueprint("health", __name__)


@health_bp.get("/api/health")
def health():
    return jsonify(status="ok")

@health_bp.get("/api/worker-status")
def worker_status():
    """
    Endpoint for the Admin UI to check the background worker's status.
    Reads the current state from the system_status table.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT status, last_run FROM system_status WHERE id = 1")
        row = cur.fetchone()

        if row:
            return jsonify({"status": row["status"], "last_run": row["last_run"]}), 200
        return jsonify({"status": "UNKNOWN", "last_run": None}), 200
    except Exception as e:
        return jsonify({"error": "Failed to fetch worker status.", "detail": str(e)}), 500
    
    finally:
        conn.close()


