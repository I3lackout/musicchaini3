"""
Track analytics routes module
Handles user_track*.html routes for detailed track analytics and statistics
"""

from flask import Blueprint, render_template, request, abort
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta
from math import ceil

from blockchain_models import (
    db, User, Track, UserLike, UserBoost, TrackFollower, 
    Downloadings, Commentings, UserFavourite, UserListening
)

# Create blueprint
track_analytics_bp = Blueprint('track_analytics', __name__, url_prefix='/analytics/track')


@track_analytics_bp.route('/<username>/listenings', methods=['GET'])
@login_required
def track_listenings(username):
    """Track listenings analytics for user"""
    title = f"📼 Track Listenings Analytics For {username} 📼"

    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    # Get user's tracks
    tracks = db.session.query(Track).filter_by(user_id=user.id).filter(Track.is_deleted == False).all()
    track_ids = [track.id for track in tracks]

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    track_id = request.args.get('track_id', type=int)
    selected_track = Track.query.get(track_id) if track_id else None

    if not track_ids:
        return render_template(
            'user_track_listenings.html',
            title=title,
            listenings_tracks=[],
            search_query=search_query,
            track=selected_track,
            track_id=track_id,
        )

    # Optimized query for listening analytics
    track_listenings_subq = (
        db.session.query(
            UserListening.track_id,
            func.count(UserListening.id).label('track_listenings_count'),
            func.sum(UserListening.playtime).label('track_playtime_sum'),
            func.avg(UserListening.playtime).label('track_avg_playtime'),
            func.max(UserListening.playtime).label('track_max_playtime'),
            func.min(UserListening.listenings).label('track_min_listenings'),
            func.max(UserListening.listenings).label('track_max_listenings')
        )
        .group_by(UserListening.track_id)
        .subquery()
    )

    listenings_data = (
        db.session.query(
            Track,
            User,
            track_listenings_subq.c.track_listenings_count,
            track_listenings_subq.c.track_playtime_sum,
            track_listenings_subq.c.track_avg_playtime,
            track_listenings_subq.c.track_max_playtime,
            track_listenings_subq.c.track_min_listenings,
            track_listenings_subq.c.track_max_listenings
        )
        .join(User, Track.user_id == User.id)
        .outerjoin(track_listenings_subq, Track.id == track_listenings_subq.c.track_id)
        .filter(Track.id.in_(track_ids))
        .all()
    )

    # Apply filters
    if search_query:
        listenings_data = [
            data for data in listenings_data 
            if search_query.lower() in data[0].title.lower()
        ]
    
    if selected_track:
        listenings_data = [
            data for data in listenings_data 
            if data[0].id == selected_track.id
        ]

    listenings_tracks = []
    for track_obj, user_obj, listenings_count, playtime_sum, avg_playtime, max_playtime, min_listenings, max_listenings in listenings_data:
        listenings_tracks.append({
            'track': track_obj,
            'user': user_obj,
            'listenings_count': listenings_count or 0,
            'playtime_sum': playtime_sum or 0.0,
            'avg_playtime': float(avg_playtime or 0),
            'max_playtime': max_playtime or 0,
            'min_listenings': min_listenings or 0,
            'max_listenings': max_listenings or 0,
        })

    return render_template(
        'user_track_listenings.html',
        title=title,
        listenings_tracks=listenings_tracks,
        search_query=search_query,
        track=selected_track,
        track_id=track_id,
    )


