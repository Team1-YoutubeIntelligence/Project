from flask import Blueprint, jsonify
from app.database import get_db

stats_bp = Blueprint('stats', __name__)

@stats_bp.route('/api/stats', methods=['GET'])
def get_stats():
    db = get_db()
    cursor = db.cursor()
    
    # Get video count
    cursor.execute('SELECT COUNT(*) FROM videos')
    video_count = cursor.fetchone()[0]
    
    # Get claim count
    cursor.execute('SELECT COUNT(*) FROM claims')
    claim_count = cursor.fetchone()[0]
    
    return jsonify({
        'videos': video_count,
        'claims': claim_count
    })