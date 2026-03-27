import os
import re
import logging
import sqlite3
from flask import Blueprint, jsonify, request
from app.database import get_db

logger = logging.getLogger(__name__)

query_bp = Blueprint("query", __name__)

# ---------------------------------------------------------------------------
# Lazy-loaded YouTube helpers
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


def _live_fetch_channel(identifier: str, conn):
    mg = _get_metadata_getter()
    if mg is None:
        return None

    channel_id = None
    channel_info = None

    if identifier.startswith("UC") and len(identifier) >= 20:
        channel_info = mg.get_channel_info(identifier)
        if isinstance(channel_info, dict):
            channel_id = channel_info["channel_id"]

    if channel_id is None:
        try:
            handle = identifier if identifier.startswith("@") else f"@{identifier}"
            channel_id = mg.get_channel_id(handle)
        except (ValueError, Exception):
            pass

    if channel_id is None:
        try:
            channel_id = mg.get_channel_id(identifier)
        except (ValueError, Exception):
            pass

    if channel_id is None:
        return None

    if channel_info is None or not isinstance(channel_info, dict):
        channel_info = mg.get_channel_info(channel_id)
        if not isinstance(channel_info, dict):
            return None

    cur = conn.cursor()
    cur.execute("SELECT channel_id FROM channels WHERE channel_id = ?", (channel_info["channel_id"],))
    if cur.fetchone() is None:
        cur.execute(
            "INSERT INTO channels (channel_id, name, description, profile_picture_url, subscriber_count, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                channel_info["channel_id"],
                channel_info["name"],
                channel_info.get("description", ""),
                channel_info.get("profile_picture", ""),
                channel_info.get("subscriber_count", 0),
                channel_info.get("created_at", ""),
            ),
        )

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
                0,
                vid.get("comment_count", 0),
            ),
        )

        if tg:
            try:
                raw_transcript = tg.get_transcript(vid_id)
                if raw_transcript:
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


def _resolve_channel_id(identifier: str) -> str:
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


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@query_bp.post("/api/query")
def query_channel():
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

        cur.execute("SELECT * FROM channels WHERE channel_id = ?", (resolved_id,))
        channel_row = cur.fetchone()

        if not channel_row:
            cur.execute("SELECT * FROM channels WHERE name LIKE ?", (f"%{channel_identifier}%",))
            channel_row = cur.fetchone()

        if not channel_row:
            logger.info(f"No direct match for '{channel_identifier}', finding nearest match...")
            from app.helpers.ChannelAutoComplete import get_nearest_match
            nearest_match_name = get_nearest_match(channel_identifier)
            if nearest_match_name:
                cur.execute("SELECT * FROM channels WHERE name = ?", (nearest_match_name,))
                channel_row = cur.fetchone()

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

            # --- Comments (top 50 by likes for preview) ---
            cur.execute(
                "SELECT comment_text, author_name, like_count, sentiment_label, sentiment_score, toxicity_score, brand_safety_flag "
                "FROM comments WHERE video_id = ? ORDER BY like_count DESC LIMIT 50",
                (video["video_id"],),
            )
            video["comments"] = [dict(c) for c in cur.fetchall()]

            # --- Comment sentiment aggregate ---
            cur.execute(
                "SELECT * FROM video_comment_sentiment WHERE video_id = ?",
                (video["video_id"],),
            )
            sentiment_row = cur.fetchone()
            video["comment_sentiment"] = dict(sentiment_row) if sentiment_row else None

        return jsonify({"channel": channel, "videos": videos}), 200

    except sqlite3.Error as exc:
        logger.exception("Database error in /api/query")
        return jsonify({"error": "Internal database error.", "detail": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in /api/query")
        return jsonify({"error": "An unexpected error occurred.", "detail": str(exc)}), 500
    finally:
        conn.close()