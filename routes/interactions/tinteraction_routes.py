"""
Track interaction routes module
Handles track interactions (tinteractions) like listened, liked, boosted, etc.
"""

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user

# Create blueprint
tinteraction_bp = Blueprint('tinteractions', __name__, url_prefix='/user/<username>/tinteractions')


# Import required dependencies (these would be available in main app)
# from models import User, Track, TInteraction
# from utils import get_user_by_username


# Configuration for different tinteraction types
TINTERACTION_DETAIL_CONFIG = {
    "listened": {
        "title": "Tracks Listened",
        "description": "Tracks you have listened to",
        "icon": "🎵",
        "color": "#1DB954"
    },
    "liked": {
        "title": "Tracks Liked", 
        "description": "Tracks you have liked",
        "icon": "❤️",
        "color": "#E91E63"
    },
    "boosted": {
        "title": "Tracks Boosted",
        "description": "Tracks you have boosted with resources",
        "icon": "🚀", 
        "color": "#FF9800"
    },
    "track-followed": {
        "title": "Tracks Followed",
        "description": "Tracks you are following",
        "icon": "👥",
        "color": "#2196F3"
    },
    "downloaded": {
        "title": "Tracks Downloaded",
        "description": "Tracks you have downloaded",
        "icon": "⬇️",
        "color": "#9C27B0"
    },
    "commented": {
        "title": "Tracks Commented",
        "description": "Tracks you have commented on",
        "icon": "💬",
        "color": "#607D8B"
    },
    "totals": {
        "title": "Interaction Totals",
        "description": "Total resources gained from all track interactions",
        "icon": "📊",
        "color": "#795548"
    }
}

# Alias for compatibility
TINTERACTION_DETAIL_CONFIG["track-followed"] = TINTERACTION_DETAIL_CONFIG["track-followed"]


@tinteraction_bp.route('/<int:track_id>/<string:action>')
@login_required
def user_tinteraction_detail(username, track_id, action):
    """Display detailed information about a specific track interaction"""
    config = TINTERACTION_DETAIL_CONFIG.get(action.lower())
    if not config:
        return jsonify({"error": "Invalid interaction type"}), 404
    
    # Get user by username
    user = get_user_by_username(username)
    if not user:
        return jsonify({"error": "User not found"}), 404
    
    # Get track
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404
    
    # Check permissions - users can only see their own interaction details
    if user.id != current_user.id:
        return jsonify({"error": "Permission denied"}), 403
    
    # Get interaction data based on action type
    if action.lower() == "totals":
        interaction_data = get_track_interaction_totals(user.id, track_id)
    else:
        interaction_data = get_track_interactions(user.id, track_id, action.lower())
    
    return render_template(
        'tinteraction_detail.html',
        user=user,
        track=track,
        action=action,
        config=config,
        interaction_data=interaction_data,
        title=f"{config['icon']} {config['title']} - {track.title}"
    )


@tinteraction_bp.route('/<int:track_id>/listened')
@login_required
def user_tinteraction_listened(username, track_id):
    """Track listened interactions"""
    return user_tinteraction_detail(username, track_id, 'listened')


@tinteraction_bp.route('/<int:track_id>/liked')
@login_required
def user_tinteraction_liked(username, track_id):
    """Track liked interactions"""
    return user_tinteraction_detail(username, track_id, 'liked')


@tinteraction_bp.route('/<int:track_id>/boosted')
@login_required
def user_tinteraction_boosted(username, track_id):
    """Track boosted interactions"""
    return user_tinteraction_detail(username, track_id, 'boosted')


@tinteraction_bp.route('/<int:track_id>/track-followed')
@login_required
def user_tinteraction_track_followed(username, track_id):
    """Track followed interactions"""
    return user_tinteraction_detail(username, track_id, 'track-followed')


@tinteraction_bp.route('/<int:track_id>/downloaded')
@login_required
def user_tinteraction_downloaded(username, track_id):
    """Track downloaded interactions"""
    return user_tinteraction_detail(username, track_id, 'downloaded')


@tinteraction_bp.route('/<int:track_id>/commented')
@login_required
def user_tinteraction_commented(username, track_id):
    """Track commented interactions"""
    return user_tinteraction_detail(username, track_id, 'commented')


@tinteraction_bp.route('/<int:track_id>/totals')
@login_required
def total_track_tinteraction_resources(username, track_id):
    """Total resources gained from track interactions"""
    return user_tinteraction_detail(username, track_id, 'totals')


# Helper functions
def get_user_by_username(username):
    """Get user by username"""
    return User.query.filter_by(username=username).first()


def get_track_interactions(user_id, track_id, interaction_type):
    """Get track interactions for a specific type"""
    return TInteraction.query.filter_by(
        user_id=user_id,
        track_id=track_id,
        interaction_type=interaction_type
    ).order_by(TInteraction.created_at.desc()).all()


def get_track_interaction_totals(user_id, track_id):
    """Get total resources gained from all interactions with a track"""
    interactions = TInteraction.query.filter_by(
        user_id=user_id,
        track_id=track_id
    ).all()
    
    totals = {
        'total_interactions': len(interactions),
        'total_mccc': sum(float(i.mccc_gained or 0) for i in interactions),
        'total_fuel': sum(float(i.fuel_gained or 0) for i in interactions),
        'total_gas': sum(float(i.gas_gained or 0) for i in interactions),
        'total_itc': sum(float(i.itc_gained or 0) for i in interactions),
        'interaction_breakdown': {}
    }
    
    # Break down by interaction type
    for interaction in interactions:
        itype = interaction.interaction_type
        if itype not in totals['interaction_breakdown']:
            totals['interaction_breakdown'][itype] = {
                'count': 0,
                'mccc': 0,
                'fuel': 0,
                'gas': 0,
                'itc': 0
            }
        
        totals['interaction_breakdown'][itype]['count'] += 1
        totals['interaction_breakdown'][itype]['mccc'] += float(interaction.mccc_gained or 0)
        totals['interaction_breakdown'][itype]['fuel'] += float(interaction.fuel_gained or 0)
        totals['interaction_breakdown'][itype]['gas'] += float(interaction.gas_gained or 0)
        totals['interaction_breakdown'][itype]['itc'] += float(interaction.itc_gained or 0)
    
    return totals