@track_analytics_bp.route('/<username>/followings', methods=['GET'])
@login_required
def track_followings(username):
    """Track followings analytics for user"""
    title = f"⭐ Track Followings Analytics For {username} ⭐"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        abort(404, description="User not found or has been deleted")

    # Get user's tracks
    tracks = db.session.query(Track).filter_by(user_id=profile_user.id).filter(Track.is_deleted == False).all()
    track_ids = [track.id for track in tracks]

    # Portable MariaDB / SQLite aggregation (avoids PostgreSQL-only EXTRACT(EPOCH ...))
    track_followers_subq = (
        db.session.query(
            TrackFollower.track_id,
            func.count(TrackFollower.id).label('track_followers_count'),
            func.count(func.distinct(TrackFollower.follower_id)).label('unique_followers_count'),
            func.min(TrackFollower.created_at).label('first_follow_date'),
            func.max(TrackFollower.created_at).label('last_follow_date'),
        )
        .group_by(TrackFollower.track_id)
        .subquery()
    )

    followings_data = (
        db.session.query(
            Track,
            User,
            track_followers_subq.c.track_followers_count,
            track_followers_subq.c.unique_followers_count,
            track_followers_subq.c.first_follow_date,
            track_followers_subq.c.last_follow_date,
        )
        .join(User, Track.user_id == User.id)
        .outerjoin(track_followers_subq, Track.id == track_followers_subq.c.track_id)
        .filter(Track.id.in_(track_ids))
        .all()
    )

    followings_tracks = []
    for track_obj, user_obj, followers_count, unique_count, first_date, last_date in followings_data:
        avg_timestamp = None
        if first_date and last_date:
            try:
                avg_timestamp = (first_date.timestamp() + last_date.timestamp()) / 2.0
            except Exception:
                avg_timestamp = None
        followings_tracks.append({
            'track': track_obj,
            'user': user_obj,
            'followers_count': followers_count or 0,
            'unique_followers_count': unique_count or 0,
            'first_follow_date': first_date,
            'last_follow_date': last_date,
            'avg_follow_timestamp': float(avg_timestamp or 0),
            'follow_growth_rate': calculate_growth_rate(first_date, last_date, followers_count or 0),
        })

    return render_template(
        'user_track_followings.html',
        title=title,
        followings_tracks=followings_tracks,
        track_id=request.args.get('track_id', type=int)
    )


@track_analytics_bp.route('/<username>/likings', methods=['GET'])
@login_required
def track_likings(username):
    """Track likings analytics for user"""
    title = f"❤️ Track Likings Analytics For {username} ❤️"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        abort(404, description="User not found or has been deleted")

    # Get user's tracks
    tracks = db.session.query(Track).filter_by(user_id=profile_user.id).filter(Track.is_deleted == False).all()
    track_ids = [track.id for track in tracks]

    # Optimized query for liking analytics
    track_likes_subq = (
        db.session.query(
            UserLike.track_id,
            func.count(UserLike.id).label('track_likes_count'),
            func.sum(UserLike.like_count).label('total_like_count'),
            func.avg(UserLike.like_count).label('avg_like_count'),
            func.max(UserLike.like_count).label('max_like_count'),
            func.min(UserLike.created_at).label('first_like_date'),
            func.max(UserLike.created_at).label('last_like_date')
        )
        .group_by(UserLike.track_id)
        .subquery()
    )

    likings_data = (
        db.session.query(
            Track,
            User,
            track_likes_subq.c.track_likes_count,
            track_likes_subq.c.total_like_count,
            track_likes_subq.c.avg_like_count,
            track_likes_subq.c.max_like_count,
            track_likes_subq.c.first_like_date,
            track_likes_subq.c.last_like_date
        )
        .join(User, Track.user_id == User.id)
        .outerjoin(track_likes_subq, Track.id == track_likes_subq.c.track_id)
        .filter(Track.id.in_(track_ids))
        .all()
    )

    likings_tracks = []
    for track_obj, user_obj, likes_count, total_likes, avg_likes, max_likes, first_date, last_date in likings_data:
        likings_tracks.append({
            'track': track_obj,
            'user': user_obj,
            'likes_count': likes_count or 0,
            'total_like_count': total_likes or 0,
            'avg_like_count': float(avg_likes or 0),
            'max_like_count': max_likes or 0,
            'first_like_date': first_date,
            'last_like_date': last_date,
            'like_engagement_rate': calculate_engagement_rate(total_likes or 0, likes_count or 0),
        })

    return render_template(
        'user_track_likings.html',
        title=title,
        likings_tracks=likings_tracks,
        track_id=request.args.get('track_id', type=int)
    )


