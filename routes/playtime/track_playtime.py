"""
Track Playtime Routes
Handles track playtime tracking with economic integration and blockchain support.
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta
import logging

# Import database models and utilities
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

# Import from current directory structure
try:
    from models import User, Track, TrackPlaytime, MusicChainLog
    from utils.logging import log_track_event
    # These will be available when the routes are loaded in app.py context
    db = None
    safe_commit = None
except ImportError:
    # Fallback for testing
    User = None
    Track = None
    TrackPlaytime = None
    MusicChainLog = None
    
    # Create mock decorators for testing
    def login_required(f):
        return f
    
    log_track_event = lambda *args, **kwargs: None
    db = None
    safe_commit = lambda session: None

# Create blueprint
track_playtime_bp = Blueprint('track_playtime', __name__)

logger = logging.getLogger(__name__)


@track_playtime_bp.route('/<int:track_id>/start', methods=['POST'])
@login_required
def start_track_playtime(track_id):
    """Start tracking playtime for a track."""
    try:
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({"error": "Track not found"}), 404
        
        # Check if user already has an active session for this track
        active_session = TrackPlaytime.query.filter_by(
            user_id=current_user.id,
            track_id=track_id,
            is_active=True
        ).first()
        
        if active_session:
            return jsonify({"error": "Already have an active session for this track"}), 400
        
        # Create new playtime session
        playtime = TrackPlaytime(
            user_id=current_user.id,
            track_id=track_id,
            start_time=datetime.utcnow(),
            is_active=True,
            total_seconds=0.0
        )
        
        db.session.add(playtime)
        safe_commit(db.session)
        
        # Log the start
        log_track_event("track.playtime_started",
                       user_id=current_user.id,
                       track_id=track_id,
                       session_id=playtime.id)
        
        return jsonify({
            "message": "Track playtime started",
            "session_id": playtime.id,
            "track_id": track_id,
            "start_time": playtime.start_time.isoformat(),
            "track_title": track.title
        }), 200

    except Exception as e:
        logger.error(f"Error starting track playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to start track playtime"}), 500


@track_playtime_bp.route('/<int:track_id>/update', methods=['POST'])
@login_required
def update_track_playtime(track_id):
    """Update playtime for an active track session."""
    try:
        data = request.get_json()
        seconds_played = data.get('seconds_played', 0)
        
        if seconds_played <= 0:
            return jsonify({"error": "Invalid playtime"}), 400
        
        # Find active session
        active_session = TrackPlaytime.query.filter_by(
            user_id=current_user.id,
            track_id=track_id,
            is_active=True
        ).first()
        
        if not active_session:
            return jsonify({"error": "No active session found for this track"}), 404
        
        # Update playtime
        active_session.total_seconds += seconds_played
        active_session.last_update = datetime.utcnow()
        
        # Calculate economic rewards based on playtime
        reward_rate = 0.001  # Example: 0.001 McCC per second
        mccc_reward = seconds_played * reward_rate
        
        # Update user balance
        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + mccc_reward
        
        safe_commit(db.session)
        
        # Blockchain integration
        try:
            from app import store_pentablock
            store_pentablock({
                "pentablock_type": "TRACK_PLAYTIME_UPDATE",
                "source_user": current_user.id,
                "track_id": track_id,
                "seconds_played": seconds_played,
                "mccc_reward": mccc_reward,
                "session_id": active_session.id
            })
        except ImportError:
            logger.warning("store_pentablock not available, blockchain integration skipped")
        
        # Log the update
        log_track_event("track.playtime_updated",
                       user_id=current_user.id,
                       track_id=track_id,
                       session_id=active_session.id,
                       seconds_played=seconds_played,
                       mccc_reward=mccc_reward)
        
        return jsonify({
            "message": "Track playtime updated",
            "session_id": active_session.id,
            "total_seconds": active_session.total_seconds,
            "seconds_played": seconds_played,
            "mccc_reward": mccc_reward,
            "new_balance": float(current_user.mccc_balance or 0.0)
        }), 200

    except Exception as e:
        logger.error(f"Error updating track playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to update track playtime"}), 500


@track_playtime_bp.route('/<int:track_id>/complete', methods=['POST'])
@login_required
def complete_track_playtime(track_id):
    """Complete a track playtime session."""
    try:
        data = request.get_json()
        final_seconds = data.get('final_seconds', 0)
        
        # Find active session
        active_session = TrackPlaytime.query.filter_by(
            user_id=current_user.id,
            track_id=track_id,
            is_active=True
        ).first()
        
        if not active_session:
            return jsonify({"error": "No active session found for this track"}), 404
        
        # Complete the session
        active_session.is_active = False
        active_session.end_time = datetime.utcnow()
        active_session.total_seconds = max(active_session.total_seconds, final_seconds)
        
        # Calculate final rewards
        reward_rate = 0.001  # Example: 0.001 McCC per second
        mccc_reward = active_session.total_seconds * reward_rate
        
        # Update user balance
        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + mccc_reward
        
        safe_commit(db.session)
        
        # Blockchain integration
        try:
            from app import store_pentablock
            store_pentablock({
                "pentablock_type": "TRACK_PLAYTIME_COMPLETE",
                "source_user": current_user.id,
                "track_id": track_id,
                "total_seconds": active_session.total_seconds,
                "mccc_reward": mccc_reward,
                "session_id": active_session.id,
                "session_duration": (active_session.end_time - active_session.start_time).total_seconds()
            })
        except ImportError:
            logger.warning("store_pentablock not available, blockchain integration skipped")
        
        # Log the completion
        log_track_event("track.playtime_completed",
                       user_id=current_user.id,
                       track_id=track_id,
                       session_id=active_session.id,
                       total_seconds=active_session.total_seconds,
                       mccc_reward=mccc_reward)
        
        return jsonify({
            "message": "Track playtime completed",
            "session_id": active_session.id,
            "total_seconds": active_session.total_seconds,
            "session_duration": (active_session.end_time - active_session.start_time).total_seconds(),
            "mccc_reward": mccc_reward,
            "new_balance": float(current_user.mccc_balance or 0.0)
        }), 200

    except Exception as e:
        logger.error(f"Error completing track playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to complete track playtime"}), 500


@track_playtime_bp.route('/<int:track_id>/stats', methods=['GET'])
@login_required
def get_track_playtime_stats(track_id):
    """Get playtime statistics for a track."""
    try:
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({"error": "Track not found"}), 404
        
        # Get user's playtime stats for this track
        user_stats = db.session.query(
            func.count(TrackPlaytime.id).label('total_sessions'),
            func.sum(TrackPlaytime.total_seconds).label('total_seconds'),
            func.avg(TrackPlaytime.total_seconds).label('avg_session_seconds')
        ).filter_by(
            user_id=current_user.id,
            track_id=track_id
        ).first()
        
        # Get recent sessions
        recent_sessions = TrackPlaytime.query.filter_by(
            user_id=current_user.id,
            track_id=track_id
        ).order_by(TrackPlaytime.start_time.desc()).limit(10).all()
        
        # Get global stats
        global_stats = db.session.query(
            func.count(TrackPlaytime.id).label('total_sessions'),
            func.sum(TrackPlaytime.total_seconds).label('total_seconds'),
            func.count(func.distinct(TrackPlaytime.user_id)).label('unique_listeners')
        ).filter_by(track_id=track_id).first()
        
        return jsonify({
            "track": {
                "id": track.id,
                "title": track.title,
                "artist": track.artist.username if track.artist else "Unknown"
            },
            "user_stats": {
                "total_sessions": user_stats.total_sessions or 0,
                "total_seconds": float(user_stats.total_seconds or 0.0),
                "avg_session_seconds": float(user_stats.avg_session_seconds or 0.0),
                "total_minutes": float(user_stats.total_seconds or 0.0) / 60.0
            },
            "global_stats": {
                "total_sessions": global_stats.total_sessions or 0,
                "total_seconds": float(global_stats.total_seconds or 0.0),
                "unique_listeners": global_stats.unique_listeners or 0
            },
            "recent_sessions": [
                {
                    "id": session.id,
                    "start_time": session.start_time.isoformat(),
                    "end_time": session.end_time.isoformat() if session.end_time else None,
                    "total_seconds": session.total_seconds,
                    "is_active": session.is_active
                }
                for session in recent_sessions
            ]
        }), 200

    except Exception as e:
        logger.error(f"Error getting track playtime stats: {str(e)}")
        return jsonify({"error": "Failed to get track playtime stats"}), 500


def register_track_playtime_routes(app):
    """Register track playtime routes with the Flask app."""
    app.register_blueprint(track_playtime_bp, url_prefix='/playtime/track')
