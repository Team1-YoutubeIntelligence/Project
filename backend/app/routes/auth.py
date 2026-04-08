import os
import logging
from datetime import datetime, timedelta, timezone
from functools import wraps

import bcrypt
import jwt
from flask import Blueprint, jsonify, request

from app.database import get_db

logger = logging.getLogger(__name__)

auth_bp = Blueprint("auth", __name__)

# Secret key for JWT - in production, use environment variable
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24


def create_token(user_id: int, username: str) -> str:
    """Create a JWT token for the user."""
    payload = {
        "user_id": user_id,
        "username": username,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict | None:
    """Decode and validate a JWT token. Returns payload or None if invalid."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {e}")
        return None


def get_current_user():
    """Extract user from Authorization header. Returns (user_id, username) or (None, None)."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None, None
    
    token = auth_header[7:]  # Strip "Bearer "
    payload = decode_token(token)
    if not payload:
        return None, None
    
    return payload.get("user_id"), payload.get("username")


def require_auth(f):
    """Decorator to require authentication on a route."""
    @wraps(f)
    def decorated(*args, **kwargs):
        user_id, username = get_current_user()
        if not user_id:
            return jsonify({"error": "Authentication required"}), 401
        return f(user_id=user_id, username=username, *args, **kwargs)
    return decorated


@auth_bp.post("/api/auth/register")
def register():
    """
    POST /api/auth/register
    Body: { "username": "...", "password": "..." }
    Returns: { "token": "...", "user": { "id": ..., "username": "..." } }
    """
    body = request.get_json(silent=True)
    
    if not body:
        return jsonify({"error": "Request body must be valid JSON"}), 400
    
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    
    if not username or len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400
    
    if not password or len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    
    # Hash the password
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    
    conn = get_db()
    try:
        cur = conn.cursor()
        
        # Check if username already exists (case-insensitive)
        cur.execute("SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (username,))
        if cur.fetchone():
            return jsonify({"error": "Username already taken"}), 409
        
        # Insert new user
        cur.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, password_hash)
        )
        conn.commit()
        user_id = cur.lastrowid
        
        # Create token
        token = create_token(user_id, username)
        
        logger.info(f"User registered: {username} (id={user_id})")
        
        return jsonify({
            "token": token,
            "user": {
                "id": user_id,
                "username": username,
            }
        }), 201
        
    except Exception as e:
        logger.exception("Error during registration")
        return jsonify({"error": "Registration failed", "detail": str(e)}), 500
    finally:
        conn.close()


@auth_bp.post("/api/auth/login")
def login():
    """
    POST /api/auth/login
    Body: { "username": "...", "password": "..." }
    Returns: { "token": "...", "user": { "id": ..., "username": "..." } }
    """
    body = request.get_json(silent=True)
    
    if not body:
        return jsonify({"error": "Request body must be valid JSON"}), 400
    
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    
    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400
    
    conn = get_db()
    try:
        cur = conn.cursor()
        
        # Find user by username (case-insensitive)
        cur.execute("SELECT id, username, password_hash FROM users WHERE LOWER(username) = LOWER(?)", (username,))
        row = cur.fetchone()
        
        if not row:
            return jsonify({"error": "Invalid username or password"}), 401
        
        user = dict(row)
        
        # Verify password
        if not bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
            return jsonify({"error": "Invalid username or password"}), 401
        
        # Create token
        token = create_token(user["id"], user["username"])
        
        logger.info(f"User logged in: {username}")
        
        return jsonify({
            "token": token,
            "user": {
                "id": user["id"],
                "username": user["username"],
            }
        }), 200
        
    except Exception as e:
        logger.exception("Error during login")
        return jsonify({"error": "Login failed", "detail": str(e)}), 500
    finally:
        conn.close()


@auth_bp.post("/api/auth/logout")
def logout():
    """
    POST /api/auth/logout
    For JWT, logout is handled client-side by discarding the token.
    This endpoint exists for consistency and potential future server-side token invalidation.
    """
    # With JWT, the client simply discards the token.
    # In a more advanced setup, you could maintain a token blacklist.
    return jsonify({"message": "Logged out successfully"}), 200


@auth_bp.get("/api/auth/me")
def me():
    """
    GET /api/auth/me
    Header: Authorization: Bearer <token>
    Returns current user info or 401 if not authenticated.
    """
    user_id, username = get_current_user()
    
    if not user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, username, created_at FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        
        if not row:
            return jsonify({"error": "User not found"}), 404
        
        user = dict(row)
        return jsonify({
            "user": {
                "id": user["id"],
                "username": user["username"],
                "created_at": user["created_at"],
            }
        }), 200
        
    except Exception as e:
        logger.exception("Error fetching user")
        return jsonify({"error": "Failed to fetch user", "detail": str(e)}), 500
    finally:
        conn.close()