@track_analytics_bp.route('/<username>/boostings', methods=['GET'])
@login_required
def track_boostings(username):
    """Track boostings analytics for user"""
    title = f"⚡ Track Boostings Analytics For {username} ⚡"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        abort(404, description="User not found or has been deleted")

    # Get user's tracks
    tracks = db.session.query(Track).filter_by(user_id=profile_user.id).filter(Track.is_deleted == False).all()
    track_ids = [track.id for track in tracks]

    # Optimized query for boost analytics
    track_boosts_subq = (
        db.session.query(
            UserBoost.track_id,
            func.count(UserBoost.id).label('track_boosts_count'),
            func.sum(UserBoost.boost_count).label('total_boost_count'),
            func.avg(UserBoost.boost_count).label('avg_boost_count'),
            func.max(UserBoost.boost_count).label('max_boost_count'),
            func.sum(UserBoost.fuel_cost).label('total_fuel_spent'),
            func.sum(UserBoost.gas_cost).label('total_gas_spent')
        )
        .group_by(UserBoost.track_id)
        .subquery()
    )

    boostings_data = (
        db.session.query(
            Track,
            User,
            track_boosts_subq.c.track_boosts_count,
            track_boosts_subq.c.total_boost_count,
            track_boosts_subq.c.avg_boost_count,
            track_boosts_subq.c.max_boost_count,
            track_boosts_subq.c.total_fuel_spent,
            track_boosts_subq.c.total_gas_spent
        )
        .join(User, Track.user_id == User.id)
        .outerjoin(track_boosts_subq, Track.id == track_boosts_subq.c.track_id)
        .filter(Track.id.in_(track_ids))
        .all()
    )

    boostings_tracks = []
    for track_obj, user_obj, boosts_count, total_boosts, avg_boosts, max_boosts, total_fuel, total_gas in boostings_data:
        boostings_tracks.append({
            'track': track_obj,
            'user': user_obj,
            'boosts_count': boosts_count or 0,
            'total_boost_count': total_boosts or 0,
            'avg_boost_count': float(avg_boosts or 0),
            'max_boost_count': max_boosts or 0,
            'total_fuel_spent': float(total_fuel or 0),
            'total_gas_spent': float(total_gas or 0),
            'boost_efficiency': calculate_boost_efficiency(total_boosts or 0, total_fuel or 0, total_gas or 0),
        })

    return render_template(
        'user_track_boostings.html',
        title=title,
        boostings_tracks=boostings_tracks,
        track_id=request.args.get('track_id', type=int)
    )


@track_analytics_bp.route('/<username>/downloadings', methods=['GET'])
@login_required
def track_downloadings(username):
    """Track downloadings analytics for user"""
    title = f"📥 Track Downloadings Analytics For {username} 📥"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        abort(404, description="User not found or has been deleted")

    # Get user's tracks
    tracks = db.session.query(Track).filter_by(user_id=profile_user.id).filter(Track.is_deleted == False).all()
    track_ids = [track.id for track in tracks]

    # Optimized query for download analytics
    track_downloads_subq = (
        db.session.query(
            Downloadings.track_id,
            func.count(Downloadings.id).label('track_downloads_count'),
            func.sum(Downloadings.download_count).label('total_download_count'),
            func.avg(Downloadings.download_count).label('avg_download_count'),
            func.max(Downloadings.download_count).label('max_download_count'),
            func.min(Downloadings.downloaded_at).label('first_download_date'),
            func.max(Downloadings.downloaded_at).label('last_download_date'),
            func.sum(Downloadings.file_size).label('total_file_size')
        )
        .group_by(Downloadings.track_id)
        .subquery()
    )

    downloadings_data = (
        db.session.query(
            Track,
            User,
            track_downloads_subq.c.track_downloads_count,
            track_downloads_subq.c.total_download_count,
            track_downloads_subq.c.avg_download_count,
            track_downloads_subq.c.max_download_count,
            track_downloads_subq.c.first_download_date,
            track_downloads_subq.c.last_download_date,
            track_downloads_subq.c.total_file_size
        )
        .join(User, Track.user_id == User.id)
        .outerjoin(track_downloads_subq, Track.id == track_downloads_subq.c.track_id)
        .filter(Track.id.in_(track_ids))
        .all()
    )

    downloadings_tracks = []
    for track_obj, user_obj, downloads_count, total_downloads, avg_downloads, max_downloads, first_date, last_date, total_size in downloadings_data:
        downloadings_tracks.append({
            'track': track_obj,
            'user': user_obj,
            'downloads_count': downloads_count or 0,
            'total_download_count': total_downloads or 0,
            'avg_download_count': float(avg_downloads or 0),
            'max_download_count': max_downloads or 0,
            'first_download_date': first_date,
            'last_download_date': last_date,
            'total_file_size': float(total_size or 0),
            'download_velocity': calculate_download_velocity(first_date, last_date, total_downloads or 0),
        })

    return render_template(
        'user_track_downloadings.html',
        title=title,
        downloadings_tracks=downloadings_tracks,
        track_id=request.args.get('track_id', type=int)
    )


