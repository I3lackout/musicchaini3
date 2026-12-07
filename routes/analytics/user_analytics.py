"""
User analytics routes module
Handles comprehensive user analytics and statistics
"""

from flask import Blueprint, render_template, request
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta

from blockchain_models import (
    db, User, Track, UserLike, UserBoost, TrackFollower, 
    Downloadings, Commentings, UserFavourite, UserListening
)

# Create blueprint
user_analytics_bp = Blueprint('user_analytics', __name__, url_prefix='/analytics/user')


@user_analytics_bp.route('/<username>/overview', methods=['GET'])
@login_required
def user_overview(username):
    """Comprehensive user analytics overview"""
    title = f"📊 Analytics Overview For {username} 📊"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        return render_template('user_not_found.html', title="User Not Found")

    # Get comprehensive user statistics
    user_stats = (
        db.session.query(
            func.count(Track.id).label('total_tracks'),
            func.sum(Track.playtime).label('total_playtime'),
            func.sum(Track.like_count).label('total_likes'),
            func.sum(Track.boost_count).label('total_boosts'),
            func.sum(Track.downloads_count).label('total_downloads'),
            func.sum(Track.comment_count).label('total_comments'),
            func.sum(Track.track_followers_count).label('total_followers'),
            func.avg(Track.playtime).label('avg_playtime_per_track'),
            func.avg(Track.like_count).label('avg_likes_per_track'),
            func.max(Track.like_count).label('most_liked_track_likes'),
            func.max(Track.playtime).label('most_played_track_time')
        )
        .filter(Track.user_id == profile_user.id)
        .filter(Track.is_deleted == False)
        .first()
    )

    # Get interaction statistics
    interaction_stats = get_user_interaction_stats(profile_user.id)
    
    # Calculate growth metrics
    growth_metrics = calculate_user_growth_metrics(profile_user)
    
    # Get top performing tracks
    top_tracks = get_user_top_performing_tracks(profile_user.id)
    
    return render_template(
        'user_analytics_overview.html',
        title=title,
        profile_user=profile_user,
        user_stats=user_stats,
        interaction_stats=interaction_stats,
        growth_metrics=growth_metrics,
        top_tracks=top_tracks
    )


@user_analytics_bp.route('/<username>/engagement', methods=['GET'])
@login_required
def user_engagement(username):
    """User engagement analytics"""
    title = f"📈 Engagement Analytics For {username} 📈"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        return render_template('user_not_found.html', title="User Not Found")

    # Get engagement metrics
    engagement_data = get_engagement_analytics(profile_user.id)
    
    # Time period analysis
    period = request.args.get('period', '30d')  # 7d, 30d, 90d, 1y
    
    engagement_by_period = get_engagement_by_period(profile_user.id, period)
    
    return render_template(
        'user_engagement_analytics.html',
        title=title,
        profile_user=profile_user,
        engagement_data=engagement_data,
        engagement_by_period=engagement_by_period,
        current_period=period
    )


@user_analytics_bp.route('/<username>/audience', methods=['GET'])
@login_required
def user_audience(username):
    """User audience analytics"""
    title = f"👥 Audience Analytics For {username} 👥"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        return render_template('user_not_found.html', title="User Not Found")

    # Get audience data
    audience_data = get_audience_analytics(profile_user.id)
    
    # Geographic distribution
    geo_distribution = get_geographic_distribution(profile_user.id)
    
    # Time-based activity patterns
    activity_patterns = get_activity_patterns(profile_user.id)
    
    return render_template(
        'user_audience_analytics.html',
        title=title,
        profile_user=profile_user,
        audience_data=audience_data,
        geo_distribution=geo_distribution,
        activity_patterns=activity_patterns
    )


