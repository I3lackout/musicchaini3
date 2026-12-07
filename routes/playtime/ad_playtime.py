"""
Ad Playtime Routes
Handles advertisement playtime tracking with economic integration and blockchain support.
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
    from models import User, AdvertisingCampaign, AdPlaytime, AdvertisingView, MusicChainLog
    from utils.logging import log_track_event
    # These will be available when the routes are loaded in app.py context
    db = None
    safe_commit = None
    AIA_POINTS_PER_SECOND = 0.25
    AIA_MIN_SECONDS = 6
except ImportError:
    # Fallback for testing
    User = None
    AdvertisingCampaign = None
    AdPlaytime = None
    AdvertisingView = None
    MusicChainLog = None
    
    # Create mock decorators for testing
    def login_required(f):
        return f
    
    log_track_event = lambda *args, **kwargs: None
    db = None
    safe_commit = lambda session: None
    AIA_POINTS_PER_SECOND = 0.25
    AIA_MIN_SECONDS = 6

# Create blueprint
ad_playtime_bp = Blueprint('ad_playtime', __name__)

logger = logging.getLogger(__name__)


@ad_playtime_bp.route('/<int:campaign_id>/start', methods=['POST'])
@login_required
def start_ad_playtime(campaign_id):
    """Start tracking playtime for an advertisement campaign."""
    try:
        campaign = db.session.get(AdvertisingCampaign, campaign_id)
        if not campaign:
            return jsonify({"error": "Campaign not found"}), 404
        
        if not campaign.is_active:
            return jsonify({"error": "Campaign is not active"}), 400
        
        # Check daily limit
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        
        daily_views = AdvertisingView.query.filter(
            AdvertisingView.user_id == current_user.id,
            AdvertisingView.timestamp >= today_start,
            AdvertisingView.timestamp < today_end
        ).count()
        
        if daily_views >= 3:  # AD_DAILY_CLAIM_LIMIT
            return jsonify({"error": "Daily view limit reached"}), 400
        
        # Check if user already has an active session for this campaign
        active_session = AdPlaytime.query.filter_by(
            user_id=current_user.id,
            campaign_id=campaign_id,
            is_active=True
        ).first()
        
        if active_session:
            return jsonify({"error": "Already have an active session for this campaign"}), 400
        
        # Create new playtime session
        playtime = AdPlaytime(
            user_id=current_user.id,
            campaign_id=campaign_id,
            start_time=datetime.utcnow(),
            is_active=True,
            total_seconds=0.0
        )
        
        db.session.add(playtime)
        safe_commit(db.session)
        
        # Log the start
        log_track_event("ad.playtime_started",
                       user_id=current_user.id,
                       campaign_id=campaign_id,
                       playtime_id=playtime.id)
        
        return jsonify({
            "message": "Ad playtime started",
            "playtime_id": playtime.id,
            "campaign_id": campaign_id,
            "start_time": playtime.start_time.isoformat(),
            "campaign_title": campaign.title
        }), 200

    except Exception as e:
        logger.error(f"Error starting ad playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to start ad playtime"}), 500


@ad_playtime_bp.route('/<int:campaign_id>/update', methods=['POST'])
@login_required
def update_ad_playtime(campaign_id):
    """Update playtime for an active ad session."""
    try:
        data = request.get_json()
        seconds_played = data.get('seconds_played', 0)
        
        if seconds_played <= 0:
            return jsonify({"error": "Invalid playtime"}), 400
        
        # Find active session
        active_session = AdPlaytime.query.filter_by(
            user_id=current_user.id,
            campaign_id=campaign_id,
            is_active=True
        ).first()
        
        if not active_session:
            return jsonify({"error": "No active session found for this campaign"}), 404
        
        # Update playtime
        active_session.total_seconds += seconds_played
        active_session.last_update = datetime.utcnow()
        
        # Calculate AIA points
        aia_points = max(AIA_POINTS_PER_SECOND * seconds_played, 1.0)
        
        # Calculate economic rewards based on playtime
        base_reward_rate = 0.0015  # Example: 0.0015 McCC per second
        mccc_reward = seconds_played * base_reward_rate
        
        # Update user AIA points and balance
        current_user.ad_interaction_points = (current_user.ad_interaction_points or 0.0) + aia_points
        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + mccc_reward
        
        safe_commit(db.session)
        
        # Blockchain integration
        try:
            from app import store_pentablock
            store_pentablock({
                "pentablock_type": "AD_PLAYTIME_UPDATE",
                "source_user": current_user.id,
                "campaign_id": campaign_id,
                "seconds_played": seconds_played,
                "aia_points": aia_points,
                "mccc_reward": mccc_reward,
                "playtime_id": active_session.id
            })
        except ImportError:
            logger.warning("store_pentablock not available, blockchain integration skipped")
        
        # Log the update
        log_track_event("ad.playtime_updated",
                       user_id=current_user.id,
                       campaign_id=campaign_id,
                       playtime_id=active_session.id,
                       seconds_played=seconds_played,
                       aia_points=aia_points,
                       mccc_reward=mccc_reward)
        
        return jsonify({
            "message": "Ad playtime updated",
            "playtime_id": active_session.id,
            "total_seconds": active_session.total_seconds,
            "seconds_played": seconds_played,
            "aia_points": aia_points,
            "mccc_reward": mccc_reward,
            "new_aia_points": current_user.ad_interaction_points,
            "new_balance": float(current_user.mccc_balance or 0.0)
        }), 200

    except Exception as e:
        logger.error(f"Error updating ad playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to update ad playtime"}), 500


@ad_playtime_bp.route('/<int:campaign_id>/complete', methods=['POST'])
@login_required
def complete_ad_playtime(campaign_id):
    """Complete an ad playtime session."""
    try:
        data = request.get_json()
        final_seconds = data.get('final_seconds', 0)
        
        # Find active session
        active_session = AdPlaytime.query.filter_by(
            user_id=current_user.id,
            campaign_id=campaign_id,
            is_active=True
        ).first()
        
        if not active_session:
            return jsonify({"error": "No active session found for this campaign"}), 404
        
        # Validate minimum viewing time
        if active_session.total_seconds < AIA_MIN_SECONDS:
            return jsonify({"error": f"Viewing time too short. Minimum is {AIA_MIN_SECONDS} seconds."}), 400
        
        # Complete the session
        active_session.is_active = False
        active_session.end_time = datetime.utcnow()
        active_session.total_seconds = max(active_session.total_seconds, final_seconds)
        
        # Calculate final AIA points and rewards
        aia_points = max(AIA_POINTS_PER_SECOND * active_session.total_seconds, 1.0)
        base_reward_rate = 0.0015  # Example: 0.0015 McCC per second
        mccc_reward = active_session.total_seconds * base_reward_rate
        
        # Create advertising view record
        ad_view = AdvertisingView(
            campaign_id=campaign_id,
            user_id=current_user.id,
            seconds_viewed=active_session.total_seconds,
            reward_mccc=mccc_reward,
            reward_fuel=0.0,
            reward_gas=0.0,
            aia_points=aia_points,
            aia_status="earned"
        )
        
        db.session.add(ad_view)
        
        # Update campaign totals
        campaign = db.session.get(AdvertisingCampaign, campaign_id)
        if campaign:
            campaign.total_reward_mccc = (campaign.total_reward_mccc or 0.0) + mccc_reward
            campaign.total_aia_points = (campaign.total_aia_points or 0.0) + aia_points
            campaign.total_views = (campaign.total_views or 0) + 1
        
        # Update user stats
        current_user.ad_seconds_viewed = (current_user.ad_seconds_viewed or 0.0) + active_session.total_seconds
        current_user.ad_interaction_points = (current_user.ad_interaction_points or 0.0) + aia_points
        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + mccc_reward
        
        safe_commit(db.session)
        
        # Blockchain integration
        try:
            from app import store_pentablock
            store_pentablock({
                "pentablock_type": "AD_PLAYTIME_COMPLETE",
                "source_user": current_user.id,
                "campaign_id": campaign_id,
                "total_seconds": active_session.total_seconds,
                "aia_points": aia_points,
                "mccc_reward": mccc_reward,
                "playtime_id": active_session.id,
                "view_id": ad_view.id,
                "session_duration": (active_session.end_time - active_session.start_time).total_seconds()
            })
        except ImportError:
            logger.warning("store_pentablock not available, blockchain integration skipped")
        
        # Log the completion
        log_track_event("ad.playtime_completed",
                       user_id=current_user.id,
                       campaign_id=campaign_id,
                       playtime_id=active_session.id,
                       total_seconds=active_session.total_seconds,
                       aia_points=aia_points,
                       mccc_reward=mccc_reward)
        
        return jsonify({
            "message": "Ad playtime completed",
            "playtime_id": active_session.id,
            "view_id": ad_view.id,
            "total_seconds": active_session.total_seconds,
            "session_duration": (active_session.end_time - active_session.start_time).total_seconds(),
            "aia_points": aia_points,
            "mccc_reward": mccc_reward,
            "new_aia_points": current_user.ad_interaction_points,
            "new_balance": float(current_user.mccc_balance or 0.0)
        }), 200

    except Exception as e:
        logger.error(f"Error completing ad playtime: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to complete ad playtime"}), 500


@ad_playtime_bp.route('/<int:campaign_id>/stats', methods=['GET'])
@login_required
def get_ad_playtime_stats(campaign_id):
    """Get playtime statistics for an advertisement campaign."""
    try:
        campaign = db.session.get(AdvertisingCampaign, campaign_id)
        if not campaign:
            return jsonify({"error": "Campaign not found"}), 404
        
        # Get user's playtime stats for this campaign
        user_stats = db.session.query(
            func.count(AdPlaytime.id).label('total_sessions'),
            func.sum(AdPlaytime.total_seconds).label('total_seconds'),
            func.avg(AdPlaytime.total_seconds).label('avg_session_seconds')
        ).filter_by(
            user_id=current_user.id,
            campaign_id=campaign_id
        ).first()
        
        # Get recent sessions
        recent_sessions = AdPlaytime.query.filter_by(
            user_id=current_user.id,
            campaign_id=campaign_id
        ).order_by(AdPlaytime.start_time.desc()).limit(10).all()
        
        # Get global stats
        global_stats = db.session.query(
            func.count(AdPlaytime.id).label('total_sessions'),
            func.sum(AdPlaytime.total_seconds).label('total_seconds'),
            func.count(func.distinct(AdPlaytime.user_id)).label('unique_viewers')
        ).filter_by(campaign_id=campaign_id).first()
        
        # Get user's advertising views
        user_views = AdvertisingView.query.filter_by(
            user_id=current_user.id,
            campaign_id=campaign_id
        ).order_by(AdvertisingView.timestamp.desc()).limit(5).all()
        
        return jsonify({
            "campaign": {
                "id": campaign.id,
                "title": campaign.title,
                "is_active": campaign.is_active,
                "total_views": campaign.total_views or 0,
                "total_aia_points": campaign.total_aia_points or 0.0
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
            "recent_sessions": [
                {
                    "id": session.id,
                    "start_time": session.start_time.isoformat(),
                    "end_time": session.end_time.isoformat() if session.end_time else None,
                    "total_seconds": session.total_seconds,
                    "is_active": session.is_active
                }
                for session in recent_sessions
            ],
            "recent_views": [
                {
                    "id": view.id,
                    "timestamp": view.timestamp.isoformat(),
                    "seconds_viewed": view.seconds_viewed,
                    "aia_points": view.aia_points,
                    "reward_mccc": view.reward_mccc,
                    "aia_status": view.aia_status
                }
                for view in user_views
            ]
        }), 200

    except Exception as e:
        logger.error(f"Error getting ad playtime stats: {str(e)}")
        return jsonify({"error": "Failed to get ad playtime stats"}), 500


def register_ad_playtime_routes(app):
    """Register ad playtime routes with the Flask app."""
    app.register_blueprint(ad_playtime_bp, url_prefix='/playtime/ad')