@track_analytics_bp.route('/<username>/commentings', methods=['GET'])
@login_required
def track_commentings(username):
    """Track commentings analytics for user"""
    title = f"💬 Track Commentings Analytics For {username} 💬"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        abort(404, description="User not found or has been deleted")

    # Get user's tracks
    tracks = db.session.query(Track).filter_by(user_id=profile_user.id).filter(Track.is_deleted == False).all()
    track_ids = [track.id for track in tracks]

    # Optimized query for comment analytics
    track_comments_subq = (
        db.session.query(
            Commentings.track_id,
            func.count(Commentings.id).label('track_comments_count'),
            func.sum(Commentings.comment_count).label('total_comment_count'),
            func.avg(Commentings.comment_count).label('avg_comment_count'),
            func.max(Commentings.comment_count).label('max_comment_count'),
            func.min(Commentings.created_at).label('first_comment_date'),
            func.max(Commentings.created_at).label('last_comment_date'),
            func.avg(func.length(Commentings.content)).label('avg_comment_length')
        )
        .group_by(Commentings.track_id)
        .subquery()
    )

    commentings_data = (
        db.session.query(
            Track,
            User,
            track_comments_subq.c.track_comments_count,
            track_comments_subq.c.total_comment_count,
            track_comments_subq.c.avg_comment_count,
            track_comments_subq.c.max_comment_count,
            track_comments_subq.c.first_comment_date,
            track_comments_subq.c.last_comment_date,
            track_comments_subq.c.avg_comment_length
        )
        .join(User, Track.user_id == User.id)
        .outerjoin(track_comments_subq, Track.id == track_comments_subq.c.track_id)
        .filter(Track.id.in_(track_ids))
        .all()
    )

    commentings_tracks = []
    for track_obj, user_obj, comments_count, total_comments, avg_comments, max_comments, first_date, last_date, avg_length in commentings_data:
        commentings_tracks.append({
            'track': track_obj,
            'user': user_obj,
            'comments_count': comments_count or 0,
            'total_comment_count': total_comments or 0,
            'avg_comment_count': float(avg_comments or 0),
            'max_comment_count': max_comments or 0,
            'first_comment_date': first_date,
            'last_comment_date': last_date,
            'avg_comment_length': float(avg_length or 0),
            'comment_engagement_rate': calculate_comment_engagement(total_comments or 0, comments_count or 0),
        })

    return render_template(
        'user_track_commentings.html',
        title=title,
        commentings_tracks=commentings_tracks,
        track_id=request.args.get('track_id', type=int)
    )


@track_analytics_bp.route('/<username>/resources-breakdown/<int:track_id>', methods=['GET'])
@login_required
def track_resources_breakdown(username, track_id):
    """Track resources breakdown analytics"""
    title = f"📊 Resources Breakdown Analytics For {username} - Track {track_id} 📊"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        abort(404, description="User not found or has been deleted")

    track = Track.query.get_or_404(track_id)
    if track.user_id != profile_user.id:
        abort(404, description="Track does not belong to this user")

    # Calculate comprehensive resource breakdown
    from routes.helpers.helpers import compute_received_tokens, compute_given_tokens
    
    received_tokens = compute_received_tokens(track)
    given_tokens = compute_given_tokens(track)
    
    # Calculate additional analytics
    resource_efficiency = calculate_resource_efficiency(received_tokens, given_tokens)
    token_distribution = calculate_token_distribution(received_tokens, given_tokens)
    growth_metrics = calculate_track_growth_metrics(track)

    return render_template(
        'track_resources_breakdown.html',
        title=title,
        profile_user=profile_user,
        track=track,
        received_tokens=received_tokens,
        given_tokens=given_tokens,
        resource_efficiency=resource_efficiency,
        token_distribution=token_distribution,
        growth_metrics=growth_metrics,
        track_id=track_id
    )


