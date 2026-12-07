"""
TInteractions analytics routes module
Handles user_tinteraction*.html routes for detailed TInteraction analytics
"""

from flask import Blueprint, render_template, request, abort
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta
from math import ceil

from blockchain_models import (
    db, User, Track, TInteraction, User
)

# Create blueprint
tinteraction_analytics_bp = Blueprint('tinteraction_analytics', __name__, url_prefix='/analytics/tinteraction')


@tinteraction_analytics_bp.route('/listened', methods=['GET'])
@login_required
def tinteraction_listened():
    """TInteraction - tracks listened to analytics"""
    title = "🎧 TInteraction - Tracks You've Listened To 🎧"
    
    # Optimized query for listened tracks
    listened_data = (
        db.session.query(
            Track,
            User,
            TInteraction.listenings,
            TInteraction.playtime,
            TInteraction.last_listened_at,
            TInteraction.total_listenings
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.listenings > 0)
        .order_by(TInteraction.last_listened_at.desc())
        .all()
    )

    # Calculate analytics
    total_playtime = sum(t.playtime or 0 for t in listened_data)
    total_listens = sum(t.listenings or 0 for t in listened_data)
    avg_playtime_per_track = total_playtime / len(listened_data) if listened_data else 0
    most_listened_track = max(listened_data, key=lambda t: t.listenings or 0) if listened_data else None

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 20
    total_tracks = len(listened_data)
    total_pages = ceil(total_tracks / per_page)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_data = listened_data[start_idx:end_idx]

    return render_template(
        'user_tinteraction_listened.html',
        title=title,
        listened_data=paginated_data,
        total_playtime=total_playtime,
        total_listens=total_listens,
        avg_playtime_per_track=avg_playtime_per_track,
        most_listened_track=most_listened_track,
        page=page,
        total_pages=total_pages,
        per_page=per_page
    )


@tinteraction_analytics_bp.route('/liked', methods=['GET'])
@login_required
def tinteraction_liked():
    """TInteraction - tracks liked analytics"""
    title = "❤️ TInteraction - Tracks You've Liked ❤️"
    
    # Optimized query for liked tracks
    liked_data = (
        db.session.query(
            Track,
            User,
            TInteraction.like_count,
            TInteraction.last_liked_at,
            TInteraction.total_likes
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.like_count > 0)
        .order_by(TInteraction.last_liked_at.desc())
        .all()
    )

    # Calculate analytics
    total_likes = sum(t.like_count or 0 for t in liked_data)
    total_unique_tracks = len(liked_data)
    avg_likes_per_track = total_likes / total_unique_tracks if total_unique_tracks > 0 else 0
    most_liked_track = max(liked_data, key=lambda t: t.like_count or 0) if liked_data else None

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 20
    total_pages = ceil(total_unique_tracks / per_page)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_data = liked_data[start_idx:end_idx]

    return render_template(
        'user_tinteraction_liked.html',
        title=title,
        liked_data=paginated_data,
        total_likes=total_likes,
        total_unique_tracks=total_unique_tracks,
        avg_likes_per_track=avg_likes_per_track,
        most_liked_track=most_liked_track,
        page=page,
        total_pages=total_pages,
        per_page=per_page
    )


@tinteraction_analytics_bp.route('/boosted', methods=['GET'])
@login_required
def tinteraction_boosted():
    """TInteraction - tracks boosted analytics"""
    title = "⚡ TInteraction - Tracks You've Boosted ⚡"
    
    # Optimized query for boosted tracks
    boosted_data = (
        db.session.query(
            Track,
            User,
            TInteraction.boost_count,
            TInteraction.last_boosted_at,
            TInteraction.total_boosts,
            TInteraction.fuel_spent,
            TInteraction.gas_spent
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.boost_count > 0)
        .order_by(TInteraction.last_boosted_at.desc())
        .all()
    )

    # Calculate analytics
    total_boosts = sum(t.boost_count or 0 for t in boosted_data)
    total_fuel_spent = sum(t.fuel_spent or 0 for t in boosted_data)
    total_gas_spent = sum(t.gas_spent or 0 for t in boosted_data)
    total_unique_tracks = len(boosted_data)
    avg_boosts_per_track = total_boosts / total_unique_tracks if total_unique_tracks > 0 else 0
    most_boosted_track = max(boosted_data, key=lambda t: t.boost_count or 0) if boosted_data else None

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 20
    total_pages = ceil(total_unique_tracks / per_page)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_data = boosted_data[start_idx:end_idx]

    return render_template(
        'user_tinteraction_boosted.html',
        title=title,
        boosted_data=paginated_data,
        total_boosts=total_boosts,
        total_fuel_spent=total_fuel_spent,
        total_gas_spent=total_gas_spent,
        total_unique_tracks=total_unique_tracks,
        avg_boosts_per_track=avg_boosts_per_track,
        most_boosted_track=most_boosted_track,
        page=page,
        total_pages=total_pages,
        per_page=per_page
    )


