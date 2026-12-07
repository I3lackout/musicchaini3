"""
User interaction routes module
Handles user interaction pages and endpoints
"""

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user

# Create blueprint
user_interaction_bp = Blueprint('user_interactions', __name__, url_prefix='/user')


# Import required dependencies (these would be available in main app)
# from models import User, PInteraction, SInteraction, TInteraction


@user_interaction_bp.route('/<int:user_id>/pinteractions')
@login_required
def PInteractions(user_id):
    """Display PInteractions page for a user"""
    # Get target user
    target_user = User.query.get(user_id)
    if not target_user:
        return jsonify({"error": "User not found"}), 404
    
    # Check permissions - users can only see their own PInteractions
    if target_user.id != current_user.id:
        return jsonify({"error": "Permission denied"}), 403
    
    # Get PInteractions
    pinteractions = PInteraction.query.filter_by(user_id=user_id)\
        .order_by(PInteraction.timestamp.desc())\
        .limit(50)\
        .all()
    
    # Get received PInteractions
    received_pinteractions = PInteraction.query.filter_by(target_user_id=user_id)\
        .order_by(PInteraction.timestamp.desc())\
        .limit(50)\
        .all()
    
    return render_template(
        'pinteractions.html',
        user=target_user,
        pinteractions=pinteractions,
        received_pinteractions=received_pinteractions,
        title=f"🤝 {target_user.username}'s PInteractions"
    )


@user_interaction_bp.route('/<int:user_id>/sinteractions')
@login_required
def SInteractions(user_id):
    """Display SInteractions page for a user"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    
    # Check permissions - users can only see their own SInteractions
    if user.id != current_user.id:
        return jsonify({"error": "Permission denied"}), 403
    
    # Get SInteractions
    sinteractions = SInteraction.query.filter_by(user_id=user_id)\
        .order_by(SInteraction.created_at.desc())\
        .limit(50)\
        .all()
    
    return render_template(
        'sinteractions.html',
        user=user,
        sinteractions=sinteractions,
        title=f"🎵 {user.username}'s SInteractions"
    )


@user_interaction_bp.route('/<int:user_id>/tinteractions/<int:track_id>/<string:username>')
@login_required
def TInteractions(user_id, track_id, username):
    """Display TInteractions for a specific track and user"""
    # Constants for MCCC calculations
    MCCC_PER_LISTEN = 0.000001
    MCCC_PER_LIKE = 0.000002
    MCCC_PER_BOOST = 0.000005
    MCCC_PER_COMMENT = 0.000003
    MCCC_PER_DOWNLOAD = 0.000004
    
    # Get user
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    
    # Check permissions
    if user.id != current_user.id:
        return jsonify({"error": "Permission denied"}), 403
    
    # Get track
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404
    
    # Get TInteractions for this track and user
    tinteractions = TInteraction.query.filter_by(
        user_id=user_id,
        track_id=track_id
    ).order_by(TInteraction.created_at.desc()).all()
    
    # Calculate totals
    totals = {
        'listened': len([t for t in tinteractions if t.interaction_type == 'listened']),
        'liked': len([t for t in tinteractions if t.interaction_type == 'liked']),
        'boosted': len([t for t in tinteractions if t.interaction_type == 'boosted']),
        'commented': len([t for t in tinteractions if t.interaction_type == 'commented']),
        'downloaded': len([t for t in tinteractions if t.interaction_type == 'downloaded']),
        'total_mccc': sum(float(t.mccc_gained or 0) for t in tinteractions),
        'total_fuel': sum(float(t.fuel_gained or 0) for t in tinteractions),
        'total_gas': sum(float(t.gas_gained or 0) for t in tinteractions),
        'total_itc': sum(float(t.itc_gained or 0) for t in tinteractions)
    }
    
    return render_template(
        'track_tinteractions.html',
        user=user,
        track=track,
        tinteractions=tinteractions,
        totals=totals,
        title=f"🎵 {track.title} - {user.username}'s Interactions"
    )
