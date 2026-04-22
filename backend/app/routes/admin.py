"""
Admin routes for the data collection control panel.
All routes are protected and require authentication.
"""
import os
import logging
import threading
from datetime import datetime
from flask import Blueprint, jsonify, request

from app.database import get_db
from app.routes.auth import require_admin
from collection.job_control import (
    CollectionCancelledError,
    clear_cancel_request,
    request_cancel,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Collection Job State (in-process tracking)
# ---------------------------------------------------------------------------
class CollectionJobState:
    """Thread-safe state manager for data collection jobs."""
    
    def __init__(self):
        self._lock = threading.Lock()
        self._job = None  # { type, status, started_at, started_by, error, thread }
    
    def start_job(self, job_type: str, started_by: str) -> bool:
        """
        Attempt to start a new collection job.
        Returns True if started, False if another job is running.
        """
        with self._lock:
            if self._job and self._job.get("status") == "running":
                return False
            self._job = {
                "type": job_type,
                "status": "running",
                "started_at": datetime.utcnow().isoformat() + "Z",
                "started_by": started_by,
                "error": None,
                "cancel_requested": False,
                "cancelled_by": None,
                "thread": None,
            }
            return True
    
    def complete_job(self, error: str = None, cancelled: bool = False):
        """Mark the current job as completed (or failed)."""
        with self._lock:
            if self._job:
                if cancelled:
                    self._job["status"] = "cancelled"
                else:
                    self._job["status"] = "failed" if error else "completed"
                self._job["completed_at"] = datetime.utcnow().isoformat() + "Z"
                self._job["error"] = error
                self._job["thread"] = None

    def request_cancel(self, cancelled_by: str) -> bool:
        """Request cancellation for the current running job."""
        with self._lock:
            if not self._job or self._job.get("status") != "running":
                return False
            self._job["cancel_requested"] = True
            self._job["cancelled_by"] = cancelled_by
            return True
    
    def get_status(self) -> dict:
        """Get current job status (thread-safe copy)."""
        with self._lock:
            if not self._job:
                return {"status": "idle", "job": None}
            # Return a copy without the thread object
            job_copy = {k: v for k, v in self._job.items() if k != "thread"}
            return {"status": self._job["status"], "job": job_copy}
    
    def set_thread(self, thread: threading.Thread):
        """Store the thread reference for the current job."""
        with self._lock:
            if self._job:
                self._job["thread"] = thread


# Global singleton for collection job state
_collection_state = CollectionJobState()

admin_bp = Blueprint("admin", __name__)

# Path to collection log file
COLLECTION_LOG_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "collection", "collection.log"
)