@user_analytics_bp.route('/<username>/performance', methods=['GET'])
@login_required
def user_performance(username):
    """User performance analytics"""
    title = f"🚀 Performance Analytics For {username} 🚀"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        return render_template('user_not_found.html', title="User Not Found")

    # Get performance metrics
    performance_data = get_performance_analytics(profile_user.id)
    
    # Track performance trends
    performance_trends = get_performance_trends(profile_user.id)
    
    # Compare with similar users
    peer_comparison = get_peer_comparison(profile_user)
    
    return render_template(
        'user_performance_analytics.html',
        title=title,
        profile_user=profile_user,
        performance_data=performance_data,
        performance_trends=performance_trends,
        peer_comparison=peer_comparison
    )


@user_analytics_bp.route('/<username>/revenue', methods=['GET'])
@login_required
def user_revenue(username):
    """User revenue analytics"""
    title = f"💰 Revenue Analytics For {username} 💰"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        return render_template('user_not_found.html', title="User Not Found")

    # Get revenue data
    revenue_data = get_revenue_analytics(profile_user.id)
    
    # Revenue breakdown by source
    revenue_breakdown = get_revenue_breakdown(profile_user.id)
    
    # Revenue trends
    revenue_trends = get_revenue_trends(profile_user.id)
    
    return render_template(
        'user_revenue_analytics.html',
        title=title,
        profile_user=profile_user,
        revenue_data=revenue_data,
        revenue_breakdown=revenue_breakdown,
        revenue_trends=revenue_trends
    )


@user_analytics_bp.route('/<username>/export', methods=['GET'])
@login_required
def export_analytics(username):
    """Export user analytics data"""
    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        return render_template('user_not_found.html', title="User Not Found")

    if profile_user.id != current_user.id:
        return render_template('access_denied.html', title="Access Denied")

    # Get export format
    export_format = request.args.get('format', 'json')
    
    # Get analytics data
    analytics_data = get_comprehensive_analytics_data(profile_user.id)
    
    if export_format == 'csv':
        return generate_csv_export(analytics_data)
    elif export_format == 'pdf':
        return generate_pdf_report(analytics_data)
    else:
        return generate_json_export(analytics_data)


# Helper functions for user analytics
def get_user_interaction_stats(user_id):
    """Get comprehensive interaction statistics for user"""
    return (
        db.session.query(
            func.count(UserLike.id).label('total_likes_given'),
            func.count(UserBoost.id).label('total_boosts_given'),
            func.count(TrackFollower.id).label('total_follows_given'),
            func.count(Downloadings.id).label('total_downloads_given'),
            func.count(Commentings.id).label('total_comments_given'),
            func.count(UserFavourite.id).label('total_favourites_given'),
            func.sum(UserLike.like_count).label('total_like_points'),
            func.sum(UserBoost.boost_count).label('total_boost_points')
        )
        .filter(
            or_(
                UserLike.user_id == user_id,
                UserBoost.user_id == user_id,
                TrackFollower.follower_id == user_id,
                Downloadings.user_id == user_id,
                Commentings.user_id == user_id,
                UserFavourite.user_id == user_id
            )
        )
        .first()
    )


def get_user_growth_metrics(user):
    """Calculate user growth metrics"""
    # Get track creation over time
    tracks_by_month = (
        db.session.query(
            func.extract('year', Track.created_at).label('year'),
            func.extract('month', Track.created_at).label('month'),
            func.count(Track.id).label('tracks_created')
        )
        .filter(Track.user_id == user.id)
        .filter(Track.is_deleted == False)
        .group_by('year', 'month')
        .order_by('year', 'month')
        .all()
    )
    
    # Calculate growth rates
    growth_data = []
    for i, month_data in enumerate(tracks_by_month):
        if i > 0:
            prev_month = tracks_by_month[i-1]
            growth_rate = ((month_data.tracks_created - prev_month.tracks_created) / prev_month.tracks_created) * 100 if prev_month.tracks_created > 0 else 0
        else:
            growth_rate = 0
        
        growth_data.append({
            'month': f"{month_data.year}-{month_data.month:02d}",
            'tracks_created': month_data.tracks_created,
            'growth_rate': growth_rate
        })
    
    return growth_data


