import os
import sys
import re
import json
import sqlite3
import logging
from flask import Flask, jsonify, request
from flask_cors import CORS
from app.helpers.ChannelAutoComplete import get_nearest_match

logger = logging.getLogger(__name__)

DATABASE_PATH = os.path.join(os.path.dirname(__file__), "databases", "yip.db")

# ---------------------------------------------------------------------------
# Ensure the api/ package is importable
# ---------------------------------------------------------------------------
BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)


def get_db():
    """Open a new database connection with row factory enabled."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------------------------------------------------------------------
# Lazy-loaded YouTube helpers (only initialized when YOUTUBE_API key exists)
# ---------------------------------------------------------------------------
_metadata_getter = None
_transcript_getter = None


def _get_metadata_getter():
    global _metadata_getter
    if _metadata_getter is None:
        api_key = os.getenv("YOUTUBE_API")
        if not api_key:
            return None
        from app.api.MetadataGetter import MetadataGetter
        _metadata_getter = MetadataGetter(api_key)
    return _metadata_getter


def _get_transcript_getter():
    global _transcript_getter
    if _transcript_getter is None:
        from app.api.TranscriptGetter import TranscriptGetter
        _transcript_getter = TranscriptGetter()
    return _transcript_getter


# ---------------------------------------------------------------------------
# Live-fetch: pull a channel from YouTube, store in DB, return channel dict
# ---------------------------------------------------------------------------

def _live_fetch_channel(identifier: str, conn):
    """
    Try to resolve and fetch a channel from the YouTube API.
    Inserts the channel + recent videos + transcripts into the local DB.
    Returns the channel dict, or None on failure.
    """
    mg = _get_metadata_getter()
    if mg is None:
        return None

    # --- Resolve channel ID ---
    channel_id = None
    channel_info = None

    # If it starts with UC and is long enough, try directly
    if identifier.startswith("UC") and len(identifier) >= 20:
        channel_info = mg.get_channel_info(identifier)
        if isinstance(channel_info, dict):
            channel_id = channel_info["channel_id"]

    # Try as a @handle or username
    if channel_id is None:
        try:
            handle = identifier if identifier.startswith("@") else f"@{identifier}"
            channel_id = mg.get_channel_id(handle)
        except (ValueError, Exception):
            pass

    # Try the raw identifier as a username
    if channel_id is None:
        try:
            channel_id = mg.get_channel_id(identifier)
        except (ValueError, Exception):
            pass

    if channel_id is None:
        return None

    # Fetch full channel info if we only have the ID so far
    if channel_info is None or not isinstance(channel_info, dict):
        channel_info = mg.get_channel_info(channel_id)
        if not isinstance(channel_info, dict):
            return None

    # --- Insert channel into DB ---
    cur = conn.cursor()
    cur.execute("SELECT channel_id FROM channels WHERE channel_id = ?", (channel_info["channel_id"],))
    if cur.fetchone() is None:
        cur.execute(
            "INSERT INTO channels (channel_id, name, description, subscriber_count, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                channel_info["channel_id"],
                channel_info["name"],
                channel_info.get("description", ""),
                channel_info.get("subscriber_count", 0),
                channel_info.get("created_at", ""),
            ),
        )

    # --- Fetch recent videos ---
    try:
        recent_videos = mg.get_n_recent_videos_from(channel_id, 10)
    except Exception as e:
        logger.warning(f"Failed to fetch videos for {channel_id}: {e}")
        recent_videos = []

    tg = _get_transcript_getter()

    for vid in recent_videos:
        vid_id = vid.get("video_id")
        if not vid_id:
            continue

        # Skip if already in DB
        cur.execute("SELECT video_id FROM videos WHERE video_id = ?", (vid_id,))
        if cur.fetchone() is not None:
            continue

        cur.execute(
            """INSERT INTO videos (video_id, channel_id, title, description, published_at, view_count, like_count, comment_count)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                vid_id,
                channel_info["channel_id"],
                vid.get("title", ""),
                vid.get("description", ""),
                vid.get("published_at", ""),
                vid.get("view_count", 0),
                0,  # like_count not in playlist response
                vid.get("comment_count", 0),
            ),
        )

        # Fetch transcript
        if tg:
            try:
                raw_transcript = tg.get_transcript(vid_id)
                if raw_transcript:
                    # Combine all segments into chunks (~500 chars each)
                    full_text = " ".join(seg.get("text", "") for seg in raw_transcript)
                    chunk_size = 500
                    chunks = [full_text[i:i + chunk_size] for i in range(0, len(full_text), chunk_size)]
                    for idx, chunk in enumerate(chunks):
                        cur.execute(
                            "INSERT INTO transcripts (video_id, text_chunk, chunk_index) VALUES (?, ?, ?)",
                            (vid_id, chunk, idx),
                        )
            except Exception as e:
                logger.warning(f"Failed to fetch transcript for {vid_id}: {e}")

    conn.commit()
    return channel_info


# ===========================================================================
# Flask App
# ===========================================================================

