from email.mime import text
from unittest import result

from flask import Flask, jsonify, request
from flask_cors import CORS
import sqlite3
from collection.services.VideosService import VideosService



def get_db():
    conn = sqlite3.connect("yip.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_app() -> Flask:
    app = Flask(__name__)
    videos_service = VideosService()

    CORS(app, resources={r"/api/*": {"origins": ["http://69.162.119.131:5173"]}})

    @app.get("/api/hello")
    def hello():
        return jsonify(message="Hello from the backend Flask on port 31337")

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")
    
    @app.get("/api/videos")
    def get_videos():
        conn = get_db()
        rows = conn.execute("SELECT * FROM videos").fetchall()
        return jsonify([dict(row) for row in rows])
    
    @app.route('/api/channels')
    def get_channels():
        conn = get_db()
        cur = conn.cursor()

        cur.execute("SELECT * FROM channels")
        rows = cur.fetchall()

        channels = [dict(row) for row in rows]

        conn.close()
        return jsonify(channels)
    
    @app.route('/api/claims')
    def get_claims():
        conn = sqlite3.connect('yip.db')
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        cur.execute("SELECT * FROM claims")
        rows = cur.fetchall()

        claims = [dict(row) for row in rows]

        conn.close()
        return jsonify(claims)
    
    @app.route('/api/narratives')
    def get_narratives():
        conn = sqlite3.connect('yip.db')
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        cur.execute("SELECT * FROM narratives")
        rows = cur.fetchall()

        narratives = [dict(row) for row in rows]

        conn.close()
        return jsonify(narratives)
    
    @app.route('/api/transcripts')
    def get_transcripts():
        conn = sqlite3.connect('yip.db')
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        cur.execute("SELECT * FROM transcripts")
        rows = cur.fetchall()

        transcripts = [dict(row) for row in rows]

        conn.close()
        return jsonify(transcripts)
    
    @app.route('/api/video/<video_id>')
    def get_video_details(video_id):
        conn = sqlite3.connect('yip.db')
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # Get video info
        cur.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,))
        video = cur.fetchone()
        if not video:
            conn.close()
            return jsonify({"error": "Video not found"}), 404

        video_data = dict(video)

        # Get channel info
        cur.execute("SELECT * FROM channels WHERE channel_id = ?", (video_data["channel_id"],))
        channel = cur.fetchone()
        video_data["channel"] = dict(channel) if channel else None

        # Get transcript chunks
        cur.execute("SELECT * FROM transcripts WHERE video_id = ? ORDER BY chunk_index", (video_id,))
        transcripts = cur.fetchall()
        video_data["transcripts"] = [dict(t) for t in transcripts]

        # Get claims
        cur.execute("SELECT * FROM claims WHERE video_id = ?", (video_id,))
        claims = cur.fetchall()
        claims_list = [dict(c) for c in claims]

        # For each claim, attach narratives
        for claim in claims_list:
            cur.execute("""
                SELECT narratives.*
                FROM narratives
                JOIN claim_narrative_map ON narratives.id = claim_narrative_map.narrative_id
                WHERE claim_narrative_map.claim_id = ?
            """, (claim["id"],))
            claim["narratives"] = [dict(n) for n in cur.fetchall()]

        video_data["claims"] = claims_list

        conn.close()
        return jsonify(video_data)
    
    @app.get("/api/process_video/<video_id>")
    def process_video(video_id):
        result = videos_service.process_video(video_id)
        return jsonify(result)
    
    @app.get("/api/query")
    def query():
        text = request.args.get("text", "").strip()
        if not text:
            return jsonify([])

        conn = get_db()
        cur = conn.cursor()

        # 1. Find matching claims
        cur.execute("""
            SELECT * FROM claims
            WHERE claim_text LIKE ?
        """, (f"%{text}%",))
        claim_rows = cur.fetchall()

        results = []

        for claim in claim_rows:
            claim_dict = dict(claim)

            # 2. Get video info
            cur.execute("SELECT * FROM videos WHERE video_id = ?", (claim["video_id"],))
            video = cur.fetchone()
            claim_dict["video"] = dict(video) if video else None

            # 3. Get channel info
            if video:
                cur.execute("SELECT * FROM channels WHERE channel_id = ?", (video["channel_id"],))
                channel = cur.fetchone()
                claim_dict["channel"] = dict(channel) if channel else None

            # 4. Get narratives for this claim
            cur.execute("""
                SELECT narratives.*
                FROM narratives
                JOIN claim_narrative_map ON narratives.id = claim_narrative_map.narrative_id
                WHERE claim_narrative_map.claim_id = ?
            """, (claim["id"],))
            claim_dict["narratives"] = [dict(n) for n in cur.fetchall()]

            results.append(claim_dict)

        conn.close()
        return jsonify(results)









    return app

if __name__ == "__main__":
    app = create_app()
    # Bind to 0.0.0.0 so the app will work on docker/container/vms
    app.run(host="0.0.0.0", port=31337, debug=True)