def get_user_top_performing_tracks(user_id, limit=10):
    """Get user's top performing tracks"""
    return (
        db.session.query(Track)
        .filter_by(user_id=user_id)
        .filter(Track.is_deleted == False)
        .order_by(
            (Track.like_count + Track.boost_count + Track.downloads_count + Track.comment_count).desc()
        )
        .limit(limit)
        .all()
    )


def get_engagement_analytics(user_id):
    """Get engagement analytics for user"""
    return {
        'daily_active_users': calculate_daily_active_users(user_id),
        'engagement_rate': calculate_engagement_rate(user_id),
        'retention_rate': calculate_retention_rate(user_id),
        'interaction_frequency': calculate_interaction_frequency(user_id)
    }


def get_engagement_by_period(user_id, period):
    """Get engagement data for specific time period"""
    # Calculate date range
    days_map = {'7d': 7, '30d': 30, '90d': 90, '1y': 365}
    days = days_map.get(period, 30)
    
    start_date = datetime.utcnow() - timedelta(days=days)
    
    return (
        db.session.query(
            func.count(func.distinct(UserListening.user_id)).label('unique_listeners'),
            func.count(UserListening.id).label('total_listens'),
            func.sum(UserListening.playtime).label('total_playtime')
        )
        .filter(UserListening.user_id == user_id)
        .filter(UserListening.last_listened_at >= start_date)
        .first()
    )


def get_audience_analytics(user_id):
    """Get audience analytics data"""
    return {
        'demographics': get_audience_demographics(user_id),
        'geographic': get_geographic_distribution(user_id),
        'device_breakdown': get_device_breakdown(user_id),
        'referral_sources': get_referral_sources(user_id)
    }


def get_geographic_distribution(user_id):
    """Get geographic distribution of user's audience"""
    return (
        db.session.query(
            User.country,
            func.count(User.id).label('user_count')
        )
        .join(UserListening, User.id == UserListening.user_id)
        .filter(UserListening.user_id == user_id)
        .group_by(User.country)
        .order_by(func.count(User.id).desc())
        .all()
    )


def get_activity_patterns(user_id):
    """Get user activity patterns"""
    return (
        db.session.query(
            func.extract('hour', UserListening.last_listened_at).label('hour'),
            func.extract('dayofweek', UserListening.last_listened_at).label('dayofweek'),
            func.count(UserListening.id).label('listen_count')
        )
        .filter(UserListening.user_id == user_id)
        .group_by('hour', 'dayofweek')
        .all()
    )


def get_performance_analytics(user_id):
    """Get performance analytics for user"""
    return {
        'track_performance': get_track_performance_metrics(user_id),
        'engagement_metrics': get_engagement_analytics(user_id),
        'conversion_rates': get_conversion_rates(user_id),
        'content_quality': get_content_quality_metrics(user_id)
    }


def get_performance_trends(user_id):
    """Get performance trends over time"""
    # This would analyze performance data over time periods
    return {
        'monthly_performance': get_monthly_performance(user_id),
        'trend_analysis': analyze_performance_trends(user_id)
    }


def get_peer_comparison(user):
    """Compare user performance with peers"""
    # Get users in similar tier/geographic location
    similar_users = get_similar_users(user)
    
    user_metrics = get_user_key_metrics(user.id)
    peer_metrics = [get_user_key_metrics(similar_user.id) for similar_user in similar_users]
    
    return {
        'user_percentiles': calculate_percentiles(user_metrics, peer_metrics),
        'top_performers': get_top_performers(peer_metrics),
        'improvement_areas': identify_improvement_areas(user_metrics, peer_metrics)
    }


def get_revenue_analytics(user_id):
    """Get revenue analytics for user"""
    # This would calculate revenue from various sources
    return {
        'token_revenue': calculate_token_revenue(user_id),
        'track_sales': get_track_sales_revenue(user_id),
        'streaming_revenue': get_streaming_revenue(user_id),
        'bonus_revenue': get_bonus_revenue(user_id)
    }


