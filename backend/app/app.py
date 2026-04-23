import os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))
import sys
import logging
from flask import Flask
from flask_cors import CORS

"""
Route Structure:
    app/routes/health.py        GET  /api/health
    app/routes/channels.py      GET  /api/channels
    app/routes/videos.py        GET  /api/videos
                                GET  /api/video/<video_id>
    app/routes/claims.py        GET  /api/claims
    app/routes/narratives.py    GET  /api/narratives
    app/routes/transcripts.py   GET  /api/transcripts
    app/routes/query.py         POST /api/query
    app/routes/narrative_search POST /api/query/narrative_search
    app/routes/comments.py      GET  /api/comments
                                GET  /api/video/<id>/comments
                                GET  /api/video/<id>/comment_sentiment
                                GET  /api/comments/stats
    app/routes/auth.py          POST /api/auth/login
                                POST /api/auth/logout
                                POST /api/auth/register
                                GET  /api/auth/me 
    app/routes/prompt.py        POST /api/prompt                            
    app/routes/creator_summary  GET  /api/channels/<id>/summary
                                POST /api/channels/<id>/summary/refresh
    app/routes/brand_safety     GET  /api/channels/<id>/brand_safety_report



Shared Utilities:
    app/database.py             get_db() - opens a SQLite connection

To add a new route:
    1. Create a new file in app/routes/
    2. Define a Blueprint and your route handlers
    3. Import and register the blueprint in create_app() in app.py
"""

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Ensure the backend root is importable
# ---------------------------------------------------------------------------
BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)


def create_app() -> Flask:
    app = Flask(__name__)

    allowed_origins = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173"
    ).split(",")

    CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

    # ------------------------------------------------------------------
    # Register Blueprints
    # ------------------------------------------------------------------
    from app.routes.health import health_bp
    from app.routes.channels import channels_bp
    from app.routes.videos import videos_bp
    from app.routes.claims import claims_bp
    from app.routes.narratives import narratives_bp
    from app.routes.transcripts import transcripts_bp
    from app.routes.query import query_bp
    from app.routes.narrative_search import narrative_search_bp
    from app.routes.comments import comments_bp
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.prompt import prompt_bp
    from app.routes.creator_summary import creator_summary_bp
    from app.routes.brand_safety import brand_safety_bp
    from app.routes.stats import stats_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(channels_bp)
    app.register_blueprint(videos_bp)
    app.register_blueprint(claims_bp)
    app.register_blueprint(narratives_bp)
    app.register_blueprint(transcripts_bp)
    app.register_blueprint(query_bp)
    app.register_blueprint(narrative_search_bp)
    app.register_blueprint(comments_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(prompt_bp)
    app.register_blueprint(creator_summary_bp)
    app.register_blueprint(brand_safety_bp)
    app.register_blueprint(stats_bp)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=31337, debug=True)