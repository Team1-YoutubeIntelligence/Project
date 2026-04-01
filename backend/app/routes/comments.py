from flask import Blueprint, jsonify, request
from app.database import get_db

comments_bp = Blueprint("comments", __name__)


@comments_bp.get("/api/comments")
def get_comments():
    """Get all comments, optionally filtered by video_id or sentiment_status."""
    conn = get_db()
    try:
        video_id = request.args.get("video_id")
        status = request.args.get("status")
        limit = min(int(request.args.get("limit", 100)), 500)

        query = "SELECT * FROM comments WHERE 1=1"
        params = []

        if video_id:
            query += " AND video_id = ?"
            params.append(video_id)

        if status:
            query += " AND sentiment_status = ?"
            params.append(status)

        query += " ORDER BY sort_rank ASC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        conn.close()


@comments_bp.get("/api/video/<video_id>/comments")
def get_video_comments(video_id):
    """Get all comments for a specific video."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM comments WHERE video_id = ? ORDER BY sort_rank ASC",
            (video_id,)
        ).fetchall()

        if not rows:
            return jsonify({"comments": [], "count": 0})

        comments = [dict(row) for row in rows]
        return jsonify({"comments": comments, "count": len(comments)})
    finally:
        conn.close()


@comments_bp.get("/api/video/<video_id>/comment_sentiment")
def get_video_comment_sentiment(video_id):
    """Get aggregate comment sentiment for a video."""
    conn = get_db()
    try:
        # Get aggregate from precomputed table
        agg = conn.execute(
            "SELECT * FROM video_comment_sentiment WHERE video_id = ?",
            (video_id,)
        ).fetchone()

        # Get individual comment breakdowns
        comments = conn.execute("""
                                SELECT comment_text, sentiment_score, sentiment_label, toxicity_score,
                                       brand_safety_flag, emotional_intensity, like_count, author_name
                                FROM comments
                                WHERE video_id = ? AND sentiment_status = 'completed'
                                ORDER BY like_count DESC
                                    LIMIT 50
                                """, (video_id,)).fetchall()

        # Get flagged comments
        flagged = conn.execute("""
                               SELECT comment_text, toxicity_score, author_name, like_count
                               FROM comments
                               WHERE video_id = ? AND brand_safety_flag = 1
                               ORDER BY toxicity_score DESC
                               """, (video_id,)).fetchall()

        return jsonify({
            "aggregate": dict(agg) if agg else None,
            "top_comments": [dict(c) for c in comments],
            "flagged_comments": [dict(f) for f in flagged],
        })
    except Exception:
        return jsonify({
            "aggregate": None,
            "top_comments": [],
            "flagged_comments": [],
        })
    finally:
        conn.close()


@comments_bp.get("/api/comments/stats")
def get_comment_stats():
    """Get overall comment collection statistics."""
    conn = get_db()
    try:
        total_videos = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
        scraped = conn.execute(
            "SELECT COUNT(*) FROM videos WHERE are_comments_scraped = 1"
        ).fetchone()[0]
        total_comments = conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0]
        pending = conn.execute(
            "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'pending'"
        ).fetchone()[0]
        completed = conn.execute(
            "SELECT COUNT(*) FROM comments WHERE sentiment_status = 'completed'"
        ).fetchone()[0]
        flagged = conn.execute(
            "SELECT COUNT(*) FROM comments WHERE brand_safety_flag = 1"
        ).fetchone()[0]

        return jsonify({
            "total_videos": total_videos,
            "videos_with_comments": scraped,
            "total_comments": total_comments,
            "sentiment_pending": pending,
            "sentiment_completed": completed,
            "brand_safety_flags": flagged,
        })
    finally:
        conn.close()