# Helper functions for analytics calculations
def calculate_growth_rate(first_date, last_date, count):
    """Calculate growth rate for follows/likes/etc."""
    if not first_date or not last_date or count == 0:
        return 0.0
    
    days_diff = (last_date - first_date).days
    if days_diff == 0:
        return 0.0
    
    return count / days_diff


def calculate_engagement_rate(total_interactions, unique_interactors):
    """Calculate engagement rate"""
    if unique_interactors == 0:
        return 0.0
    
    return total_interactions / unique_interactors


def calculate_boost_efficiency(total_boosts, total_fuel, total_gas):
    """Calculate boost efficiency"""
    if total_fuel == 0 and total_gas == 0:
        return 0.0
    
    return total_boosts / (total_fuel + total_gas)


def calculate_download_velocity(first_date, last_date, total_downloads):
    """Calculate download velocity over time"""
    if not first_date or not last_date or total_downloads == 0:
        return 0.0
    
    days_diff = (last_date - first_date).days
    if days_diff == 0:
        return 0.0
    
    return total_downloads / days_diff


def calculate_comment_engagement(total_comments, unique_commenters):
    """Calculate comment engagement rate"""
    if unique_commenters == 0:
        return 0.0
    
    return total_comments / unique_commenters


def calculate_resource_efficiency(received_tokens, given_tokens):
    """Calculate resource efficiency metrics"""
    total_received = sum(received_tokens.values())
    total_given = sum(given_tokens.values())
    
    if total_given == 0:
        return 0.0
    
    return total_received / total_given


def calculate_token_distribution(received_tokens, given_tokens):
    """Calculate token distribution percentages"""
    all_tokens = {**received_tokens, **given_tokens}
    total = sum(all_tokens.values())
    
    if total == 0:
        return {}
    
    return {token: (amount / total) * 100 for token, amount in all_tokens.items()}


def calculate_track_growth_metrics(track):
    """Calculate track growth and performance metrics"""
    if not track:
        return {}
    
    days_since_creation = (datetime.utcnow() - track.created_at).days
    if days_since_creation == 0:
        days_since_creation = 1
    
    return {
        'days_since_creation': days_since_creation,
        'daily_listening_rate': (track.playtime or 0) / days_since_creation,
        'daily_like_rate': (track.like_count or 0) / days_since_creation,
        'daily_boost_rate': (track.boost_count or 0) / days_since_creation,
        'daily_download_rate': (track.downloads_count or 0) / days_since_creation,
        'daily_comment_rate': (track.comment_count or 0) / days_since_creation,
        'engagement_score': calculate_track_engagement_score(track)
    }


def calculate_track_engagement_score(track):
    """Calculate overall engagement score for a track"""
    if not track:
        return 0.0
    
    # Weight different interaction types
    weights = {
        'playtime': 0.3,
        'likes': 0.25,
        'boosts': 0.2,
        'downloads': 0.15,
        'comments': 0.1
    }
    
    # Normalize values (simple approach)
    max_values = {
        'playtime': 10000,  # 10k seconds = ~2.8 hours
        'likes': 1000,
        'boosts': 500,
        'downloads': 1000,
        'comments': 500
    }
    
    normalized_values = {
        'playtime': min((track.playtime or 0) / max_values['playtime'], 1.0),
        'likes': min((track.like_count or 0) / max_values['likes'], 1.0),
        'boosts': min((track.boost_count or 0) / max_values['boosts'], 1.0),
        'downloads': min((track.downloads_count or 0) / max_values['downloads'], 1.0),
        'comments': min((track.comment_count or 0) / max_values['comments'], 1.0)
    }
    
    # Calculate weighted score
    score = sum(normalized_values[key] * weights[key] for key in weights.keys())
    
    return score * 100  # Convert to percentage