@admin_bp.get("/api/admin/pipeline-status")
@require_admin
def get_pipeline_status(user_id, username):
    """
    GET /api/admin/pipeline-status
    Returns counts for each stage of the data collection pipeline.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        
        # Channels
        cur.execute("SELECT COUNT(*) FROM channels")
        total_channels = cur.fetchone()[0]
        
        # Videos
        cur.execute("SELECT COUNT(*) FROM videos")
        total_videos = cur.fetchone()[0]
        
        # Transcripts total
        cur.execute("SELECT COUNT(*) FROM transcripts")
        total_transcripts = cur.fetchone()[0]
        
        # Transcripts with claims extracted
        cur.execute("SELECT COUNT(*) FROM transcripts WHERE are_claims_extracted = 1")
        transcripts_with_claims = cur.fetchone()[0]
        
        # Transcripts with narratives extracted
        cur.execute("SELECT COUNT(*) FROM transcripts WHERE are_narratives_extracted = 1")
        transcripts_with_narratives = cur.fetchone()[0]
        
        # Claims total
        cur.execute("SELECT COUNT(*) FROM claims")
        total_claims = cur.fetchone()[0]
        
        # Narratives total
        cur.execute("SELECT COUNT(*) FROM narratives")
        total_narratives = cur.fetchone()[0]
        
        # Comments
        cur.execute("SELECT COUNT(*) FROM comments")
        total_comments = cur.fetchone()[0]
        
        return jsonify({
            "pipeline": {
                "channels": {
                    "total": total_channels,
                    "processed": total_channels,
                    "pending": 0,
                    "failed": 0
                },
                "videos": {
                    "total": total_videos,
                    "processed": total_videos,
                    "pending": 0,
                    "failed": 0
                },
                "transcripts": {
                    "total": total_transcripts,
                    "processed": transcripts_with_claims,
                    "pending": total_transcripts - transcripts_with_claims,
                    "failed": 0
                },
                "claims": {
                    "total": total_claims,
                    "processed": total_claims,
                    "pending": 0,
                    "failed": 0
                },
                "narratives": {
                    "total": total_narratives,
                    "processed": transcripts_with_narratives,
                    "pending": total_transcripts - transcripts_with_narratives,
                    "failed": 0
                }
            },
            "summary": {
                "total_channels": total_channels,
                "total_videos": total_videos,
                "total_transcripts": total_transcripts,
                "total_claims": total_claims,
                "total_narratives": total_narratives,
                "total_comments": total_comments
            }
        }), 200
        
    except Exception as e:
        logger.exception("Error fetching pipeline status")
        return jsonify({"error": "Failed to fetch pipeline status", "detail": str(e)}), 500
    finally:
        conn.close()


@admin_bp.get("/api/admin/pending-claims")
@require_admin
def get_pending_claims(user_id, username):
    """
    GET /api/admin/pending-claims
    Returns transcripts that have NOT had claims extracted yet.
    Query params:
        - limit: max number of results (default 50)
    """
    limit = request.args.get("limit", 50, type=int)
    limit = min(limit, 200)  # Cap at 200
    
    conn = get_db()
    try:
        cur = conn.cursor()
        
        cur.execute("""
            SELECT 
                t.id as transcript_id,
                t.video_id,
                v.title as video_title,
                v.channel_id,
                c.name as channel_name,
                LENGTH(t.transcript_text) as transcript_length,
                t.chunk_index
            FROM transcripts t
            JOIN videos v ON t.video_id = v.video_id
            JOIN channels c ON v.channel_id = c.channel_id
            WHERE t.are_claims_extracted = 0
            ORDER BY t.id DESC
            LIMIT ?
        """, (limit,))
        
        rows = cur.fetchall()
        
        # Also get total count
        cur.execute("SELECT COUNT(*) FROM transcripts WHERE are_claims_extracted = 0")
        total_pending = cur.fetchone()[0]
        
        results = []
        for row in rows:
            results.append({
                "transcript_id": row["transcript_id"],
                "video_id": row["video_id"],
                "video_title": row["video_title"],
                "channel_id": row["channel_id"],
                "channel_name": row["channel_name"],
                "transcript_length": row["transcript_length"],
                "chunk_index": row["chunk_index"]
            })
        
        return jsonify({
            "pending_claims": results,
            "total_pending": total_pending,
            "returned": len(results)
        }), 200
        
    except Exception as e:
        logger.exception("Error fetching pending claims")
        return jsonify({"error": "Failed to fetch pending claims", "detail": str(e)}), 500
    finally:
        conn.close()


@admin_bp.get("/api/admin/pending-narratives")
@require_admin
def get_pending_narratives(user_id, username):
    """
    GET /api/admin/pending-narratives
    Returns transcripts that have NOT had narratives extracted yet.
    Query params:
        - limit: max number of results (default 50)
    """
    limit = request.args.get("limit", 50, type=int)
    limit = min(limit, 200)  # Cap at 200
    
    conn = get_db()
    try:
        cur = conn.cursor()
        
        cur.execute("""
            SELECT 
                t.id as transcript_id,
                t.video_id,
                v.title as video_title,
                v.channel_id,
                c.name as channel_name,
                LENGTH(t.transcript_text) as transcript_length,
                t.chunk_index,
                t.are_claims_extracted
            FROM transcripts t
            JOIN videos v ON t.video_id = v.video_id
            JOIN channels c ON v.channel_id = c.channel_id
            WHERE t.are_narratives_extracted = 0
            ORDER BY t.id DESC
            LIMIT ?
        """, (limit,))
        
        rows = cur.fetchall()
        
        # Also get total count
        cur.execute("SELECT COUNT(*) FROM transcripts WHERE are_narratives_extracted = 0")
        total_pending = cur.fetchone()[0]
        
        results = []
        for row in rows:
            results.append({
                "transcript_id": row["transcript_id"],
                "video_id": row["video_id"],
                "video_title": row["video_title"],
                "channel_id": row["channel_id"],
                "channel_name": row["channel_name"],
                "transcript_length": row["transcript_length"],
                "chunk_index": row["chunk_index"],
                "has_claims": row["are_claims_extracted"] == 1
            })
        
        return jsonify({
            "pending_narratives": results,
            "total_pending": total_pending,
            "returned": len(results)
        }), 200
        
    except Exception as e:
        logger.exception("Error fetching pending narratives")
        return jsonify({"error": "Failed to fetch pending narratives", "detail": str(e)}), 500
    finally:
        conn.close()


@admin_bp.get("/api/admin/recent-claims")
@require_admin
def get_recent_claims(user_id, username):
    """
    GET /api/admin/recent-claims
    Returns the most recently extracted claims.
    Query params:
        - limit: max number of results (default 20)
    """
    limit = request.args.get("limit", 20, type=int)
    limit = min(limit, 100)
    
    conn = get_db()
    try:
        cur = conn.cursor()
        
        cur.execute("""
            SELECT 
                cl.id,
                cl.claim_text,
                cl.sentiment,
                cl.toxicity,
                cl.timestamp,
                cl.video_id,
                v.title as video_title,
                c.name as channel_name
            FROM claims cl
            JOIN videos v ON cl.video_id = v.video_id
            JOIN channels c ON v.channel_id = c.channel_id
            ORDER BY cl.id DESC
            LIMIT ?
        """, (limit,))
        
        rows = cur.fetchall()
        
        results = []
        for row in rows:
            results.append({
                "id": row["id"],
                "claim_text": row["claim_text"],
                "sentiment": row["sentiment"],
                "toxicity": row["toxicity"],
                "timestamp": row["timestamp"],
                "video_id": row["video_id"],
                "video_title": row["video_title"],
                "channel_name": row["channel_name"]
            })
        
        return jsonify({
            "claims": results,
            "returned": len(results)
        }), 200
        
    except Exception as e:
        logger.exception("Error fetching recent claims")
        return jsonify({"error": "Failed to fetch recent claims", "detail": str(e)}), 500
    finally:
        conn.close()


@admin_bp.get("/api/admin/collection-logs")
@require_admin
def get_collection_logs(user_id, username):
    """
    GET /api/admin/collection-logs
    Returns the most recent lines from the collection.log file.
    Query params:
        - lines: number of lines to return (default 100, max 500)
    """
    lines_requested = request.args.get("lines", 100, type=int)
    lines_requested = min(lines_requested, 500)
    
    try:
        if not os.path.exists(COLLECTION_LOG_PATH):
            return jsonify({
                "logs": [],
                "total_lines": 0,
                "returned": 0,
                "message": "Log file does not exist yet"
            }), 200
        
        # Read the log file
        with open(COLLECTION_LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()
        
        total_lines = len(all_lines)
        
        # Get the last N lines
        recent_lines = all_lines[-lines_requested:] if lines_requested < total_lines else all_lines
        
        # Parse log lines (Python logger format: timestamp - level - module - message)
        parsed_logs = []
        for i, line in enumerate(recent_lines):
            line = line.strip()
            if not line:
                continue
                
            # Try to parse standard Python logging format
            # Format: 2026-04-01 14:32:15,123 - INFO - module - message
            parsed = parse_log_line(line)
            parsed["line_number"] = total_lines - len(recent_lines) + i + 1
            parsed_logs.append(parsed)
        
        return jsonify({
            "logs": parsed_logs,
            "total_lines": total_lines,
            "returned": len(parsed_logs)
        }), 200
        
    except Exception as e:
        logger.exception("Error reading collection logs")
        return jsonify({"error": "Failed to read collection logs", "detail": str(e)}), 500


def parse_log_line(line: str) -> dict:
    """
    Parse a Python logger-formatted log line into structured data.
    Expected format: YYYY-MM-DD HH:MM:SS,mmm - LEVEL - module - message
    Falls back to raw line if parsing fails.
    """
    result = {
        "raw": line,
        "timestamp": None,
        "level": "INFO",
        "module": None,
        "message": line
    }
    
    try:
        # Try splitting by " - " delimiter
        parts = line.split(" - ", 3)
        
        if len(parts) >= 4:
            result["timestamp"] = parts[0].strip()
            result["level"] = parts[1].strip().upper()
            result["module"] = parts[2].strip()
            result["message"] = parts[3].strip()
        elif len(parts) == 3:
            result["timestamp"] = parts[0].strip()
            result["level"] = parts[1].strip().upper()
            result["message"] = parts[2].strip()
        elif len(parts) == 2:
            # Could be "timestamp - message" or "level - message"
            first_part = parts[0].strip()
            if first_part.upper() in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
                result["level"] = first_part.upper()
                result["message"] = parts[1].strip()
            else:
                result["timestamp"] = first_part
                result["message"] = parts[1].strip()
    except Exception:
        # If parsing fails, just return the raw line
        pass
    
    return result


@admin_bp.get("/api/admin/stats")
@require_admin
def get_admin_stats(user_id, username):
    """
    GET /api/admin/stats
    Returns aggregated statistics for the admin dashboard.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        
        stats = {}
        
        # Total counts
        cur.execute("SELECT COUNT(*) FROM channels")
        stats["total_channels"] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM videos")
        stats["total_videos"] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM transcripts")
        stats["total_transcripts"] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM claims")
        stats["total_claims"] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM narratives")
        stats["total_narratives"] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM comments")
        stats["total_comments"] = cur.fetchone()[0]
        
        # Pending counts
        cur.execute("SELECT COUNT(*) FROM transcripts WHERE are_claims_extracted = 0")
        stats["pending_claim_extraction"] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM transcripts WHERE are_narratives_extracted = 0")
        stats["pending_narrative_extraction"] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM videos WHERE are_comments_scraped = 0")
        stats["pending_comment_scraping"] = cur.fetchone()[0]
        
        # Calculate processing rates
        total_transcripts = stats["total_transcripts"]
        if total_transcripts > 0:
            stats["claim_extraction_rate"] = round(
                (total_transcripts - stats["pending_claim_extraction"]) / total_transcripts * 100, 1
            )
            stats["narrative_extraction_rate"] = round(
                (total_transcripts - stats["pending_narrative_extraction"]) / total_transcripts * 100, 1
            )
        else:
            stats["claim_extraction_rate"] = 0
            stats["narrative_extraction_rate"] = 0
        
        # Average sentiment and toxicity from claims
        cur.execute("SELECT AVG(sentiment), AVG(toxicity) FROM claims")
        row = cur.fetchone()
        stats["avg_sentiment"] = round(row[0] or 0, 3)
        stats["avg_toxicity"] = round(row[1] or 0, 3)
        
        return jsonify(stats), 200
        
    except Exception as e:
        logger.exception("Error fetching admin stats")
        return jsonify({"error": "Failed to fetch admin stats", "detail": str(e)}), 500
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Collection Control Endpoints
# ---------------------------------------------------------------------------