def create_app() -> Flask:
    app = Flask(__name__)

    allowed_origins = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173"
    ).split(",")

    CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    # ------------------------------------------------------------------
    # Simple list endpoints
    # ------------------------------------------------------------------

    @app.get("/api/videos")
    def get_videos():
        conn = get_db()
        try:
            rows = conn.execute("SELECT * FROM videos").fetchall()
            return jsonify([dict(row) for row in rows])
        finally:
            conn.close()

    @app.get("/api/channels")
    def get_channels():
        conn = get_db()
        try:
            rows = conn.execute("SELECT * FROM channels").fetchall()
            return jsonify([dict(row) for row in rows])
        finally:
            conn.close()

    @app.get("/api/claims")
    def get_claims():
        conn = get_db()
        try:
            rows = conn.execute("SELECT * FROM claims").fetchall()
            return jsonify([dict(row) for row in rows])
        finally:
            conn.close()

    @app.get("/api/narratives")
    def get_narratives():
        conn = get_db()
        try:
            rows = conn.execute("SELECT * FROM narratives").fetchall()
            return jsonify([dict(row) for row in rows])
        finally:
            conn.close()

    @app.get("/api/transcripts")
    def get_transcripts():
        conn = get_db()
        try:
            rows = conn.execute("SELECT * FROM transcripts").fetchall()
            return jsonify([dict(row) for row in rows])
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Detailed video view
    # ------------------------------------------------------------------

    @app.get("/api/video/<video_id>")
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

    # ------------------------------------------------------------------
    # POST /api/query — primary query endpoint (with live fetch)
    # ------------------------------------------------------------------

    @app.post("/api/query")
    def query_channel():
        """
        Accept a JSON body with a channel identifier.
        1. Check local DB first.
        2. If not found, live-fetch from YouTube API and store.
        3. Return nested channel -> videos[] -> claims[] -> narratives[].
        """
        body = request.get_json(silent=True)
        if not body:
            return jsonify({"error": "Request body must be valid JSON."}), 400

        channel_identifier = (
            body.get("channel_id", "").strip()
            or body.get("channel_url", "").strip()
            or body.get("query", "").strip()
        )

        if not channel_identifier:
            return jsonify({"error": "Provide a 'channel_id', 'channel_url', or 'query' field."}), 400

        if len(channel_identifier) > 512:
            return jsonify({"error": "Input too long."}), 400

        resolved_id = _resolve_channel_id(channel_identifier)

        conn = get_db()
        try:
            cur = conn.cursor()

            # --- Try local DB first ---
            cur.execute("SELECT * FROM channels WHERE channel_id = ?", (resolved_id,))
            channel_row = cur.fetchone()

            if not channel_row:
                cur.execute("SELECT * FROM channels WHERE name LIKE ?", (f"%{channel_identifier}%",))
                channel_row = cur.fetchone()

            # If no match, try to find the closest match using embeddings
            if not channel_row:
                logger.info(f"No direct match for '{channel_identifier}', finding nearest match...")
                nearest_match_name = get_nearest_match(channel_identifier)
                if nearest_match_name:
                    cur.execute("SELECT * FROM channels WHERE name = ?", (nearest_match_name,))
                    channel_row = cur.fetchone()

            # --- Not in DB: live-fetch from YouTube ---
            if not channel_row:
                logger.info(f"Channel '{channel_identifier}' not in DB, attempting live fetch...")
                fetched = _live_fetch_channel(channel_identifier, conn)

                if fetched and isinstance(fetched, dict):
                    cur.execute("SELECT * FROM channels WHERE channel_id = ?", (fetched["channel_id"],))
                    channel_row = cur.fetchone()

            if not channel_row:
                api_key = os.getenv("YOUTUBE_API")
                if not api_key:
                    return jsonify({
                        "error": f"No channel found for '{channel_identifier}'. "
                                 "Set YOUTUBE_API environment variable to enable live lookups."
                    }), 404
                return jsonify({"error": f"No channel found for '{channel_identifier}'."}), 404

            channel = dict(channel_row)
            channel["subscriber_count"] = _to_int(channel.get("subscriber_count"))

            # --- Videos ---
            cur.execute("SELECT * FROM videos WHERE channel_id = ? ORDER BY published_at DESC", (channel["channel_id"],))
            videos = [dict(v) for v in cur.fetchall()]

            for video in videos:
                video["view_count"] = _to_int(video.get("view_count"))
                video["like_count"] = _to_int(video.get("like_count"))
                video["comment_count"] = _to_int(video.get("comment_count"))

                cur.execute("SELECT * FROM claims WHERE video_id = ?", (video["video_id"],))
                claims = [dict(c) for c in cur.fetchall()]

                for claim in claims:
                    claim["sentiment"] = _to_float(claim.get("sentiment"))
                    claim["toxicity"] = _to_float(claim.get("toxicity"))

                    cur.execute(
                        "SELECT n.* FROM narratives n JOIN claim_narrative_map cnm ON n.id = cnm.narrative_id WHERE cnm.claim_id = ?",
                        (claim["id"],),
                    )
                    claim["narratives"] = [dict(n) for n in cur.fetchall()]

                video["claims"] = claims

            return jsonify({"channel": channel, "videos": videos}), 200

        except sqlite3.Error as exc:
            logger.exception("Database error in /api/query")
            return jsonify({"error": "Internal database error.", "detail": str(exc)}), 500
        except Exception as exc:
            logger.exception("Unexpected error in /api/query")
            return jsonify({"error": "An unexpected error occurred.", "detail": str(exc)}), 500
        finally:
            conn.close()

    return app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_channel_id(identifier: str) -> str:
    """Extract a channel ID from a URL or raw string."""
    m = re.search(r"youtube\.com/channel/([A-Za-z0-9_-]+)", identifier)
    if m:
        return m.group(1)

    m = re.search(r"youtube\.com/@([A-Za-z0-9_.-]+)", identifier)
    if m:
        return m.group(1)

    if identifier.startswith("UC") and len(identifier) >= 20:
        return identifier

    return identifier


def _to_int(val) -> int:
    if val is None:
        return 0
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0


def _to_float(val) -> float:
    if val is None:
        return 0.0
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=31337, debug=True)
