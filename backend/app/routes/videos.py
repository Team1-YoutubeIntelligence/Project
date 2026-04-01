from flask import Blueprint, jsonify
from app.database import get_db

videos_bp = Blueprint("videos", __name__)


@videos_bp.get("/api/videos")
def get_videos():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM videos").fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        conn.close()


@videos_bp.get("/api/video/<video_id>")
def get_video_details(video_id):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,))
        video = cur.fetchone()
        if not video:
            return jsonify({"error": "Video not found"}), 404

        video_data = dict(video)

        cur.execute("SELECT * FROM channels WHERE channel_id = ?", (video_data["channel_id"],))
        channel = cur.fetchone()
        video_data["channel"] = dict(channel) if channel else None

        cur.execute("SELECT * FROM transcripts WHERE video_id = ? ORDER BY chunk_index", (video_id,))
        video_data["transcripts"] = [dict(t) for t in cur.fetchall()]

        cur.execute("SELECT * FROM claims WHERE video_id = ?", (video_id,))
        claims_list = [dict(c) for c in cur.fetchall()]
        for claim in claims_list:
            cur.execute(
                "SELECT n.* FROM narratives n JOIN claim_narrative_map cnm ON n.id = cnm.narrative_id WHERE cnm.claim_id = ?",
                (claim["id"],),
            )
            claim["narratives"] = [dict(n) for n in cur.fetchall()]

        video_data["claims"] = claims_list
        return jsonify(video_data)
    finally:
        conn.close()