def get_revenue_breakdown(user_id):
    """Get revenue breakdown by source"""
    return {
        'mccc_earnings': 0.0,
        'fuel_earnings': 0.0,
        'gas_earnings': 0.0,
        'itc_earnings': 0.0,
        'other_revenue': 0.0
    }


def get_revenue_trends(user_id):
    """Get revenue trends over time"""
    return {
        'monthly_revenue': get_monthly_revenue(user_id),
        'revenue_growth': calculate_revenue_growth(user_id),
        'forecast': predict_revenue_trends(user_id)
    }


def get_comprehensive_analytics_data(user_id):
    """Get all analytics data for export"""
    return {
        'user_stats': get_user_key_metrics(user_id),
        'interaction_stats': get_user_interaction_stats(user_id),
        'performance_data': get_performance_analytics(user_id),
        'audience_data': get_audience_analytics(user_id),
        'revenue_data': get_revenue_analytics(user_id),
        'export_timestamp': datetime.utcnow().isoformat()
    }


# Additional helper functions (simplified implementations)
def calculate_daily_active_users(user_id):
    """Calculate daily active users"""
    return 0  # Placeholder


def calculate_engagement_rate(user_id):
    """Calculate engagement rate"""
    return 0.0  # Placeholder


def calculate_retention_rate(user_id):
    """Calculate retention rate"""
    return 0.0  # Placeholder


def calculate_interaction_frequency(user_id):
    """Calculate interaction frequency"""
    return 0.0  # Placeholder


def get_audience_demographics(user_id):
    """Get audience demographics"""
    return {}  # Placeholder


def get_device_breakdown(user_id):
    """Get device breakdown"""
    return {}  # Placeholder


def get_referral_sources(user_id):
    """Get referral sources"""
    return []  # Placeholder


def get_track_performance_metrics(user_id):
    """Get track performance metrics"""
    return {}  # Placeholder


def get_conversion_rates(user_id):
    """Get conversion rates"""
    return {}  # Placeholder


def get_content_quality_metrics(user_id):
    """Get content quality metrics"""
    return {}  # Placeholder


def get_monthly_performance(user_id):
    """Get monthly performance data"""
    return []  # Placeholder


def analyze_performance_trends(user_id):
    """Analyze performance trends"""
    return {}  # Placeholder


def get_similar_users(user):
    """Get similar users for comparison"""
    return []  # Placeholder


def get_user_key_metrics(user_id):
    """Get key performance metrics for user"""
    return {}  # Placeholder


def calculate_percentiles(user_metrics, peer_metrics):
    """Calculate percentiles"""
    return {}  # Placeholder


def get_top_performers(peer_metrics):
    """Get top performers"""
    return []  # Placeholder


def identify_improvement_areas(user_metrics, peer_metrics):
    """Identify areas for improvement"""
    return []  # Placeholder


def calculate_token_revenue(user_id):
    """Calculate token revenue"""
    return 0.0  # Placeholder


def get_track_sales_revenue(user_id):
    """Get track sales revenue"""
    return 0.0  # Placeholder


def get_streaming_revenue(user_id):
    """Get streaming revenue"""
    return 0.0  # Placeholder


def get_bonus_revenue(user_id):
    """Get bonus revenue"""
    return 0.0  # Placeholder


def get_monthly_revenue(user_id):
    """Get monthly revenue data"""
    return []  # Placeholder


def calculate_revenue_growth(user_id):
    """Calculate revenue growth"""
    return 0.0  # Placeholder


def predict_revenue_trends(user_id):
    """Predict revenue trends"""
    return {}  # Placeholder


def generate_csv_export(data):
    """Generate CSV export"""
    # This would generate CSV response
    return "CSV export data"


def generate_pdf_report(data):
    """Generate PDF report"""
    # This would generate PDF response
    return "PDF report data"


def generate_json_export(data):
    """Generate JSON export"""
    # This would generate JSON response
    return {"export_data": data}