@tinteraction_analytics_bp.route('/track_followed', methods=['GET'])
@login_required
def tinteraction_track_followed():
    """TInteraction - tracks followed analytics"""
    title = "⭐ TInteraction - Tracks You've Followed ⭐"
    
    # Optimized query for followed tracks
    followed_data = (
        db.session.query(
            Track,
            User,
            TInteraction.follow_count,
            TInteraction.last_followed_at,
            TInteraction.total_follows
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.follow_count > 0)
        .order_by(TInteraction.last_followed_at.desc())
        .all()
    )

    # Calculate analytics
    total_follows = sum(t.follow_count or 0 for t in followed_data)
    total_unique_tracks = len(followed_data)
    avg_follows_per_track = total_follows / total_unique_tracks if total_unique_tracks > 0 else 0
    most_followed_track = max(followed_data, key=lambda t: t.follow_count or 0) if followed_data else None

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 20
    total_pages = ceil(total_unique_tracks / per_page)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_data = followed_data[start_idx:end_idx]

    return render_template(
        'user_tinteraction_track_followed.html',
        title=title,
        followed_data=paginated_data,
        total_follows=total_follows,
        total_unique_tracks=total_unique_tracks,
        avg_follows_per_track=avg_follows_per_track,
        most_followed_track=most_followed_track,
        page=page,
        total_pages=total_pages,
        per_page=per_page
    )


@tinteraction_analytics_bp.route('/downloaded', methods=['GET'])
@login_required
def tinteraction_downloaded():
    """TInteraction - tracks downloaded analytics"""
    title = "📥 TInteraction - Tracks You've Downloaded 📥"
    
    # Optimized query for downloaded tracks
    downloaded_data = (
        db.session.query(
            Track,
            User,
            TInteraction.download_count,
            TInteraction.last_downloaded_at,
            TInteraction.total_downloads,
            TInteraction.file_size_downloaded
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.download_count > 0)
        .order_by(TInteraction.last_downloaded_at.desc())
        .all()
    )

    # Calculate analytics
    total_downloads = sum(t.download_count or 0 for t in downloaded_data)
    total_file_size = sum(t.file_size_downloaded or 0 for t in downloaded_data)
    total_unique_tracks = len(downloaded_data)
    avg_downloads_per_track = total_downloads / total_unique_tracks if total_unique_tracks > 0 else 0
    most_downloaded_track = max(downloaded_data, key=lambda t: t.download_count or 0) if downloaded_data else None
    avg_file_size = total_file_size / total_downloads if total_downloads > 0 else 0

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 20
    total_pages = ceil(total_unique_tracks / per_page)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_data = downloaded_data[start_idx:end_idx]

    return render_template(
        'user_tinteraction_downloaded.html',
        title=title,
        downloaded_data=paginated_data,
        total_downloads=total_downloads,
        total_file_size=total_file_size,
        total_unique_tracks=total_unique_tracks,
        avg_downloads_per_track=avg_downloads_per_track,
        most_downloaded_track=most_downloaded_track,
        avg_file_size=avg_file_size,
        page=page,
        total_pages=total_pages,
        per_page=per_page
    )