# Valid collection job types
COLLECTION_JOB_TYPES = {
    "full": "Full data collection (channels, videos, claims, narratives, comments)",
    "claims": "Extract claims from unprocessed transcripts",
    "narratives": "Extract narratives from unprocessed videos",
    "comments": "Fetch comments for videos without them",
    "analyze_comments": "Run sentiment analysis on pending comments",
}


def _run_collection_in_thread(job_type: str, limit: int = 1):
    """
    Execute the collection job in a background thread.
    This function is meant to be run via threading.Thread.
    """
    import sys
    import os
    
    # Add backend directory to path for imports
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    
    try:
        clear_cancel_request()
        from collection.Collection import Collection
        
        logger.info(f"Starting collection job: {job_type}")
        
        if job_type == "full":
            Collection.update_data(recent_video_fetch_limit=limit)
        elif job_type == "claims":
            Collection.collect_claims_only()
        elif job_type == "narratives":
            Collection.collect_narratives_only()
        elif job_type == "comments":
            Collection.collect_comments_only()
        elif job_type == "analyze_comments":
            Collection.analyze_comment_sentiment()
        else:
            raise ValueError(f"Unknown job type: {job_type}")
        
        logger.info(f"Collection job completed: {job_type}")
        _collection_state.complete_job()

    except CollectionCancelledError as e:
        logger.info(f"Collection job cancelled: {job_type}")
        _collection_state.complete_job(error=str(e), cancelled=True)
        
    except Exception as e:
        logger.exception(f"Collection job failed: {job_type}")
        _collection_state.complete_job(error=str(e))


