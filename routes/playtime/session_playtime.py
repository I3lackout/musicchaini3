"""
Session Playtime Routes
Handles live session playtime tracking with economic integration and blockchain support.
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
    from models import User, LiveSession, SessionPlaytime, MusicChainLog
    from utils.logging import log_track_event
    # These will be available when the routes are loaded in app.py context
    db = None
    safe_commit = None
except ImportError:
    # Fallback for testing
    User = None
    LiveSession = None
    SessionPlaytime = None
    MusicChainLog = None
    
    # Create mock decorators for testing
    def login_required(f):
        return f
    
    log_track_event = lambda *args, **kwargs: None
    db = None
    safe_commit = lambda session: None

# Create blueprint
session_playtime_bp = Blueprint('session_playtime', __name__)

logger = logging.getLogger(__name__)


@session_playtime_bp.route('/<int:session_id>/start', methods=['POST'])
@login_required
def start_session_playtime(session_id):
    """Start tracking playtime for a live session."""
    try:
        live_session = db.session.get(LiveSession, session_id)
        if not live_session:
            return jsonify({"error": "Live session not found"}), 404
        
        if not live_session.is_active:
            return jsonify({"error": "Session is not active"}), 400
        
        # Check if user already has an active session
        active_session = SessionPlaytime.query.filter_by(
            user_id=current_user.id,
            session_id=session_id,
            is_active=True
        ).first()
        
        if active_session:
            return jsonify({"error": "Already have an active session for this live session"}), 400
        
        # Create new playtime session
        playtime = SessionPlaytime(
            user_id=current_user.id,
            session_id=session_id,
            start_time=datetime.utcnow(),
            is_active=True,
            total_seconds=0.0
        )
        
        db.session.add(playtime)
        safe_commit(db.session)
        
        # Log the start
        log_track_event("session.playtime_started",
                       user_id=current_user.id,
                       session_id=session_id,
                       playtime_id=playtime.id)
        
        return jsonify({
            "message": "Session playtime started",
            "playtime_id": playtime.id,
            "session_id": session_id,
            "start_time": playtime.start_time.isoformat(),
            "session_title": live_session.title
        }), 200

    except Exception as e:
        logger.error(f"Error starting session playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to start session playtime"}), 500


@session_playtime_bp.route('/<int:session_id>/update', methods=['POST'])
@login_required
def update_session_playtime(session_id):
    """Update playtime for an active session."""
    try:
        data = request.get_json()
        seconds_played = data.get('seconds_played', 0)
        interaction_type = data.get('interaction_type', 'watch')
        
        if seconds_played <= 0:
            return jsonify({"error": "Invalid playtime"}), 400
        
        # Find active session
        active_session = SessionPlaytime.query.filter_by(
            user_id=current_user.id,
            session_id=session_id,
            is_active=True
        ).first()
        
        if not active_session:
            return jsonify({"error": "No active session found for this live session"}), 404
        
        # Update playtime
        active_session.total_seconds += seconds_played
        active_session.last_update = datetime.utcnow()
        active_session.interaction_type = interaction_type
        
        # Calculate economic rewards based on playtime and interaction type
        base_reward_rate = 0.002  # Example: 0.002 McCC per second
        
        # Apply multipliers for different interaction types
        multipliers = {
            'watch': 1.0,
            'love': 1.5,
            'boost': 2.0,
            'tip': 2.5
        }
        
        multiplier = multipliers.get(interaction_type, 1.0)
        mccc_reward = seconds_played * base_reward_rate * multiplier
        
        # Update user balance
        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + mccc_reward
        
        safe_commit(db.session)
        
        # Blockchain integration
        try:
            from app import store_pentablock
            store_pentablock({
                "pentablock_type": "SESSION_PLAYTIME_UPDATE",
                "source_user": current_user.id,
                "session_id": session_id,
                "seconds_played": seconds_played,
                "interaction_type": interaction_type,
                "multiplier": multiplier,
                "mccc_reward": mccc_reward,
                "playtime_id": active_session.id
            })
        except ImportError:
            logger.warning("store_pentablock not available, blockchain integration skipped")
        
        # Log the update
        log_track_event("session.playtime_updated",
                       user_id=current_user.id,
                       session_id=session_id,
                       playtime_id=active_session.id,
                       seconds_played=seconds_played,
                       interaction_type=interaction_type,
                       mccc_reward=mccc_reward)
        
        return jsonify({
            "message": "Session playtime updated",
            "playtime_id": active_session.id,
            "total_seconds": active_session.total_seconds,
            "seconds_played": seconds_played,
            "interaction_type": interaction_type,
            "multiplier": multiplier,
            "mccc_reward": mccc_reward,
            "new_balance": float(current_user.mccc_balance or 0.0)
        }), 200

    except Exception as e:
        logger.error(f"Error updating session playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to update session playtime"}), 500


@session_playtime_bp.route('/<int:session_id>/complete', methods=['POST'])
@login_required
def complete_session_playtime(session_id):
    """Complete a session playtime tracking."""
    try:
        data = request.get_json()
        final_seconds = data.get('final_seconds', 0)
        final_interaction_type = data.get('final_interaction_type', 'watch')
        
        # Find active session
        active_session = SessionPlaytime.query.filter_by(
            user_id=current_user.id,
            session_id=session_id,
            is_active=True
        ).first()
        
        if not active_session:
            return jsonify({"error": "No active session found for this live session"}), 404
        
        # Complete the session
        active_session.is_active = False
        active_session.end_time = datetime.utcnow()
        active_session.total_seconds = max(active_session.total_seconds, final_seconds)
        active_session.interaction_type = final_interaction_type
        
        # Calculate final rewards
        base_reward_rate = 0.002  # Example: 0.002 McCC per second
        multipliers = {
            'watch': 1.0,
            'love': 1.5,
            'boost': 2.0,
            'tip': 2.5
        }
        
        multiplier = multipliers.get(final_interaction_type, 1.0)
        mccc_reward = active_session.total_seconds * base_reward_rate * multiplier
        
        # Update user balance
        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + mccc_reward
        
        safe_commit(db.session)
        
        # Blockchain integration
        try:
            from app import store_pentablock
            store_pentablock({
                "pentablock_type": "SESSION_PLAYTIME_COMPLETE",
                "source_user": current_user.id,
                "session_id": session_id,
                "total_seconds": active_session.total_seconds,
                "interaction_type": final_interaction_type,
                "multiplier": multiplier,
                "mccc_reward": mccc_reward,
                "playtime_id": active_session.id,
                "session_duration": (active_session.end_time - active_session.start_time).total_seconds()
            })
        except ImportError:
            logger.warning("store_pentablock not available, blockchain integration skipped")
        
        # Log the completion
        log_track_event("session.playtime_completed",
                       user_id=current_user.id,
                       session_id=session_id,
                       playtime_id=active_session.id,
                       total_seconds=active_session.total_seconds,
                       interaction_type=final_interaction_type,
                       mccc_reward=mccc_reward)
        
        return jsonify({
            "message": "Session playtime completed",
            "playtime_id": active_session.id,
            "total_seconds": active_session.total_seconds,
            "session_duration": (active_session.end_time - active_session.start_time).total_seconds(),
            "interaction_type": final_interaction_type,
            "multiplier": multiplier,
            "mccc_reward": mccc_reward,
            "new_balance": float(current_user.mccc_balance or 0.0)
        }), 200

    except Exception as e:
        logger.error(f"Error completing session playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to complete session playtime"}), 500


@session_playtime_bp.route('/<int:session_id>/stats', methods=['GET'])
@login_required
def get_session_playtime_stats(session_id):
    """Get playtime statistics for a live session."""
    try:
        live_session = db.session.get(LiveSession, session_id)
        if not live_session:
            return jsonify({"error": "Live session not found"}), 404
        
        # Get user's playtime stats for this session
        user_stats = db.session.query(
            func.count(SessionPlaytime.id).label('total_sessions'),
            func.sum(SessionPlaytime.total_seconds).label('total_seconds'),
            func.avg(SessionPlaytime.total_seconds).label('avg_session_seconds')
        ).filter_by(
            user_id=current_user.id,
            session_id=session_id
        ).first()
        
        # Get recent sessions
        recent_sessions = SessionPlaytime.query.filter_by(
            user_id=current_user.id,
            session_id=session_id
        ).order_by(SessionPlaytime.start_time.desc()).limit(10).all()
        
        # Get global stats
        global_stats = db.session.query(
            func.count(SessionPlaytime.id).label('total_sessions'),
            func.sum(SessionPlaytime.total_seconds).label('total_seconds'),
            func.count(func.distinct(SessionPlaytime.user_id)).label('unique_viewers')
        ).filter_by(session_id=session_id).first()
        
        # Get interaction type breakdown
        interaction_stats = db.session.query(
            SessionPlaytime.interaction_type,
            func.count(SessionPlaytime.id).label('count'),
            func.sum(SessionPlaytime.total_seconds).label('total_seconds')
        ).filter_by(session_id=session_id).group_by(SessionPlaytime.interaction_type).all()
        
        return jsonify({
            "session": {
                "id": live_session.id,
                "title": live_session.title,
                "creator": live_session.user.username if live_session.user else "Unknown",
                "is_active": live_session.is_active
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
                "unique_viewers": global_stats.unique_viewers or 0
            },
            "interaction_breakdown": [
                {
                    "interaction_type": stat.interaction_type or "unknown",
                    "count": stat.count,
                    "total_seconds": float(stat.total_seconds or 0.0)
                }
                for stat in interaction_stats
            ],
            "recent_sessions": [
                {
                    "id": session.id,
                    "start_time": session.start_time.isoformat(),
                    "end_time": session.end_time.isoformat() if session.end_time else None,
                    "total_seconds": session.total_seconds,
                    "is_active": session.is_active,
                    "interaction_type": session.interaction_type
                }
                for session in recent_sessions
            ]
        }), 200

    except Exception as e:
        logger.error(f"Error getting session playtime stats: {str(e)}")
        return jsonify({"error": "Failed to get session playtime stats"}), 500


def register_session_playtime_routes(app):
    """Register session playtime routes with the Flask app."""
    app.register_blueprint(session_playtime_bp, url_prefix='/playtime/session')