@tinteraction_analytics_bp.route('/commented', methods=['GET'])
@login_required
def tinteraction_commented():
    """TInteraction - tracks commented on analytics"""
    title = "💬 TInteraction - Tracks You've Commented On 💬"
    
    # Optimized query for commented tracks
    commented_data = (
        db.session.query(
            Track,
            User,
            TInteraction.comment_count,
            TInteraction.last_commented_at,
            TInteraction.total_comments,
            TInteraction.avg_comment_length
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.comment_count > 0)
        .order_by(TInteraction.last_commented_at.desc())
        .all()
    )

    # Calculate analytics
    total_comments = sum(t.comment_count or 0 for t in commented_data)
    total_unique_tracks = len(commented_data)
    avg_comments_per_track = total_comments / total_unique_tracks if total_unique_tracks > 0 else 0
    most_commented_track = max(commented_data, key=lambda t: t.comment_count or 0) if commented_data else None
    avg_comment_length = sum(t.avg_comment_length or 0 for t in commented_data) / total_unique_tracks if total_unique_tracks > 0 else 0

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 20
    total_pages = ceil(total_unique_tracks / per_page)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_data = commented_data[start_idx:end_idx]

    return render_template(
        'user_tinteraction_commented.html',
        title=title,
        commented_data=paginated_data,
        total_comments=total_comments,
        total_unique_tracks=total_unique_tracks,
        avg_comments_per_track=avg_comments_per_track,
        most_commented_track=most_commented_track,
        avg_comment_length=avg_comment_length,
        page=page,
        total_pages=total_pages,
        per_page=per_page
    )


@tinteraction_analytics_bp.route('/dashboard', methods=['GET'])
@login_required
def tinteraction_dashboard():
    """TInteraction comprehensive analytics dashboard"""
    title = "📊 TInteraction Analytics Dashboard 📊"
    
    # Get comprehensive TInteraction statistics
    tinteraction_stats = (
        db.session.query(
            func.sum(TInteraction.listenings).label('total_listenings'),
            func.sum(TInteraction.like_count).label('total_likes'),
            func.sum(TInteraction.boost_count).label('total_boosts'),
            func.sum(TInteraction.follow_count).label('total_follows'),
            func.sum(TInteraction.download_count).label('total_downloads'),
            func.sum(TInteraction.comment_count).label('total_comments'),
            func.sum(TInteraction.fuel_spent).label('total_fuel_spent'),
            func.sum(TInteraction.gas_spent).label('total_gas_spent'),
            func.sum(TInteraction.file_size_downloaded).label('total_file_size'),
            func.count(func.distinct(TInteraction.track_id)).label('unique_tracks_interacted'),
            func.min(TInteraction.last_listened_at).label('first_interaction'),
            func.max(TInteraction.last_commented_at).label('last_interaction')
        )
        .filter(TInteraction.user_id == current_user.id)
        .first()
    )

    # Calculate derived metrics
    total_interactions = (
        (tinteraction_stats.total_listenings or 0) +
        (tinteraction_stats.total_likes or 0) +
        (tinteraction_stats.total_boosts or 0) +
        (tinteraction_stats.total_follows or 0) +
        (tinteraction_stats.total_downloads or 0) +
        (tinteraction_stats.total_comments or 0)
    )

    avg_interactions_per_track = (
        total_interactions / (tinteraction_stats.unique_tracks_interacted or 1)
        if tinteraction_stats.unique_tracks_interacted else 0
    )

    # Get recent activity
    recent_activity = (
        db.session.query(TInteraction)
        .filter(TInteraction.user_id == current_user.id)
        .order_by(TInteraction.updated_at.desc())
        .limit(10)
        .all()
    )

    # Calculate interaction distribution
    interaction_distribution = {
        'listenings': (tinteraction_stats.total_listenings or 0),
        'likes': (tinteraction_stats.total_likes or 0),
        'boosts': (tinteraction_stats.total_boosts or 0),
        'follows': (tinteraction_stats.total_follows or 0),
        'downloads': (tinteraction_stats.total_downloads or 0),
        'comments': (tinteraction_stats.total_comments or 0)
    }

    return render_template(
        'tinteraction_dashboard.html',
        title=title,
        stats=tinteraction_stats,
        total_interactions=total_interactions,
        avg_interactions_per_track=avg_interactions_per_track,
        interaction_distribution=interaction_distribution,
        recent_activity=recent_activity
    )
