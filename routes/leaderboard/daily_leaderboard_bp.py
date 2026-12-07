"""
Daily Leaderboard Blueprint
Extracted from nested ki_index functionality
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from flask import Blueprint, request, jsonify
from flask_login import current_user
from flask_login import login_required
from sqlalchemy import desc, asc, func
from sqlalchemy.orm import joinedload

# Import models and helpers
from models import db, User, Track, TInteraction, UserListening
from helpers_complete import *

logger = logging.getLogger(__name__)

# Create blueprint
daily_leaderboard_bp = Blueprint('daily_leaderboard', __name__)

# =============================================================================
# DAILY LEADERBOARD ENDPOINTS
# =============================================================================

@daily_leaderboard_bp.route('/daily', methods=['GET'])
def get_daily_leaderboard():
    """Get daily leaderboard with multiple categories."""
    try:
        page, per_page = get_pagination_params()
        sort_field, sort_order = get_sort_params('score', 'desc')
        filter_params = get_filter_params()
        
        # Calculate today's start
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Base query
        query = db.session.query(
            User,
            func.coalesce(User.daily_score, 0).label('daily_score'),
            func.coalesce(User.daily_plays, 0).label('daily_plays'),
            func.coalesce(User.daily_likes, 0).label('daily_likes'),
            func.coalesce(User.daily_downloads, 0).label('daily_downloads'),
            func.coalesce(User.daily_uploads, 0).label('daily_uploads')
        ).filter(
            User.daily_score > 0  # Only users with activity
        )
        
        # Apply filters
        if filter_params.get('start_date'):
            query = query.filter(User.created_at >= filter_params['start_date'])
        
        if filter_params.get('end_date'):
            query = query.filter(User.created_at <= filter_params['end_date'])
        
        if filter_params.get('search'):
            search_term = f"%{filter_params['search']}%"
            query = query.filter(User.username.ilike(search_term))
        
        # Apply sorting
        if sort_field == 'score':
            if sort_order == 'desc':
                query = query.order_by(desc('daily_score'))
            else:
                query = query.order_by(asc('daily_score'))
        elif sort_field == 'plays':
            if sort_order == 'desc':
                query = query.order_by(desc('daily_plays'))
            else:
                query = query.order_by(asc('daily_plays'))
        elif sort_field == 'likes':
            if sort_order == 'desc':
                query = query.order_by(desc('daily_likes'))
            else:
                query = query.order_by(asc('daily_likes'))
        elif sort_field == 'downloads':
            if sort_order == 'desc':
                query = query.order_by(desc('daily_downloads'))
            else:
                query = query.order_by(asc('daily_downloads'))
        elif sort_field == 'uploads':
            if sort_order == 'desc':
                query = query.order_by(desc('daily_uploads'))
            else:
                query = query.order_by(asc('daily_uploads'))
        else:
            query = query.order_by(desc('daily_score'))  # Default
        
        # Paginate
        users = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        # Format response
        leaderboard_data = []
        for user in users.items:
            leaderboard_data.append({
                'user_id': user.id,
                'username': user.username,
                'tier': get_tier_from_score(user.daily_score or 0),
                'tier_color': get_tier_color(get_tier_from_score(user.daily_score or 0)),
                'daily_score': float(user.daily_score or 0),
                'daily_plays': int(user.daily_plays or 0),
                'daily_likes': int(user.daily_likes or 0),
                'daily_downloads': int(user.daily_downloads or 0),
                'daily_uploads': int(user.daily_uploads or 0),
                'total_score': float(user.total_score or 0),
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'last_active': user.last_active.isoformat() if user.last_active else None
            })
        
        return jsonify(create_success_response({
            'leaderboard': leaderboard_data,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': users.total,
                'pages': users.pages,
                'has_next': users.has_next,
                'has_prev': users.has_prev
            },
            'filters': filter_params,
            'sort': {'field': sort_field, 'order': sort_order},
            'date_range': {
                'start': today_start.isoformat(),
                'end': (today_start + timedelta(days=1)).isoformat()
            }
        }))
        
    except Exception as e:
        logger.error(f"Error getting daily leaderboard: {e}")
        return jsonify(create_error_response("Failed to get daily leaderboard")), 500

@daily_leaderboard_bp.route('/daily/top', methods=['GET'])
def get_daily_top_users():
    """Get top daily performers across all categories."""
    try:
        # Get top users for each category
        top_scores = db.session.query(
            User.username, func.coalesce(User.daily_score, 0).label('score')
        ).filter(User.daily_score > 0).order_by(desc('score')).limit(10).all()
        
        top_plays = db.session.query(
            User.username, func.coalesce(User.daily_plays, 0).label('plays')
        ).filter(User.daily_plays > 0).order_by(desc('plays')).limit(10).all()
        
        top_likes = db.session.query(
            User.username, func.coalesce(User.daily_likes, 0).label('likes')
        ).filter(User.daily_likes > 0).order_by(desc('likes')).limit(10).all()
        
        top_downloads = db.session.query(
            User.username, func.coalesce(User.daily_downloads, 0).label('downloads')
        ).filter(User.daily_downloads > 0).order_by(desc('downloads')).limit(10).all()
        
        top_uploads = db.session.query(
            User.username, func.coalesce(User.daily_uploads, 0).label('uploads')
        ).filter(User.daily_uploads > 0).order_by(desc('uploads')).limit(10).all()
        
        # Format response
        return jsonify(create_success_response({
            'top_scores': [
                {'username': user.username, 'score': float(user.daily_score or 0), 'tier': get_tier_from_score(user.daily_score or 0)}
                for user in top_scores
            ],
            'top_plays': [
                {'username': user.username, 'plays': int(user.daily_plays or 0), 'tier': get_tier_from_score(user.total_score or 0)}
                for user in top_plays
            ],
            'top_likes': [
                {'username': user.username, 'likes': int(user.daily_likes or 0), 'tier': get_tier_from_score(user.total_score or 0)}
                for user in top_likes
            ],
            'top_downloads': [
                {'username': user.username, 'downloads': int(user.daily_downloads or 0), 'tier': get_tier_from_score(user.total_score or 0)}
                for user in top_downloads
            ],
            'top_uploads': [
                {'username': user.username, 'uploads': int(user.daily_uploads or 0), 'tier': get_tier_from_score(user.total_score or 0)}
                for user in top_uploads
            ]
        }))
        
    except Exception as e:
        logger.error(f"Error getting daily top users: {e}")
        return jsonify(create_error_response("Failed to get daily top users")), 500

@daily_leaderboard_bp.route('/daily/user/<int:user_id>', methods=['GET'])
@login_required
def get_user_daily_stats(user_id: int):
    """Get detailed daily statistics for a specific user."""
    try:
        user = User.query.get(user_id)
        
        if not user:
            return jsonify(create_error_response("User not found")), 404
        
        # Get user's daily activity
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Query user's daily interactions
        daily_plays = UserListening.query.filter(
            UserListening.user_id == user_id,
            UserListening.listened_at >= today_start
        ).count()
        
        daily_likes = TInteraction.query.filter(
            TInteraction.user_id == user_id,
            TInteraction.interaction_type == 'like',
            TInteraction.timestamp >= today_start
        ).count()
        
        daily_downloads = TInteraction.query.filter(
            TInteraction.user_id == user_id,
            TInteraction.interaction_type == 'download',
            TInteraction.timestamp >= today_start
        ).count()
        
        daily_uploads = Track.query.filter(
            Track.user_id == user_id,
            Track.uploaded_at >= today_start
        ).count()
        
        # Get user's rank
        score_rank = db.session.query(func.count(User.id)).filter(
            User.daily_score > (user.daily_score or 0)
        ).scalar() + 1
        
        plays_rank = db.session.query(func.count(User.id)).filter(
            User.daily_plays > (user.daily_plays or 0)
        ).scalar() + 1
        
        likes_rank = db.session.query(func.count(User.id)).filter(
            User.daily_likes > (user.daily_likes or 0)
        ).scalar() + 1
        
        return jsonify(create_success_response({
            'user_id': user.id,
            'username': user.username,
            'daily_stats': {
                'score': float(user.daily_score or 0),
                'plays': daily_plays,
                'likes': daily_likes,
                'downloads': daily_downloads,
                'uploads': daily_uploads,
                'total_score': float(user.total_score or 0)
            },
            'ranks': {
                'score_rank': score_rank,
                'plays_rank': plays_rank,
                'likes_rank': likes_rank
            },
            'tier': get_tier_from_score(user.daily_score or 0),
            'tier_color': get_tier_color(get_tier_from_score(user.daily_score or 0))
        }))
        
    except Exception as e:
        logger.error(f"Error getting user daily stats: {e}")
        return jsonify(create_error_response("Failed to get user daily stats")), 500

@daily_leaderboard_bp.route('/daily/reset', methods=['POST'])
@login_required
def reset_daily_stats():
    """Reset daily statistics (admin only)."""
    try:
        if not current_user.is_admin:
            return jsonify(create_error_response("Admin access required")), 403
        
        # Reset all daily stats to 0
        db.session.query(User).update({
            'daily_score': 0,
            'daily_plays': 0,
            'daily_likes': 0,
            'daily_downloads': 0,
            'daily_uploads': 0
        })
        
        db.session.commit()
        
        log_user_action(current_user.id, 'daily_stats_reset')
        
        return jsonify(create_success_response({
            'message': 'Daily statistics reset successfully'
        }))
        
    except Exception as e:
        logger.error(f"Error resetting daily stats: {e}")
        db.session.rollback()
        return jsonify(create_error_response("Failed to reset daily stats")), 500
