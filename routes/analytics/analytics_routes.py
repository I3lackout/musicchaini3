"""
Analytics Routes
Comprehensive analytics for MusicChain platform including:
- General analytics
- Uploaded tracks analytics  
- TIAS (Track Interaction Analytics)
- PIAS (Performance Interaction Analytics)
- SIAS (Social Interaction Analytics)
- AIAS (Advertising Interaction Analytics)
"""

from flask import Blueprint, render_template, jsonify, request, current_app, send_from_directory
from flask_login import login_required, current_user
from sqlalchemy import func, text, desc, asc
from sqlalchemy.orm import joinedload
from datetime import datetime, timedelta, date, timezone
import json
from decimal import Decimal
import os

# Import models
try:
    from blockchain_models import (
        db, User, Track, TInteraction, PInteraction, 
        ActionBlock, Notification, TrackBlock, TrackSubBlock,
        UserListening, UserLike, UserFollower, Downloadings,
        Commentings, AdvertisingView, AdvertisingCampaign,
        Advertiser, AIAExchange, UserBoost, UserComments
    )
except ImportError as e:
    current_app.logger.error(f"Failed to import models for analytics: {e}")
    db = None

analytics_bp = Blueprint('analytics', __name__, url_prefix='/analytics')

# Static file serving for analytics module
@analytics_bp.route('/static/<path:filename>')
def analytics_static(filename):
    """Serve static files for analytics module"""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    static_dir = os.path.join(current_dir, 'static')
    return send_from_directory(static_dir, filename)

# Helper functions
def get_date_range(days=30):
    """Get date range for analytics queries"""
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)
    return start_date, end_date

def format_number(num):
    """Format large numbers for display"""
    if num >= 1000000:
        return f"{num/1000000:.1f}M"
    elif num >= 1000:
        return f"{num/1000:.1f}K"
    else:
        return str(num)

def safe_execute_query(query_func):
    """Safely execute database queries with error handling"""
    try:
        if db is None:
            return None
        return query_func()
    except Exception as e:
        current_app.logger.error(f"Analytics query error: {e}")
        return None

# Main Analytics Routes
@analytics_bp.route('/')
@login_required
def analytics_dashboard():
    """Main analytics dashboard"""
    return render_template('analytics/analytics_dashboard.html', title='Analytics Dashboard')


@analytics_bp.route('/general')
@login_required
def general_analytics():
    """Platform-wide general analytics overview."""
    if db is None:
        return render_template('analytics/general.html', error="Database not available")

    last_30_days = get_date_range(30)
    data = {
        'total_users': safe_execute_query(lambda: db.session.query(User).count()) or 0,
        'total_tracks': safe_execute_query(lambda: db.session.query(Track).count()) or 0,
        'total_interactions': safe_execute_query(lambda: db.session.query(TInteraction).count()) or 0,
        'new_users_30d': safe_execute_query(
            lambda: db.session.query(User).filter(User.created_at >= last_30_days[0]).count()
        ) or 0,
        'new_tracks_30d': safe_execute_query(
            lambda: db.session.query(Track).filter(Track.created_at >= last_30_days[0]).count()
        ) or 0,
        'interactions_30d': safe_execute_query(
            lambda: db.session.query(TInteraction).filter(TInteraction.created_at >= last_30_days[0]).count()
        ) or 0,
        'top_tracks': safe_execute_query(lambda: db.session.query(
            Track.title, Track.artistname.label('artist_name'), func.count(TInteraction.id).label('interactions')
        ).join(TInteraction).group_by(Track.id).order_by(desc('interactions')).limit(10).all()) or [],
        'top_users': safe_execute_query(lambda: db.session.query(
            User.username, func.count(TInteraction.id).label('interactions')
        ).join(TInteraction).group_by(User.id).order_by(desc('interactions')).limit(10).all()) or [],
    }
    return render_template('analytics/general.html', **data)

