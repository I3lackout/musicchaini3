"""
Event-Driven Track Interactions (TIA) Routes
High-performance async version using Redis event queue.

These routes handle user track interactions (TIA) with event-driven architecture,
providing fast response times and scalable processing.
"""

from flask import Blueprint, request, jsonify, flash
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from uuid import uuid4
import logging

# Import database models and utilities
from blockchain_models import User, Track, UserLike, UserBoost
from cache import get_redis_cache
from utils.decorators import requires_min_resources
from utils.logging import log_track_event


logger = logging.getLogger(__name__)

# Create blueprint
track_interactions_async_bp = Blueprint('track_interactions_async', __name__)


@track_interactions_async_bp.route('/like/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def like_track_async(track_id):
    """
    Event-driven track like interaction.
    Fast response with async processing via Redis queue.
    """
    try:
        # --- BASIC VALIDATION ---
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        log_track_event("like.request", track_id=track_id, user_id=current_user.id, target_user_id=track.user_id)
        
        # --- ONE LIKE PER WEEK CHECK ---
        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_like = db.session.query(UserLike).filter(
            UserLike.track_id == track_id,
            UserLike.user_id == current_user.id,
            UserLike.timestamp >= one_week_ago
        ).first()
        
        if recent_like:
            flash('⚠️ You can only like this track once per week.', 'warning')
            return jsonify({
                'error': 'You can only like once per week',
                'message': 'You can only like this track once per week.'
            }), 403
        
        if track.user_id == current_user.id:
            flash('⚠️ Cannot like your own Track.', 'warning')
            return jsonify({'error': 'Cannot like your own Track'}), 400
        
        # --- VALIDATE BALANCES (basic check) ---
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TInteractions available.', 'warning')
            return jsonify({'error': 'Not enough TInteractions available'}), 400
        
        # --- IDEMPOTENCY CHECK ---
        event_id = str(uuid4())
        redis_cache = get_redis_cache()
        
        if not redis_cache:
            logger.error("Redis cache not available")
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        if not redis_cache.register_event(event_id, ttl=60):
            return jsonify({'error': 'Duplicate event'}), 409
        
        # --- FAST CACHE UPDATES ---
        # Increment track likes in Redis for immediate UI feedback
        redis_cache.incr_track_stat(track_id, "likes", 1)
        
        # --- PUSH EVENT TO QUEUE ---
        event = {
            "event_id": event_id,
            "type": "like",
            "user_id": current_user.id,
            "track_id": track_id,
            "timestamp": datetime.utcnow().isoformat(),
            "play_seconds": 1
        }
        
        redis_cache.push_event(event)
        
        # --- LOG EVENT QUEUED ---
        log_track_event("like.queued", track_id=track_id, user_id=current_user.id, event_id=event_id)
        
        # --- FAST RESPONSE ---
        return jsonify({
            "status": "queued",
            "message": "Like queued for processing",
            "track_id": track_id,
            "event_id": event_id,
            "estimated_processing_time": "2-5 seconds"
        }), 202
        
    except Exception as e:
        logger.error(f"Error in like_track_async: {e}")
        log_track_event("like.error", track_id=track_id, user_id=current_user.id, error=str(e))
        return jsonify({'error': 'An error occurred while processing your like'}), 500


@track_interactions_async_bp.route('/boost_track', methods=['POST'])
@track_interactions_async_bp.route('/boost/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def boost_track_async(track_id=None):
    """
    Event-driven track boost interaction.
    Fast response with async processing via Redis queue.
    """
    try:
        # Handle both JSON data and URL parameter
        if track_id is None:
            data = request.get_json()
            track_id = data.get('track_id')
        
        if not track_id:
            return jsonify({'error': 'Track ID is required'}), 400
        
        # --- BASIC VALIDATION ---
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        log_track_event("boost.request", track_id=track_id, user_id=current_user.id, target_user_id=track.user_id)
        
        # --- ONE BOOST PER WEEK CHECK ---
        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_boost = db.session.query(UserBoost).filter(
            UserBoost.track_id == track_id,
            UserBoost.user_id == current_user.id,
            UserBoost.timestamp >= one_week_ago
        ).first()
        
        if recent_boost:
            flash('⚠️ You can only boost this track once per week.', 'warning')
            return jsonify({
                'error': 'You can only boost once per week',
                'message': 'You can only boost this track once per week.'
            }), 403
        
        if track.user_id == current_user.id:
            flash('⚠️ Cannot boost your own Track.', 'warning')
            return jsonify({'error': 'Cannot boost your own Track'}), 400
        
        # --- VALIDATE BALANCES (basic check) ---
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TIAs available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400
        
        # --- IDEMPOTENCY CHECK ---
        event_id = str(uuid4())
        redis_cache = get_redis_cache()
        
        if not redis_cache:
            logger.error("Redis cache not available")
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        if not redis_cache.register_event(event_id, ttl=60):
            return jsonify({'error': 'Duplicate event'}), 409
        
        # --- FAST CACHE UPDATES ---
        # Increment track boosts in Redis for immediate UI feedback
        redis_cache.incr_track_stat(track_id, "boosts", 1)
        
        # --- PUSH EVENT TO QUEUE ---
        event = {
            "event_id": event_id,
            "type": "boost",
            "user_id": current_user.id,
            "track_id": track_id,
            "timestamp": datetime.utcnow().isoformat(),
            "play_seconds": 1
        }
        
        redis_cache.push_event(event)
        
        # --- LOG EVENT QUEUED ---
        log_track_event("boost.queued", track_id=track_id, user_id=current_user.id, event_id=event_id)
        
        # --- FAST RESPONSE ---
        return jsonify({
            "status": "queued",
            "message": "Boost queued for processing",
            "track_id": track_id,
            "event_id": event_id,
            "estimated_processing_time": "2-5 seconds"
        }), 202
        
    except Exception as e:
        logger.error(f"Error in boost_track_async: {e}")
        log_track_event("boost.error", track_id=track_id, user_id=current_user.id, error=str(e))
        return jsonify({'error': 'An error occurred while processing your boost'}), 500


@track_interactions_async_bp.route('/status/<event_id>', methods=['GET'])
@login_required
def event_status(event_id):
    """
    Check the status of a queued event.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Check if event is still registered (processing)
        if redis_cache.is_event_registered(event_id):
            return jsonify({
                "status": "processing",
                "event_id": event_id,
                "message": "Event is being processed"
            })
        
        # Event is no longer registered (completed)
        return jsonify({
            "status": "completed",
            "event_id": event_id,
            "message": "Event processing completed"
        })
        
    except Exception as e:
        logger.error(f"Error checking event status: {e}")
        return jsonify({'error': 'Unable to check event status'}), 500


@track_interactions_async_bp.route('/track/<int:track_id>/stats', methods=['GET'])
@login_required
def track_stats_async(track_id):
    """
    Get real-time track statistics from Redis cache.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get stats from Redis cache
        stats = redis_cache.get_track_stats(track_id)
        
        if not stats:
            # Fallback to database if not in cache
            track = db.session.get(Track, track_id)
            if not track:
                return jsonify({'error': 'Track not found'}), 404
            
            stats = {
                "likes": track.like_count or 0,
                "boosts": track.boost_count or 0,
                "downloads": track.downloads or 0,
                "comments": track.comment_count or 0
            }
            
            # Cache the stats
            redis_cache.set_track_stats(track_id, stats, ttl=60)  # 1 minute TTL
        
        return jsonify({
            "track_id": track_id,
            "stats": {k: int(v) if v.isdigit() else float(v) for k, v in stats.items()},
            "source": "redis_cache"
        })
        
    except Exception as e:
        logger.error(f"Error getting track stats: {e}")
        return jsonify({'error': 'Unable to get track statistics'}), 500


@track_interactions_async_bp.route('/user/economics', methods=['GET'])
@login_required
def user_economics_async():
    """
    Get real-time user economics from Redis cache.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get economics from Redis cache
        econ = redis_cache.get_user_econ(current_user.id)
        
        if not econ:
            # Fallback to database if not in cache
            econ_data = {
                "mccc": float(current_user.mccc_balance or 0),
                "fuel": float(current_user.fuel_balance or 0),
                "gas": float(current_user.gas_balance or 0),
                "itc": float(current_user.itc_balance or 0),
                "tier": current_user.badge or "Iron",
                "tinteraction_balance": int(current_user.tinteraction_balance or 0),
                "pinteraction_balance": int(current_user.pinteraction_balance or 0)
            }
            
            # Cache the economics data
            redis_cache.set_user_econ(current_user.id, econ_data, ttl=300)  # 5 minutes TTL
        else:
            econ_data = {k: float(v) if v.replace('.', '').isdigit() else v for k, v in econ.items()}
        
        return jsonify({
            "user_id": current_user.id,
            "economics": econ_data,
            "source": "redis_cache"
        })
        
    except Exception as e:
        logger.error(f"Error getting user economics: {e}")
        return jsonify({'error': 'Unable to get user economics'}), 500


@track_interactions_async_bp.route('/club/leaderboard', methods=['GET'])
@login_required
def club_leaderboard():
    """
    Get CLUB leaderboard from Redis cache.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get leaderboard from Redis
        leaderboard = redis_cache.get_leaderboard("leaderboard", start=0, end=49, with_scores=True)
        
        # Format leaderboard data
        formatted_leaderboard = []
        for member, score in leaderboard:
            if member.startswith("track:"):
                formatted_leaderboard.append({
                    "type": "track",
                    "id": int(member.split(":")[1]),
                    "score": float(score)
                })
            elif member.startswith("user:"):
                formatted_leaderboard.append({
                    "type": "user", 
                    "id": int(member.split(":")[1]),
                    "score": float(score)
                })
        
        return jsonify({
            "leaderboard": formatted_leaderboard,
            "total_entries": len(formatted_leaderboard),
            "source": "redis_cache"
        })
        
    except Exception as e:
        logger.error(f"Error getting CLUB leaderboard: {e}")
        return jsonify({'error': 'Unable to get CLUB leaderboard'}), 500


@track_interactions_async_bp.route('/club/user/<int:user_id>', methods=['GET'])
@login_required
def get_user_club_profile_async(user_id):
    """
    Async endpoint to get user CLUB profile.
    Redirects to main CLUB routes for consistency.
    """
    try:
        return club_bp.view_functions['get_user_club_profile'](user_id)
    except Exception as e:
        logger.error(f"Error in async CLUB profile: {e}")
        return jsonify({'error': 'Unable to get CLUB profile'}), 500


@track_interactions_async_bp.route('/club/track/<int:track_id>', methods=['GET'])
@login_required
def get_track_club_profile_async(track_id):
    """
    Async endpoint to get track CLUB profile.
    Redirects to main CLUB routes for consistency.
    """
    try:
        return club_bp.view_functions['get_track_club_profile'](track_id)
    except Exception as e:
        logger.error(f"Error in async CLUB track profile: {e}")
        return jsonify({'error': 'Unable to get track CLUB profile'}), 500


@track_interactions_async_bp.route('/health', methods=['GET'])
def health_check():
    """
    Health check endpoint for async interactions system.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({
                "status": "unhealthy",
                "error": "Redis cache not available"
            }), 503
        
        redis_health = redis_cache.health_check()
        
        return jsonify({
            "status": "healthy",
            "redis": redis_health,
            "timestamp": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({
            "status": "unhealthy",
            "error": str(e)
        }), 500
