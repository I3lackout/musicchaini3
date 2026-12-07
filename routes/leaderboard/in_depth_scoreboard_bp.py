"""
In-Depth Scoreboard Blueprint
Extracted from nested ki_index functionality
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import json

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from flask import Blueprint, request, jsonify
from flask_login import current_user
from flask_login import login_required
from sqlalchemy import desc, asc, func, and_
from sqlalchemy.orm import joinedload

# Import models and helpers
from models import db, User, Track, TInteraction, UserListening
from helpers_complete import *

logger = logging.getLogger(__name__)

# Create blueprint
in_depth_scoreboard_bp = Blueprint('in_depth_scoreboard', __name__)

# =============================================================================
# IN-DEPTH SCOREBOARD ENDPOINTS
# =============================================================================

@in_depth_scoreboard_bp.route('/in-depth', methods=['GET'])
def get_in_depth_scoreboard():
    """Get comprehensive in-depth scoreboard with multiple metrics."""
    try:
        page, per_page = get_pagination_params()
        sort_field, sort_order = get_sort_params('total_score', 'desc')
        filter_params = get_filter_params()
        
        # Base query with joins
        query = db.session.query(User).options(
            joinedload(User.tracks),
            joinedload(User.interactions)
        )
        
        # Apply filters
        if filter_params.get('tier'):
            tier_score = get_tier_threshold(filter_params['tier'])
            query = query.filter(User.total_score >= tier_score)
        
        if filter_params.get('start_date'):
            query = query.filter(User.created_at >= filter_params['start_date'])
        
        if filter_params.get('end_date'):
            query = query.filter(User.created_at <= filter_params['end_date'])
        
        if filter_params.get('search'):
            search_term = f"%{filter_params['search']}%"
            query = query.filter(User.username.ilike(search_term))
        
        # Apply sorting
        if sort_field == 'total_score':
            if sort_order == 'desc':
                query = query.order_by(desc(User.total_score))
            else:
                query = query.order_by(asc(User.total_score))
        elif sort_field == 'daily_score':
            if sort_order == 'desc':
                query = query.order_by(desc(User.daily_score))
            else:
                query = query.order_by(asc(User.daily_score))
        elif sort_field == 'total_plays':
            if sort_order == 'desc':
                query = query.order_by(desc(User.total_plays))
            else:
                query = query.order_by(asc(User.total_plays))
        elif sort_field == 'total_likes':
            if sort_order == 'desc':
                query = query.order_by(desc(User.total_likes))
            else:
                query = query.order_by(asc(User.total_likes))
        elif sort_field == 'total_downloads':
            if sort_order == 'desc':
                query = query.order_by(desc(User.total_downloads))
            else:
                query = query.order_by(asc(User.total_downloads))
        elif sort_field == 'total_uploads':
            if sort_order == 'desc':
                query = query.order_by(desc(User.total_uploads))
            else:
                query = query.order_by(asc(User.total_uploads))
        elif sort_field == 'created_at':
            if sort_order == 'desc':
                query = query.order_by(desc(User.created_at))
            else:
                query = query.order_by(asc(User.created_at))
        else:
            query = query.order_by(desc(User.total_score))  # Default
        
        # Paginate
        users = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        # Format response with comprehensive stats
        scoreboard_data = []
        for user in users.items:
            # Calculate additional metrics
            user_tracks = Track.query.filter_by(user_id=user.id).all()
            
            total_plays = sum(track.play_count or 0 for track in user_tracks)
            total_likes = sum(track.like_count or 0 for track in user_tracks)
            total_downloads = sum(track.download_count or 0 for track in user_tracks)
            total_uploads = len(user_tracks)
            
            # Calculate engagement rate
            days_since_creation = (datetime.utcnow() - user.created_at).days
            engagement_rate = 0
            if days_since_creation > 0:
                engagement_rate = (total_plays + total_likes + total_downloads) / days_since_creation
            
            # Calculate growth metrics
            score_velocity = user.daily_score - (user.total_score - user.daily_score) if user.total_score else 0
            score_acceleration = user.daily_score - (user.daily_score - score_velocity) if score_velocity else 0
            
            scoreboard_data.append({
                'user_id': user.id,
                'username': user.username,
                'tier': get_tier_from_score(user.total_score or 0),
                'tier_color': get_tier_color(get_tier_from_score(user.total_score or 0)),
                'tier_emoji': get_tier_emoji(get_tier_from_score(user.total_score or 0)),
                'total_score': float(user.total_score or 0),
                'daily_score': float(user.daily_score or 0),
                'score_velocity': float(score_velocity),
                'score_acceleration': float(score_acceleration),
                'total_plays': total_plays,
                'total_likes': total_likes,
                'total_downloads': total_downloads,
                'total_uploads': total_uploads,
                'engagement_rate': float(engagement_rate),
                'tracks_count': len(user_tracks),
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'last_active': user.last_active.isoformat() if user.last_active else None,
                'is_verified': user.is_verified,
                'is_premium': user.is_premium,
                'is_admin': user.is_admin,
                'growth_trend': 'rising' if score_velocity > 1.0 else 'stable' if abs(score_velocity) <= 1.0 else 'declining' if score_velocity < -1.0 else 'stable'
            })
        
        return jsonify(create_success_response({
            'scoreboard': scoreboard_data,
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
            'statistics': {
                'total_users': users.total,
                'average_score': sum(user['total_score'] for user in scoreboard_data) / len(scoreboard_data) if scoreboard_data else 0,
                'average_daily_score': sum(user['daily_score'] for user in scoreboard_data) / len(scoreboard_data) if scoreboard_data else 0,
                'total_plays': sum(user['total_plays'] for user in scoreboard_data),
                'total_likes': sum(user['total_likes'] for user in scoreboard_data),
                'total_downloads': sum(user['total_downloads'] for user in scoreboard_data),
                'total_uploads': sum(user['total_uploads'] for user in scoreboard_data),
                'verified_users': sum(1 for user in scoreboard_data if user['is_verified']),
                'premium_users': sum(1 for user in scoreboard_data if user['is_premium']),
                'rising_users': sum(1 for user in scoreboard_data if user['growth_trend'] == 'rising'),
                'declining_users': sum(1 for user in scoreboard_data if user['growth_trend'] == 'declining')
            }
        }))
        
    except Exception as e:
        logger.error(f"Error getting in-depth scoreboard: {e}")
        return jsonify(create_error_response("Failed to get in-depth scoreboard")), 500

@in_depth_scoreboard_bp.route('/in-depth/trends', methods=['GET'])
def get_score_trends():
    """Get score trends and analytics."""
    try:
        # Get time ranges
        days_7 = datetime.utcnow() - timedelta(days=7)
        days_30 = datetime.utcnow() - timedelta(days=30)
        days_90 = datetime.utcnow() - timedelta(days=90)
        
        # Get user statistics for different periods
        users_7 = db.session.query(User).filter(User.created_at >= days_7).all()
        users_30 = db.session.query(User).filter(User.created_at >= days_30).all()
        users_90 = db.session.query(User).filter(User.created_at >= days_90).all()
        
        # Calculate trends
        def calculate_trend_metrics(users, period_name):
            if not users:
                return {}
            
            avg_score = sum(user.total_score or 0 for user in users) / len(users)
            avg_daily_score = sum(user.daily_score or 0 for user in users) / len(users)
            total_plays = sum(user.total_plays or 0 for user in users)
            total_likes = sum(user.total_likes or 0 for user in users)
            total_downloads = sum(user.total_downloads or 0 for user in users)
            
            return {
                'period': period_name,
                'user_count': len(users),
                'average_score': avg_score,
                'average_daily_score': avg_daily_score,
                'total_plays': total_plays,
                'total_likes': total_likes,
                'total_downloads': total_downloads,
                'score_distribution': {
                    'iron': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Iron'),
                    'bronze': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Bronze'),
                    'silver': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Silver'),
                    'gold': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Gold'),
                    'platinum': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Platinum'),
                    'emerald': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Emerald'),
                    'diamond': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Diamond'),
                    'saphir': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Saphir'),
                    'pearl': sum(1 for user in users if get_tier_from_score(user.total_score or 0) == 'Pearl')
                },
                'engagement_metrics': {
                    'avg_plays_per_user': total_plays / len(users),
                    'avg_likes_per_user': total_likes / len(users),
                    'avg_downloads_per_user': total_downloads / len(users)
                }
            }
        
        trends_7 = calculate_trend_metrics(users_7, '7_days')
        trends_30 = calculate_trend_metrics(users_30, '30_days')
        trends_90 = calculate_trend_metrics(users_90, '90_days')
        
        return jsonify(create_success_response({
            'trends': {
                '7_days': trends_7,
                '30_days': trends_30,
                '90_days': trends_90
            },
            'comparisons': {
                '7_vs_30': {
                    'score_growth': ((trends_30['average_score'] - trends_7['average_score']) / trends_7['average_score'] * 100) if trends_7['average_score'] > 0 else 0,
                    'engagement_growth': ((trends_30['engagement_metrics']['avg_plays_per_user'] - trends_7['engagement_metrics']['avg_plays_per_user']) / trends_7['engagement_metrics']['avg_plays_per_user'] * 100) if trends_7['engagement_metrics']['avg_plays_per_user'] > 0 else 0
                },
                '30_vs_90': {
                    'score_growth': ((trends_90['average_score'] - trends_30['average_score']) / trends_30['average_score'] * 100) if trends_30['average_score'] > 0 else 0,
                    'engagement_growth': ((trends_90['engagement_metrics']['avg_plays_per_user'] - trends_30['engagement_metrics']['avg_plays_per_user']) / trends_30['engagement_metrics']['avg_plays_per_user'] * 100) if trends_30['engagement_metrics']['avg_plays_per_user'] > 0 else 0
                }
            },
            'insights': {
                'growth_rate': 'accelerating' if trends_90['average_score'] > trends_7['average_score'] else 'declining' if trends_90['average_score'] < trends_7['average_score'] else 'stable',
                'engagement_trend': 'increasing' if trends_90['engagement_metrics']['avg_plays_per_user'] > trends_7['engagement_metrics']['avg_plays_per_user'] else 'decreasing' if trends_90['engagement_metrics']['avg_plays_per_user'] < trends_7['engagement_metrics']['avg_plays_per_user'] else 'stable',
                'tier_migration': analyze_tier_migration(trends_7, trends_30, trends_90)
            }
        }))
        
    except Exception as e:
        logger.error(f"Error getting score trends: {e}")
        return jsonify(create_error_response("Failed to get score trends")), 500

@in_depth_scoreboard_bp.route('/in-depth/user/<int:user_id>/analytics', methods=['GET'])
@login_required
def get_user_analytics(user_id: int):
    """Get detailed analytics for a specific user."""
    try:
        user = User.query.get(user_id)
        
        if not user:
            return jsonify(create_error_response("User not found")), 404
        
        # Get user's tracks
        tracks = Track.query.filter_by(user_id=user.id).all()
        
        # Calculate detailed metrics
        track_analytics = []
        for track in tracks:
            # Get track interactions
            plays = UserListening.query.filter_by(track_id=track.id).count()
            likes = TInteraction.query.filter_by(track_id=track.id, interaction_type='like').count()
            downloads = TInteraction.query.filter_by(track_id=track.id, interaction_type='download').count()
            shares = TInteraction.query.filter_by(track_id=track.id, interaction_type='share').count()
            
            # Calculate performance metrics
            total_interactions = plays + likes + downloads + shares
            engagement_rate = total_interactions / max(1, (datetime.utcnow() - track.uploaded_at).days) if track.uploaded_at else 1
            
            track_analytics.append({
                'track_id': track.id,
                'title': track.title,
                'artist': track.artist,
                'genre': track.genre,
                'duration': track.duration,
                'uploaded_at': track.uploaded_at.isoformat() if track.uploaded_at else None,
                'interactions': {
                    'plays': plays,
                    'likes': likes,
                    'downloads': downloads,
                    'shares': shares,
                    'total': total_interactions
                },
                'performance': {
                    'engagement_rate': float(engagement_rate),
                    'performance_score': (plays * 1.0 + likes * 2.0 + downloads * 3.0 + shares * 1.5) / max(1, (datetime.utcnow() - track.uploaded_at).days) if track.uploaded_at else 1,
                    'viral_potential': 'high' if engagement_rate > 5.0 else 'medium' if engagement_rate > 2.0 else 'low'
                },
                'revenue': {
                    'estimated': total_interactions * 0.01,  # Estimated revenue per interaction
                    'daily_average': total_interactions * 0.01 / max(1, (datetime.utcnow() - track.uploaded_at).days) if track.uploaded_at else 1,
                }
            })
        
        # User summary
        total_track_interactions = sum(track['interactions']['total'] for track in track_analytics)
        total_estimated_revenue = sum(track['revenue']['estimated'] for track in track_analytics)
        
        # Calculate growth metrics
        user_growth_rate = 0
        if user.created_at:
            days_since_creation = (datetime.utcnow() - user.created_at).days
            if days_since_creation > 0:
                user_growth_rate = (len(tracks) / days_since_creation) * 30  # Monthly average
        
        return jsonify(create_success_response({
            'user': {
                'id': user.id,
                'username': user.username,
                'tier': get_tier_from_score(user.total_score or 0),
                'tier_color': get_tier_color(get_tier_from_score(user.total_score or 0)),
                'total_score': float(user.total_score or 0),
                'daily_score': float(user.daily_score or 0),
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'growth_rate': float(user_growth_rate)
            },
            'track_analytics': track_analytics,
            'summary': {
                'total_tracks': len(tracks),
                'total_interactions': total_track_interactions,
                'total_estimated_revenue': float(total_estimated_revenue),
                'average_interactions_per_track': total_track_interactions / len(tracks) if tracks else 0,
                'top_performing_track': max(track_analytics, key=lambda x: x['performance']['performance_score']) if track_analytics else None,
                'viral_tracks': [track for track in track_analytics if track['performance']['viral_potential'] == 'high']
            }
        }))
        
    except Exception as e:
        logger.error(f"Error getting user analytics: {e}")
        return jsonify(create_error_response("Failed to get user analytics")), 500

# Helper functions
def analyze_tier_migration(trends_7, trends_30, trends_90):
    """Analyze tier migration patterns."""
    migration_7_30 = {}
    migration_30_90 = {}
    
    for tier in ['iron', 'bronze', 'silver', 'gold', 'platinum', 'emerald', 'diamond', 'saphir', 'pearl']:
        count_7 = trends_7['score_distribution'].get(tier, 0)
        count_30 = trends_30['score_distribution'].get(tier, 0)
        count_90 = trends_90['score_distribution'].get(tier, 0)
        
        migration_7_30[tier] = {
            'from_7': count_7,
            'to_30': count_30,
            'change': count_30 - count_7,
            'percentage': (count_30 / count_7 * 100) - 100 if count_7 > 0 else 0
        }
        
        migration_30_90[tier] = {
            'from_30': count_30,
            'to_90': count_90,
            'change': count_90 - count_30,
            'percentage': (count_90 / count_30 * 100) - 100 if count_30 > 0 else 0
        }
    
    return {
        '7_to_30_days': migration_7_30,
        '30_to_90_days': migration_30_90,
        'insights': {
            'most_growth_tier': max(migration_7_30.items(), key=lambda x: x[1]['percentage']),
            'most_decline_tier': max(migration_30_90.items(), key=lambda x: x[1]['percentage']),
            'overall_migration_trend': 'positive' if sum(m['percentage'] for m in migration_7_30.values()) > sum(m['percentage'] for m in migration_30_90.values()) else 'negative'
        }
    }

def calculate_engagement_score(plays, likes, downloads, shares, days_since_upload):
    """Calculate engagement score based on interactions."""
    if days_since_upload == 0:
        return 0.0
    
    # Weight different interaction types
    weighted_score = (plays * 1.0 + likes * 2.0 + downloads * 3.0 + shares * 1.5) / days_since_upload
    
    # Apply time decay (older tracks get higher scores)
    time_factor = min(1.0, 30.0 / days_since_upload)
    
    return weighted_score * time_factor