@admin_bp.post("/api/admin/collection/start")
@require_admin
def start_collection_job(user_id, username):
    """
    POST /api/admin/collection/start
    Start a data collection job. Only one job can run at a time.
    
    Body JSON:
        - type: "full" | "claims" | "narratives" | "comments" | "analyze_comments"
        - limit: (optional) video limit for full collection (default 1)
    """
    data = request.get_json() or {}
    job_type = data.get("type", "").strip().lower()
    limit = data.get("limit", 1)
    
    # Validate job type
    if job_type not in COLLECTION_JOB_TYPES:
        return jsonify({
            "error": "Invalid job type",
            "valid_types": list(COLLECTION_JOB_TYPES.keys()),
            "descriptions": COLLECTION_JOB_TYPES,
        }), 400
    
    # Validate limit
    try:
        limit = max(1, int(limit))
    except (ValueError, TypeError):
        limit = 1
    
    # Try to start the job
    if not _collection_state.start_job(job_type, username):
        current = _collection_state.get_status()
        return jsonify({
            "error": "A collection job is already running",
            "current_job": current.get("job"),
        }), 409  # Conflict
    
    # Start collection in a background thread
    thread = threading.Thread(
        target=_run_collection_in_thread,
        args=(job_type, limit),
        daemon=True,
        name=f"collection-{job_type}",
    )
    _collection_state.set_thread(thread)
    thread.start()
    
    logger.info(f"Collection job '{job_type}' started by user '{username}'")
    
    return jsonify({
        "message": f"Collection job '{job_type}' started",
        "job": _collection_state.get_status().get("job"),
    }), 202  # Accepted


@admin_bp.get("/api/admin/collection/status")
@require_admin
def get_collection_status(user_id, username):
    """
    GET /api/admin/collection/status
    Returns the current collection job status.
    """
    status = _collection_state.get_status()
    return jsonify(status), 200


@admin_bp.post("/api/admin/collection/cancel")
@require_admin
def cancel_collection_job(user_id, username):
    """
    POST /api/admin/collection/cancel
    Request cancellation for the current running collection job.
    """
    if not _collection_state.request_cancel(username):
        current = _collection_state.get_status()
        return jsonify({
            "error": "No running collection job to cancel",
            "current_job": current.get("job"),
        }), 409

    request_cancel()
    logger.info(f"Collection cancellation requested by user '{username}'")
    return jsonify({
        "message": "Cancellation requested",
        "job": _collection_state.get_status().get("job"),
    }), 202