@analytics_bp.route('/user/<username>')
@login_required
def user_analytics(username):
    """Comprehensive user analytics with token calculations"""
    if db is None:
        return "<h1>Database not available</h1><p>Please check database connection</p>"
    
    # Guest user check
    if username == 'guest' or not current_user.is_authenticated:
        return "<h1>Guest User Analytics</h1><p>Please log in to view analytics</p>"
    
    # Fetch user or 404
    user = safe_execute_query(lambda: db.session.query(User).filter_by(username=username).first())
    if not user or user.is_deleted:
        return "<h1>User not found</h1><p>User has been deleted or does not exist</p>"
    
    # Get user's tracks data
    tracks = safe_execute_query(lambda: db.session.query(Track).filter_by(user_id=user.id).filter(Track.is_deleted == False).all())
    
    # Initialize totals
    total_received = {'McCC': 0, 'Fuel': 0, 'Gas': 0}
    total_given = {'McCC': 0, 'Fuel': 0, 'Gas': 0}
    resource_tokens = ('mccc', 'fuel', 'gas')
    
    # Token calculation constants (from original app.py)
    MCCC_RATES_LISTENER = {
        'listening': Decimal('0.0000003521316'),
        'liking': Decimal('0.00023'),
        'boosting': Decimal('0.00023'),
        'following': Decimal('-0.025'),
        'downloading': Decimal('-0.231'),
        'commenting': Decimal('0.00023')
    }
    
    MCCC_RATES_LISTENING = {
        'listener': Decimal('0.0000003521316'),
        'creator': Decimal('0.0000003521316'),
        'chain': Decimal('0.0000003521316')
    }
    
    FUEL_RATES_LISTENER = {
        'listening': Decimal('-0.0000007'),
        'liking': Decimal('-0.00850'),
        'boosting': Decimal('-0.00350'),
        'following': Decimal('-0.00350'),
        'downloading': Decimal('-0.00350'),
        'commenting': Decimal('-0.00100')
    }
    
    FUEL_RATES_LISTENING = {
        'listener': Decimal('-0.0000007'),
        'creator': Decimal('-0.0000007'),
        'chain': Decimal('-0.0000007')
    }
    
    GAS_RATES_LISTENER = {
        'listening': Decimal('0.0000003'),
        'liking': Decimal('0.00120'),
        'boosting': Decimal('-0.00380'),
        'following': Decimal('0.00120'),
        'downloading': Decimal('0.00120'),
        'commenting': Decimal('-0.00130')
    }
    
    GAS_RATES_LISTENING = {
        'listener': Decimal('0.0000003'),
        'creator': Decimal('0.0000003'),
        'chain': Decimal('0.0000003')
    }
    
    # Calculate user's interaction metrics
    # Total playtime of tracks current user listened to (not their own tracks)
    given_playtime = safe_execute_query(lambda: db.session.query(
        func.sum(UserListening.playtime)
    ).join(Track).filter(UserListening.user_id == user.id, Track.user_id != user.id).scalar() or 0)
    
    given_playtime_d = Decimal(str(given_playtime))
    
    # Calculate listening rewards
    listened_mccc = (given_playtime_d * Decimal('0.0000003521316'))
    listened_fuel = (given_playtime_d * Decimal('-0.0000007'))
    listened_gas = (given_playtime_d * Decimal('0.0000003'))
    
    # Calculate like rewards (given by user on others' tracks)
    liked_count_mccc = safe_execute_query(lambda: db.session.query(UserLike).join(Track).filter(UserLike.user_id == user.id, Track.user_id != user.id).count() * Decimal('0.00023'))
    liked_count_fuel = safe_execute_query(lambda: db.session.query(UserLike).join(Track).filter(UserLike.user_id == user.id, Track.user_id != user.id).count() * Decimal('-0.00850'))
    liked_count_gas = safe_execute_query(lambda: db.session.query(UserLike).join(Track).filter(UserLike.user_id == user.id, Track.user_id != user.id).count() * Decimal('0.00120'))
    
    # Calculate boost rewards (given by user on others' tracks)
    boosted_count_mccc = safe_execute_query(lambda: db.session.query(UserBoost).join(Track).filter(UserBoost.user_id == user.id, Track.user_id != user.id).count() * Decimal('0.00023'))
    boosted_count_fuel = safe_execute_query(lambda: db.session.query(UserBoost).join(Track).filter(UserBoost.user_id == user.id, Track.user_id != user.id).count() * Decimal('-0.00350'))
    boosted_count_gas = safe_execute_query(lambda: db.session.query(UserBoost).join(Track).filter(UserBoost.user_id == user.id, Track.user_id != user.id).count() * Decimal('-0.00380'))
    
    # Calculate follow rewards (given by user following others' tracks)
    followed_count_mccc = safe_execute_query(lambda: db.session.query(TrackFollower).filter(TrackFollower.follower_id == user.id, TrackFollower.followed_id != user.id).count() * Decimal('-0.025'))
    followed_count_fuel = safe_execute_query(lambda: db.session.query(TrackFollower).filter(TrackFollower.follower_id == user.id, TrackFollower.followed_id != user.id).count() * Decimal('-0.00350'))
    followed_count_gas = safe_execute_query(lambda: db.session.query(TrackFollower).filter(TrackFollower.follower_id == user.id, TrackFollower.followed_id != user.id).count() * Decimal('0.00120'))
    
    # Calculate download rewards (given by user downloading others' tracks)
    downloaded_count_mccc = safe_execute_query(lambda: db.session.query(Downloadings).join(Track).filter(Downloadings.user_id == user.id, Track.user_id != user.id).count() * Decimal('-0.231'))
    downloaded_count_fuel = safe_execute_query(lambda: db.session.query(Downloadings).join(Track).filter(Downloadings.user_id == user.id, Track.user_id != user.id).count() * Decimal('-0.00350'))
    downloaded_count_gas = safe_execute_query(lambda: db.session.query(Downloadings).join(Track).filter(Downloadings.user_id == user.id, Track.user_id != user.id).count() * Decimal('0.00120'))
    
    # Calculate comment rewards (given by user commenting on others' tracks)
    commented_count_mccc = safe_execute_query(lambda: db.session.query(Commentings).join(Track).filter(Commentings.user_id == user.id, Track.user_id != user.id).count() * Decimal('0.00023'))
    commented_count_fuel = safe_execute_query(lambda: db.session.query(Commentings).join(Track).filter(Commentings.user_id == user.id, Track.user_id != user.id).count() * Decimal('-0.00100'))
    commented_count_gas = safe_execute_query(lambda: db.session.query(Commentings).join(Track).filter(Commentings.user_id == user.id, Track.user_id != user.id).count() * Decimal('-0.00130'))
    
    # Calculate given rewards (user's interactions with others' tracks)
    like_count_mccc = safe_execute_query(lambda: db.session.query(UserLike).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00016'))
    like_count_fuel = safe_execute_query(lambda: db.session.query(UserLike).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00620'))
    like_count_gas = safe_execute_query(lambda: db.session.query(UserLike).join(Track).filter(Track.user_id == user.id).count() * Decimal('-0.00280'))
    
    boost_count_mccc = safe_execute_query(lambda: db.session.query(UserBoost).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00016'))
    boost_count_fuel = safe_execute_query(lambda: db.session.query(UserBoost).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00120'))
    boost_count_gas = safe_execute_query(lambda: db.session.query(UserBoost).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00220'))
    
    follow_count_mccc = safe_execute_query(lambda: db.session.query(TrackFollower).filter(TrackFollower.followed_id == user.id).count() * Decimal('0.025'))
    follow_count_fuel = safe_execute_query(lambda: db.session.query(TrackFollower).filter(TrackFollower.followed_id == user.id).count() * Decimal('0.00120'))
    follow_count_gas = safe_execute_query(lambda: db.session.query(TrackFollower).filter(TrackFollower.followed_id == user.id).count() * Decimal('-0.00280'))
    
    download_count_mccc = safe_execute_query(lambda: db.session.query(Downloadings).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.231'))
    download_count_fuel = safe_execute_query(lambda: db.session.query(Downloadings).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00120'))
    download_count_gas = safe_execute_query(lambda: db.session.query(Downloadings).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00120'))
    
    comment_count_mccc = safe_execute_query(lambda: db.session.query(Commentings).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00016'))
    comment_count_fuel = safe_execute_query(lambda: db.session.query(Commentings).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00370'))
    comment_count_gas = safe_execute_query(lambda: db.session.query(Commentings).join(Track).filter(Track.user_id == user.id).count() * Decimal('0.00030'))
    
    # Calculate totals
    total_received_mccc = listened_mccc + liked_count_mccc + boosted_count_mccc + followed_count_mccc + downloaded_count_mccc + commented_count_mccc
    total_received_fuel = listened_fuel + liked_count_fuel + boosted_count_fuel + followed_count_fuel + downloaded_count_fuel + commented_count_fuel
    total_received_gas = listened_gas + liked_count_gas + boosted_count_gas + followed_count_gas + downloaded_count_gas + commented_count_gas
    
    total_given_mccc = like_count_mccc + boost_count_mccc + follow_count_mccc + download_count_mccc + comment_count_mccc
    total_given_fuel = like_count_fuel + boost_count_fuel + follow_count_fuel + download_count_fuel + comment_count_fuel
    total_given_gas = like_count_gas + boost_count_gas + follow_count_gas + download_count_gas + comment_count_gas
    
    # Get user's tracks
    uploaded_tracks_count = safe_execute_query(lambda: db.session.query(Track).filter_by(user_id=user.id).filter(Track.is_deleted == False).count())
    
    # Get follower/following counts
    num_followers = safe_execute_query(lambda: db.session.query(TrackFollower).filter_by(profile_followed_id=user.id).count())
    num_followings = safe_execute_query(lambda: db.session.query(TrackFollower).filter_by(profile_follower_id=user.id).count())
    
    # Render template from analytics module
    current_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(current_dir, 'templates', 'user_analytics.html')
    
    # Create user analytics template if it doesn't exist
    if not os.path.exists(template_path):
        user_analytics_template = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>User Analytics - MusicChain</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <link href="/analytics/static/css/analytics.css" rel="stylesheet">
</head>
<body data-page="user_analytics">
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark">
        <div class="container-fluid">
            <a class="navbar-brand" href="/">
                <i class="fas fa-music"></i> MusicChain
            </a>
            <div class="navbar-nav">
                <a class="nav-link" href="/analytics/">
                    <i class="fas fa-arrow-left"></i> Back to Dashboard
                </a>
            </div>
        </div>
    </nav>

    <div class="container-fluid analytics-dashboard">
        <div class="row">
            <div class="col-12">
                <nav aria-label="breadcrumb" class="breadcrumb-analytics">
                    <ol class="breadcrumb">
                        <li class="breadcrumb-item"><a href="/analytics/">Analytics</a></li>
                        <li class="breadcrumb-item active">{username}</li>
                    </ol>
                </nav>
                <div class="analytics-header">
                    <h1><i class="fas fa-user"></i> {username} Analytics</h1>
                    <p class="text-muted">Comprehensive user token and interaction analytics</p>
                </div>
            </div>
        </div>

        <div class="stats-grid">
            <div class="stat-item">
                <h4>{total_received_mccc}</h4>
                <p>McCC Received</p>
                <small>From all interactions</small>
            </div>
            <div class="stat-item">
                <h4>{total_received_fuel}</h4>
                <p>Fuel Received</p>
                <small>From all interactions</small>
            </div>
            <div class="stat-item">
                <h4>{total_received_gas}</h4>
                <p>Gas Received</p>
                <small>From all interactions</small>
            </div>
            <div class="stat-item">
                <h4>{total_given_mccc}</h4>
                <p>McCC Given</p>
                <small>From user interactions</small>
            </div>
            <div class="stat-item">
                <h4>{total_given_fuel}</h4>
                <p>Fuel Given</p>
                <small>From user interactions</small>
            </div>
            <div class="stat-item">
                <h4>{total_given_gas}</h4>
                <p>Gas Given</p>
                <small>From user interactions</small>
            </div>
            <div class="stat-item">
                <h4>{uploaded_tracks_count}</h4>
                <p>Tracks Uploaded</p>
                <small>Total tracks</small>
            </div>
            <div class="stat-item">
                <h4>{num_followers}</h4>
                <p>Followers</p>
                <small>People following</small>
            </div>
        </div>

        <div class="row">
            <div class="col-md-6">
                <div class="card analytics-card">
                    <div class="card-header">
                        <h5><i class="fas fa-coins"></i> Token Breakdown</h5>
                    </div>
                    <div class="card-body">
                        <div class="table-responsive">
                            <table class="table analytics-table">
                                <thead>
                                    <tr>
                                        <th>Token Type</th>
                                        <th class="text-end">Received</th>
                                        <th class="text-end">Given</th>
                                        <th class="text-end">Net</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    <tr>
                                        <td>McCC</td>
                                        <td class="text-end">{total_received_mccc}</td>
                                        <td class="text-end">{total_given_mccc}</td>
                                        <td class="text-end">{total_received_mccc - total_given_mccc}</td>
                                    </tr>
                                    <tr>
                                        <td>Fuel</td>
                                        <td class="text-end">{total_received_fuel}</td>
                                        <td class="text-end">{total_given_fuel}</td>
                                        <td class="text-end">{total_received_fuel - total_given_fuel}</td>
                                    </tr>
                                    <tr>
                                        <td>Gas</td>
                                        <td class="text-end">{total_received_gas}</td>
                                        <td class="text-end">{total_given_gas}</td>
                                        <td class="text-end">{total_received_gas - total_given_gas}</td>
                                    </tr>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
            <div class="col-md-6">
                <div class="card analytics-card">
                    <div class="card-header">
                        <h5><i class="fas fa-chart-bar"></i> User Stats</h5>
                    </div>
                    <div class="card-body">
                        <div class="row">
                            <div class="col-6">
                                <div class="metric-card">
                                    <h4 class="text-primary">{uploaded_tracks_count}</h4>
                                    <p class="mb-0">Tracks Uploaded</p>
                                    <small class="text-muted">Total tracks</small>
                                </div>
                            </div>
                            <div class="col-6">
                                <div class="metric-card">
                                    <h4 class="text-success">{num_followers}</h4>
                                    <p class="mb-0">Followers</p>
                                    <small class="text-muted">People following</small>
                                </div>
                            </div>
                            <div class="col-6">
                                <div class="metric-card">
                                    <h4 class="text-info">{num_followings}</h4>
                                    <p class="mb-0">Following</p>
                                    <small class="text-muted">People followed</small>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="/analytics/static/js/analytics.js"></script>
</body>
</html>'''
        with open(template_path, 'w') as f:
            f.write(user_analytics_template)
    
    with open(template_path, 'r') as f:
        template_content = f.read()
    
    # Replace template variables
    template_content = template_content.replace('{username}', username)
    template_content = template_content.replace('{total_received_mccc}', str(total_received_mccc))
    template_content = template_content.replace('{total_received_fuel}', str(total_received_fuel))
    template_content = template_content.replace('{total_received_gas}', str(total_received_gas))
    template_content = template_content.replace('{total_given_mccc}', str(total_given_mccc))
    template_content = template_content.replace('{total_given_fuel}', str(total_given_fuel))
    template_content = template_content.replace('{total_given_gas}', str(total_given_gas))
    template_content = template_content.replace('{uploaded_tracks_count}', str(uploaded_tracks_count))
    template_content = template_content.replace('{num_followers}', str(num_followers))
    template_content = template_content.replace('{num_followings}', str(num_followings))
    
    return template_content

@analytics_bp.route('/stream')
@login_required
def stream_analytics():
    """Stream analytics with KAI search and profile interactions"""
    if db is None:
        return "<h1>Database not available</h1><p>Please check database connection</p>"
    
    # Get query parameters
    query = request.args.get("q", "").strip().lower()
    mode = request.args.get("mode", "track")  # 'track' or 'profile'
    track_id = request.args.get("track_id", type=int)
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param
    
    # Get track data if track_id is provided
    track = None
    if track_id:
        track = safe_execute_query(lambda: db.session.query(Track).get(track_id))
    
    # Define valid interactions and rewards (from original app.py)
    valid_interactions = {
        'stalk', 'hugg', 'promote', 'favourite', 'inspire',
        'mentor', 'send_gift', 'propose_trade', 'collab_request', 'remix_request',
        'harmonie', 'peek', 'mindblown'
    }
    
    PINTERACTION_REWARDS = {
        'stalk': {'mccc': 0.25, 'fuel': 0.031, 'gas': 0.13},
        'hugg': {'mccc': 0, 'fuel': 0.52, 'gas': 1.03},
        'promote': {'mccc': 0.025, 'fuel': 0, 'gas': 2.13},
        'favourite': {'mccc': 0.025, 'fuel': 1.0, 'gas': 1.75},
        'inspire': {'mccc': 0.5, 'fuel': 1.0, 'gas': 1.75},
        'mentor': {'mccc': 2.13, 'fuel': 1.0, 'gas': 1.75},
        'send_gift': {'mccc': 1.0, 'fuel': 1.0, 'gas': 1.0},
        'propose_trade': {'mccc': 0.075, 'fuel': 0.025, 'gas': 0.876},
        'collab_request': {'mccc': 0.013, 'fuel': 0.025, 'gas': 0.876},
        'remix_request': {'mccc': 0.025, 'fuel': 0.025, 'gas': 0.876},
        'harmonie': {'mccc': 0.25, 'fuel': 0.031, 'gas': 0.13},
        'peek': {'mccc': 0.049, 'fuel': 0.021, 'gas': 0.043},
        'mindblown': {'mccc': 1.25, 'fuel': 2.31, 'gas': 3.1}
    }
    
    # Get profile interactions if in profile mode
    profile_interactions = []
    interaction_type_counts = {}
    total_profile_rewards = {'mccc': 0, 'fuel': 0, 'gas': 0}
    
    if mode == "profile":
        profile_interaction_query = safe_execute_query(lambda: db.session.query(PInteraction).filter(
            PInteraction.interaction_type.in_(valid_interactions)
        ))
        
        # Apply search filter
        if kai_search_query:
            profile_interaction_query = profile_interaction_query.filter(
                db.or_(
                    User.username.ilike(f"%{kai_search_query}%"),
                    User.username.ilike(f"%{kai_search_query}%")
                )
            )
        
        profile_interactions = profile_interaction_query.order_by(
            PInteraction.timestamp.desc()
        ).limit(1300).all()
        
        # Calculate rewards and counts
        for p in profile_interactions:
            rewards = PINTERACTION_REWARDS.get(p.interaction_type, {'mccc': 0, 'fuel': 0, 'gas': 0})
            for key in total_profile_rewards:
                total_profile_rewards[key] += rewards.get(key, 0)
            
            interaction_type_counts[p.interaction_type] = interaction_type_counts.get(p.interaction_type, 0) + 1
    
    # Get stream statistics
    total_streams = safe_execute_query(lambda: db.session.query(Track).count())
    active_streams = safe_execute_query(lambda: db.session.query(Track).filter(Track.is_active == True).count())
    
    # Render template from analytics module
    current_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(current_dir, 'templates', 'stream_analytics.html')
    
    # Create stream analytics template if it doesn't exist
    if not os.path.exists(template_path):
        stream_analytics_template = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Stream Analytics - MusicChain</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <link href="/analytics/static/css/analytics.css" rel="stylesheet">
</head>
<body data-page="stream_analytics">
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark">
        <div class="container-fluid">
            <a class="navbar-brand" href="/">
                <i class="fas fa-music"></i> MusicChain
            </a>
            <div class="navbar-nav">
                <a class="nav-link" href="/analytics/">
                    <i class="fas fa-arrow-left"></i> Back to Dashboard
                </a>
            </div>
        </div>
    </nav>

    <div class="container-fluid analytics-dashboard">
        <div class="row">
            <div class="col-12">
                <nav aria-label="breadcrumb" class="breadcrumb-analytics">
                    <ol class="breadcrumb">
                        <li class="breadcrumb-item"><a href="/analytics/">Analytics</a></li>
                        <li class="breadcrumb-item active">Stream</li>
                    </ol>
                </nav>
                <div class="analytics-header">
                    <h1><i class="fas fa-stream"></i> Stream Analytics</h1>
                    <p class="text-muted">KAI search and profile interactions</p>
                </div>
            </div>
        </div>

        <div class="stats-grid">
            <div class="stat-item">
                <h4>{total_streams}</h4>
                <p>Total Streams</p>
                <small>All time</small>
            </div>
            <div class="stat-item">
                <h4>{active_streams}</h4>
                <p>Active Streams</p>
                <small>Currently active</small>
            </div>
            <div class="stat-item">
                <h4>{len(profile_interactions)}</h4>
                <p>Profile Interactions</p>
                <small>In selected mode</small>
            </div>
            <div class="stat-item">
                <h4>{total_profile_rewards.get('mccc', 0)}</h4>
                <p>McCC Earned</p>
                <small>From interactions</small>
            </div>
            <div class="stat-item">
                <h4>{total_profile_rewards.get('fuel', 0)}</h4>
                <p>Fuel Earned</p>
                <small>From interactions</small>
            </div>
            <div class="stat-item">
                <h4>{total_profile_rewards.get('gas', 0)}</h4>
                <p>Gas Earned</p>
                <small>From interactions</small>
            </div>
        </div>

        <div class="row">
            <div class="col-12">
                <div class="card analytics-card">
                    <div class="card-header">
                        <h5><i class="fas fa-search"></i> KAI Search & Profile</h5>
                    </div>
                    <div class="card-body">
                        <div class="mb-3">
                            <label class="form-label">Search Query:</label>
                            <input type="text" class="form-control" value="{kai_search_query}" placeholder="Search users, tags, or slugs...">
                        </div>
                        <div class="mb-3">
                            <label class="form-label">Mode:</label>
                            <select class="form-select">
                                <option value="track" {'selected' if mode == 'track' else ''}>Track Search</option>
                                <option value="profile" {'selected' if mode == 'profile' else ''}>Profile Interactions</option>
                            </select>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="row">
            <div class="col-12">
                <div class="card analytics-card">
                    <div class="card-header">
                        <h5><i class="fas fa-chart-bar"></i> Interaction Types</h5>
                    </div>
                    <div class="card-body">
                        <div class="table-responsive">
                            <table class="table analytics-table">
                                <thead>
                                    <tr>
                                        <th>Interaction Type</th>
                                        <th class="text-end">Count</th>
                                        <th>McCC Reward</th>
                                        <th>Fuel Reward</th>
                                        <th>Gas Reward</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    <tbody id="interaction-tbody">
                                    </tbody>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="/analytics/static/js/analytics.js"></script>
</body>
</html>'''
        with open(template_path, 'w') as f:
            f.write(stream_analytics_template)
    
    with open(template_path, 'r') as f:
        template_content = f.read()
    
    # Replace template variables
    template_content = template_content.replace('{total_streams}', str(total_streams or 0))
    template_content = template_content.replace('{active_streams}', str(active_streams or 0))
    template_content = template_content.replace('{len(profile_interactions)}', str(len(profile_interactions)))
    template_content = template_content.replace('{total_profile_rewards.get(\'mccc\', 0)}', str(total_profile_rewards.get('mccc', 0)))
    template_content = template_content.replace('{total_profile_rewards.get(\'fuel\', 0)}', str(total_profile_rewards.get('fuel', 0)))
    template_content = template_content.replace('{total_profile_rewards.get(\'gas\', 0)}', str(total_profile_rewards.get('gas', 0)))
    template_content = template_content.replace('{kai_search_query}', kai_search_query)
    template_content = template_content.replace('{mode}', mode)
    
    return template_content

@analytics_bp.route('/uploaded_tracks')
@login_required
def uploaded_tracks_analytics():
    """Analytics for uploaded tracks"""
    if db is None:
        return "<h1>Database not available</h1><p>Please check database connection</p>"
    
    last_30_days = get_date_range(30)
    
    # Upload metrics
    total_uploaded = safe_execute_query(lambda: db.session.query(Track).filter(Track.created_at >= last_30_days[0]).count())
    uploaded_30d = safe_execute_query(lambda: db.session.query(Track).filter(Track.created_at >= last_30_days[0]).count())
    
    # Genre distribution
    tracks_by_genre = safe_execute_query(lambda: db.session.query(
        Track.genre, func.count(Track.id).label('count')
    ).filter(Track.created_at >= last_30_days[0]).group_by(Track.genre).order_by(desc('count')).all())
    
    # Upload trends
    upload_trends = safe_execute_query(lambda: db.session.query(
        func.date(Track.created_at).label('date'),
        func.count(Track.id).label('count')
    ).filter(Track.created_at >= last_30_days[0]).group_by('date').order_by('date').all())
    
    # Popular tracks
    popular_tracks = safe_execute_query(lambda: db.session.query(
        Track.title, Track.artist_name, func.count(TInteraction.id).label('interactions')
    ).join(TInteraction).group_by(Track.id).order_by(desc('interactions')).limit(20).all())
    
    analytics_data = {
        'total_uploaded': total_uploaded or 0,
        'uploaded_30d': uploaded_30d or 0,
        'tracks_by_genre': tracks_by_genre or [],
        'upload_trends': upload_trends or [],
        'popular_tracks': popular_tracks or []
    }
    
    return render_template('analytics/uploaded_tracks.html', **analytics_data)

@analytics_bp.route('/tias')
@login_required
def tias_analytics():
    """Track Interaction Analytics (TIAS)"""
    if db is None:
        return render_template('analytics/tias.html', error="Database not available")
    
    last_30_days = get_date_range(30)
    
    # Total interactions
    total_interactions = safe_execute_query(lambda: db.session.query(TInteraction).count())
    interactions_30d = safe_execute_query(lambda: db.session.query(TInteraction).filter(
        TInteraction.created_at >= last_30_days[0]
    ).count())
    
    # Interactions by type
    interactions_by_type = safe_execute_query(lambda: db.session.query(
        TInteraction.interaction_type, func.count(TInteraction.id).label('count')
    ).group_by(TInteraction.interaction_type).order_by(desc('count')).all())
    
    # Daily interaction trends
    daily_trends = safe_execute_query(lambda: db.session.query(
        func.date(TInteraction.created_at).label('date'),
        func.count(TInteraction.id).label('interactions')
    ).filter(TInteraction.created_at >= last_30_days[0]).group_by('date').order_by('date').all())
    
    # Most interacted tracks
    most_interacted = safe_execute_query(lambda: db.session.query(
        Track.title, Track.artist_name, func.count(TInteraction.id).label('interactions')
    ).join(TInteraction).group_by(Track.id).order_by(
        desc('interactions')
    ).limit(20).all())
    
    analytics_data = {
        'total_interactions': total_interactions or 0,
        'interactions_30d': interactions_30d or 0,
        'interactions_by_type': interactions_by_type or [],
        'daily_trends': daily_trends or [],
        'most_interacted': most_interacted or []
    }
    
    return render_template('analytics/tias.html', **analytics_data)

@analytics_bp.route('/pias')
@login_required
def pias_analytics():
    """Performance Interaction Analytics (PIAS)"""
    if db is None:
        return render_template('analytics/pias.html', error="Database not available")
    
    last_30_days = get_date_range(30)
    
    # Performance metrics
    total_listening = safe_execute_query(lambda: db.session.query(UserListening).count())
    listening_30d = safe_execute_query(lambda: db.session.query(UserListening).filter(
        UserListening.created_at >= last_30_days[0]
    ).count())
    
    # Total likes
    total_likes = safe_execute_query(lambda: db.session.query(UserLike).count())
    likes_30d = safe_execute_query(lambda: db.session.query(UserLike).filter(
        UserLike.created_at >= last_30_days[0]
    ).count())
    
    # Downloads
    total_downloads = safe_execute_query(lambda: db.session.query(Downloadings).count())
    downloads_30d = safe_execute_query(lambda: db.session.query(Downloadings).filter(
        Downloadings.created_at >= last_30_days[0]
    ).count())
    
    # Comments
    total_comments = safe_execute_query(lambda: db.session.query(Commentings).count())
    comments_30d = safe_execute_query(lambda: db.session.query(Commentings).filter(
        Commentings.created_at >= last_30_days[0]
    ).count())
    
    # Top performing tracks
    top_performing = safe_execute_query(lambda: db.session.query(
        Track.title, Track.artist_name,
        func.count(UserListening.id).label('listens'),
        func.count(UserLike.id).label('likes'),
        func.count(Downloadings.id).label('downloads')
    ).outerjoin(UserListening).outerjoin(UserLike).outerjoin(Downloadings).group_by(
        Track.id
    ).order_by(desc('listens')).limit(20).all())
    
    analytics_data = {
        'total_listening': total_listening or 0,
        'listening_30d': listening_30d or 0,
        'total_likes': total_likes or 0,
        'likes_30d': likes_30d or 0,
        'total_downloads': total_downloads or 0,
        'downloads_30d': downloads_30d or 0,
        'total_comments': total_comments or 0,
        'comments_30d': comments_30d or 0,
        'top_performing': top_performing or []
    }
    
    return render_template('analytics/pias.html', **analytics_data)

@analytics_bp.route('/sias')
@login_required
def sias_analytics():
    """Social Interaction Analytics (SIAS)"""
    if db is None:
        return render_template('analytics/sias.html', error="Database not available")
    
    last_30_days = get_date_range(30)
    
    # Social metrics
    total_followers = safe_execute_query(lambda: db.session.query(UserFollower).count())
    followers_30d = safe_execute_query(lambda: db.session.query(UserFollower).filter(
        UserFollower.created_at >= last_30_days[0]
    ).count())
    
    # User engagement
    active_users = safe_execute_query(lambda: db.session.query(
        func.count(func.distinct(TInteraction.user_id))
    ).filter(TInteraction.created_at >= last_30_days[0]).scalar())
    
    # Most followed users
    most_followed = safe_execute_query(lambda: db.session.query(
        User.username, func.count(UserFollower.follower_id).label('followers')
    ).join(UserFollower, User.id == UserFollower.followed_id).group_by(
        User.id
    ).order_by(desc('followers')).limit(20).all())
    
    # Most social users (by interactions)
    most_social = safe_execute_query(lambda: db.session.query(
        User.username, func.count(TInteraction.id).label('interactions')
    ).join(TInteraction).filter(
        TInteraction.created_at >= last_30_days[0]
    ).group_by(User.id).order_by(desc('interactions')).limit(20).all())
    
    analytics_data = {
        'total_followers': total_followers or 0,
        'followers_30d': followers_30d or 0,
        'active_users': active_users or 0,
        'most_followed': most_followed or [],
        'most_social': most_social or []
    }
    
    return render_template('analytics/sias.html', **analytics_data)

@analytics_bp.route('/aias')
@login_required
def aias_analytics():
    """Comprehensive Advertising Interaction Analytics (AIAS)"""
    if db is None:
        return "<h1>Database not available</h1><p>Please check database connection</p>"
    
    # Parse date range from query params
    start_dt, end_dt = _parse_daterange()
    campaign_id = request.args.get("campaign_id", type=int)
    
    # -------------------------------------------------------
    # CREATOR (ADVERTISER) PANEL — campaigns I own
    # -------------------------------------------------------
    advertiser = safe_execute_query(lambda: db.session.query(Advertiser).filter_by(user_id=current_user.id).first())
    creator_campaigns = []
    if advertiser:
        creator_campaigns = safe_execute_query(lambda: db.session.query(
            AdvertisingCampaign.id, AdvertisingCampaign.title
        ).filter(
            AdvertisingCampaign.advertiser_id == advertiser.id
        ))
        if campaign_id:
            creator_campaigns = creator_campaigns.filter(AdvertisingCampaign.id == campaign_id)
        creator_campaigns = creator_campaigns.all()
    
    creator_campaign_ids = [c.id for c in creator_campaigns] or [-1]
    creator_names = {c.id: c.title for c in creator_campaigns}
    
    # Daily aggregates per campaign (creator "spent" = sum of viewer-awarded AIA points on my campaigns)
    creator_daily_rows = safe_execute_query(lambda: db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.date(AdvertisingView.timestamp).label("d"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(creator_campaign_ids),
        AdvertisingView.timestamp.between(start_dt, end_dt),
    ).group_by("cid", "d").all())
    
    # Totals per campaign
    creator_totals_rows = safe_execute_query(lambda: db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(creator_campaign_ids),
        AdvertisingView.timestamp.between(start_dt, end_dt),
    ).group_by("cid").all())
    
    # -------------------------------------------------------
    # VIEWER PANEL — campaigns I watched
    # -------------------------------------------------------
    viewer_campaign_rows = safe_execute_query(lambda: db.session.query(
        AdvertisingCampaign.id, AdvertisingCampaign.title
    ).join(AdvertisingView, AdvertisingView.campaign_id == AdvertisingCampaign.id).filter(
        AdvertisingView.user_id == current_user.id,
        AdvertisingView.timestamp.between(start_dt, end_dt),
    ))
    if campaign_id:
        viewer_campaign_rows = viewer_campaign_rows.filter(AdvertisingCampaign.id == campaign_id)
    viewer_pairs = viewer_campaign_rows.all()
    viewer_names = {cid: title for cid, title in viewer_pairs}
    viewer_campaign_ids = list(viewer_names.keys()) or [-1]
    
    viewer_daily_rows = safe_execute_query(lambda: db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.date(AdvertisingView.timestamp).label("d"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(viewer_campaign_ids),
        AdvertisingView.user_id == current_user.id,
        AdvertisingView.timestamp.between(start_dt, end_dt),
    ).group_by("cid", "d").all())
    
    viewer_totals_rows = safe_execute_query(lambda: db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(viewer_campaign_ids),
        AdvertisingView.user_id == current_user.id,
        AdvertisingView.timestamp.between(start_dt, end_dt),
    ).group_by("cid").all())
    
    # -------------------------------------------------------
    # AIAExchange SUMMARY
    # -------------------------------------------------------
    exchange_rows = safe_execute_query(lambda: db.session.query(
        AIAExchange.role,
        func.count(AIAExchange.id),
        func.sum(AIAExchange.used_aia),
        func.sum(AIAExchange.mccc_gain),
        func.sum(AIAExchange.fuel_gain),
        func.sum(AIAExchange.gas_gain),
        func.sum(AIAExchange.burned_mccc),
        func.sum(AIAExchange.burned_fuel),
        func.sum(AIAExchange.burned_gas),
    ).filter(
        AIAExchange.user_id == current_user.id,
        AIAExchange.timestamp.between(start_dt, end_dt),
    ).group_by(AIAExchange.role).all())
    
    exchange_summary = {
        "viewer": {"count": 0, "used_aia": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0,
                   "burn_mccc": 0.0, "burn_fuel": 0.0, "burn_gas": 0.0},
        "creator": {"count": 0, "used_aia": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0,
                    "burn_mccc": 0.0, "burn_fuel": 0.0, "burn_gas": 0.0},
    }
    for role, cnt, used, m, f, g, bm, bf, bg in exchange_rows or []:
        entry = exchange_summary.get(role, {})
        if entry:
            entry["count"] = int(cnt or 0)
            entry["used_aia"] = float(used or 0.0)
            entry["mccc"] = float(m or 0.0)
            entry["fuel"] = float(f or 0.0)
            entry["gas"] = float(g or 0.0)
            entry["burn_mccc"] = float(bm or 0.0)
            entry["burn_fuel"] = float(bf or 0.0)
            entry["burn_gas"] = float(bg or 0.0)
    
    # Render template from analytics module
    current_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(current_dir, 'templates', 'aias.html')
    
    with open(template_path, 'r') as f:
        template_content = f.read()
    
    # Simple template replacement
    template_content = template_content.replace('{{ url_for(\'analytics.analytics_static\', filename=\'css/analytics.css\') }}', '/analytics/static/css/analytics.css')
    template_content = template_content.replace('{{ url_for(\'analytics.analytics_static\', filename=\'js/analytics.js\') }}', '/analytics/static/js/analytics.js')
    
    return template_content

def _parse_daterange():
    """Parse date range from query parameters"""
    from datetime import datetime, timedelta
    
    default_days = 30
    start_str = request.args.get('start')
    end_str = request.args.get('end')
    
    if start_str and end_str:
        try:
            start_dt = datetime.strptime(start_str, '%Y-%m-%d')
            end_dt = datetime.strptime(end_str, '%Y-%m-%d')
            # Make end_dt inclusive (end of day)
            end_dt = end_dt.replace(hour=23, minute=59, second=59)
        except ValueError:
            start_dt = datetime.now() - timedelta(days=default_days)
            end_dt = datetime.now()
    else:
        start_dt = datetime.now() - timedelta(days=default_days)
        end_dt = datetime.now()
    
    return start_dt, end_dt

# API endpoints for real-time data
@analytics_bp.route('/api/overview')
@login_required
def analytics_overview_api():
    """API endpoint for analytics overview data"""
    if db is None:
        return jsonify({'error': 'Database not available'})
    
    last_30_days = get_date_range(30)
    
    data = {
        'users': safe_execute_query(lambda: db.session.query(User).count()) or 0,
        'tracks': safe_execute_query(lambda: db.session.query(Track).count()) or 0,
        'interactions': safe_execute_query(lambda: db.session.query(TInteraction).count()) or 0,
        'new_users_30d': safe_execute_query(lambda: db.session.query(User).filter(
            User.created_at >= last_30_days[0]
        ).count()) or 0,
        'new_tracks_30d': safe_execute_query(lambda: db.session.query(Track).filter(
            Track.created_at >= last_30_days[0]
        ).count()) or 0
    }
    
    return jsonify(data)

@analytics_bp.route('/api/trends/<period>')
@login_required
def analytics_trends_api(period):
    """API endpoint for analytics trends data"""
    if db is None:
        return jsonify({'error': 'Database not available'})
    
    # Parse period (7, 30, 90 days)
    try:
        days = int(period)
    except ValueError:
        days = 30
    
    date_range = get_date_range(days)
    
    # Get daily trends for different metrics
    user_trends = safe_execute_query(lambda: db.session.query(
        func.date(User.created_at).label('date'),
        func.count(User.id).label('count')
    ).filter(User.created_at >= date_range[0]).group_by('date').order_by('date').all())
    
    track_trends = safe_execute_query(lambda: db.session.query(
        func.date(Track.created_at).label('date'),
        func.count(Track.id).label('count')
    ).filter(Track.created_at >= date_range[0]).group_by('date').order_by('date').all())
    
    interaction_trends = safe_execute_query(lambda: db.session.query(
        func.date(TInteraction.created_at).label('date'),
        func.count(TInteraction.id).label('count')
    ).filter(TInteraction.created_at >= date_range[0]).group_by('date').order_by('date').all())
    
    data = {
        'user_trends': [[str(row.date), row.count] for row in (user_trends or [])],
        'track_trends': [[str(row.date), row.count] for row in (track_trends or [])],
        'interaction_trends': [[str(row.date), row.count] for row in (interaction_trends or [])]
    }
    
    return jsonify(data)
