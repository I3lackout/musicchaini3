"""
User interaction routes module
Handles personal interactions, TInteractions, and user-to-user communications
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import datetime
from sqlalchemy import func

from blockchain_models import db, User, Track, TInteraction, PInteraction

# Create blueprint
user_interactions_bp = Blueprint('user_interactions', __name__, url_prefix='/interact')


@user_interactions_bp.route('/mindblown/<int:to_user_id>', methods=["POST"])
@login_required
def mindblown(to_user_id):
    """Send mindblown interaction to user"""
    try:
        to_user = User.query.get_or_404(to_user_id)
        if to_user.is_deleted:
            return jsonify({'error': 'User not found'}), 404
        
        # Check if user can send this interaction
        if not can_send_interaction(current_user, to_user, 'mindblown'):
            return jsonify({'error': 'Cannot send this interaction'}), 400
        
        # Create the interaction
        interaction = PInteraction(
            user_from_id=current_user.id,
            user_to_id=to_user_id,
            interaction_type='mindblown',
            created_at=datetime.utcnow()
        )
        
        db.session.add(interaction)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Mindblown sent to {to_user.username}!'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send interaction'}), 500


@user_interactions_bp.route('/collabwish/<int:to_user_id>', methods=["POST"])
@login_required
def collabwish(to_user_id):
    """Send collaboration wish to user"""
    try:
        to_user = User.query.get_or_404(to_user_id)
        if to_user.is_deleted:
            return jsonify({'error': 'User not found'}), 404
        
        # Check if user can send this interaction
        if not can_send_interaction(current_user, to_user, 'collab_request'):
            return jsonify({'error': 'Cannot send this interaction'}), 400
        
        # Create the interaction
        interaction = PInteraction(
            user_from_id=current_user.id,
            user_to_id=to_user_id,
            interaction_type='collab_request',
            created_at=datetime.utcnow()
        )
        
        db.session.add(interaction)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Collaboration request sent to {to_user.username}!'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send interaction'}), 500


@user_interactions_bp.route('/<int:user_id>', methods=['POST'])
@login_required
def interact_with_user(user_id):
    """General user interaction endpoint"""
    try:
        to_user = User.query.get_or_404(user_id)
        if to_user.is_deleted:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        interaction_type = data.get('interaction_type')
        
        if not interaction_type:
            return jsonify({'error': 'Interaction type is required'}), 400
        
        # Validate interaction type
        valid_interactions = [
            'stalk', 'hugg', 'promote', 'collab_request', 'inspire',
            'propose_trade', 'favourite', 'mentor', 'send_gift', 'remix_request',
            'mindblown', 'peek'
        ]
        
        if interaction_type not in valid_interactions:
            return jsonify({'error': 'Invalid interaction type'}), 400
        
        # Check if user can send this interaction
        if not can_send_interaction(current_user, to_user, interaction_type):
            return jsonify({'error': 'Cannot send this interaction'}), 400
        
        # Create the interaction
        interaction = PInteraction(
            user_from_id=current_user.id,
            user_to_id=to_user_id,
            interaction_type=interaction_type,
            created_at=datetime.utcnow()
        )
        
        db.session.add(interaction)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'{interaction_type.title()} sent to {to_user.username}!'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send interaction'}), 500


@user_interactions_bp.route('/tinteraction/listened')
@login_required
def tinteraction_listened():
    """TInteraction - tracks listened to"""
    title = "🎧 Tracks You've Listened To 🎧"
    
    # Get user's listened tracks
    listened_data = (
        db.session.query(
            Track,
            User,
            TInteraction.listenings,
            TInteraction.playtime
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.listenings > 0)
        .order_by(TInteraction.last_listened_at.desc())
        .all()
    )

    return render_template(
        'user_tinteraction_listened.html',
        title=title,
        listened_data=listened_data
    )


@user_interactions_bp.route('/tinteraction/liked')
@login_required
def tinteraction_liked():
    """TInteraction - tracks liked"""
    title = "❤️ Tracks You've Liked ❤️"
    
    # Get user's liked tracks
    liked_data = (
        db.session.query(
            Track,
            User,
            TInteraction.like_count
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.like_count > 0)
        .order_by(TInteraction.last_liked_at.desc())
        .all()
    )

    return render_template(
        'user_tinteraction_liked.html',
        title=title,
        liked_data=liked_data
    )


@user_interactions_bp.route('/tinteraction/boosted')
@login_required
def tinteraction_boosted():
    """TInteraction - tracks boosted"""
    title = "⚡ Tracks You've Boosted ⚡"
    
    # Get user's boosted tracks
    boosted_data = (
        db.session.query(
            Track,
            User,
            TInteraction.boost_count
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.boost_count > 0)
        .order_by(TInteraction.last_boosted_at.desc())
        .all()
    )

    return render_template(
        'user_tinteraction_boosted.html',
        title=title,
        boosted_data=boosted_data
    )


@user_interactions_bp.route('/tinteraction/track_followed')
@login_required
def tinteraction_track_followed():
    """TInteraction - tracks followed"""
    title = "⭐ Tracks You've Followed ⭐"
    
    # Get user's followed tracks
    followed_data = (
        db.session.query(
            Track,
            User,
            TInteraction.follow_count
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.follow_count > 0)
        .order_by(TInteraction.last_followed_at.desc())
        .all()
    )

    return render_template(
        'user_tinteraction_track_followed.html',
        title=title,
        followed_data=followed_data
    )


@user_interactions_bp.route('/tinteraction/downloaded')
@login_required
def tinteraction_downloaded():
    """TInteraction - tracks downloaded"""
    title = "📥 Tracks You've Downloaded 📥"
    
    # Get user's downloaded tracks
    downloaded_data = (
        db.session.query(
            Track,
            User,
            TInteraction.download_count
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.download_count > 0)
        .order_by(TInteraction.last_downloaded_at.desc())
        .all()
    )

    return render_template(
        'user_tinteraction_downloaded.html',
        title=title,
        downloaded_data=downloaded_data
    )


@user_interactions_bp.route('/tinteraction/commented')
@login_required
def tinteraction_commented():
    """TInteraction - tracks commented on"""
    title = "💬 Tracks You've Commented On 💬"
    
    # Get user's commented tracks
    commented_data = (
        db.session.query(
            Track,
            User,
            TInteraction.comment_count
        )
        .join(User, Track.user_id == User.id)
        .join(TInteraction, Track.id == TInteraction.track_id)
        .filter(TInteraction.user_id == current_user.id)
        .filter(TInteraction.comment_count > 0)
        .order_by(TInteraction.last_commented_at.desc())
        .all()
    )

    return render_template(
        'user_tinteraction_commented.html',
        title=title,
        commented_data=commented_data
    )


@user_interactions_bp.route('/dashboard')
@login_required
def interaction_dashboard():
    """User interaction dashboard"""
    title = "📊 Your Interaction Dashboard 📊"
    
    # Get interaction statistics
    pinteraction_stats = (
        db.session.query(
            PInteraction.interaction_type,
            func.count(PInteraction.id).label('count')
        )
        .filter_by(user_from_id=current_user.id)
        .group_by(PInteraction.interaction_type)
        .all()
    )
    
    # Get TInteraction statistics
    tinteraction_stats = {
        'listened': db.session.query(func.sum(TInteraction.listenings)).filter_by(user_id=current_user.id).scalar() or 0,
        'liked': db.session.query(func.sum(TInteraction.like_count)).filter_by(user_id=current_user.id).scalar() or 0,
        'boosted': db.session.query(func.sum(TInteraction.boost_count)).filter_by(user_id=current_user.id).scalar() or 0,
        'followed': db.session.query(func.sum(TInteraction.follow_count)).filter_by(user_id=current_user.id).scalar() or 0,
        'downloaded': db.session.query(func.sum(TInteraction.download_count)).filter_by(user_id=current_user.id).scalar() or 0,
        'commented': db.session.query(func.sum(TInteraction.comment_count)).filter_by(user_id=current_user.id).scalar() or 0,
    }
    
    # Get recent interactions
    recent_pinteractions = (
        PInteraction.query.filter_by(user_from_id=current_user.id)
        .order_by(PInteraction.created_at.desc())
        .limit(10)
        .all()
    )
    
    recent_tinteractions = (
        TInteraction.query.filter_by(user_id=current_user.id)
        .order_by(TInteraction.updated_at.desc())
        .limit(10)
        .all()
    )

    return render_template(
        'interaction_dashboard.html',
        title=title,
        pinteraction_stats=dict(pinteraction_stats),
        tinteraction_stats=tinteraction_stats,
        recent_pinteractions=recent_pinteractions,
        recent_tinteractions=recent_tinteractions
    )


# Helper functions
def can_send_interaction(from_user, to_user, interaction_type):
    """Check if user can send interaction to another user"""
    # Don't allow self-interactions
    if from_user.id == to_user.id:
        return False
    
    # Check if users are deleted
    if from_user.is_deleted or to_user.is_deleted:
        return False
    
    # Check rate limits (could implement based on user tier)
    # For now, allow all interactions
    
    return True


def get_interaction_cost(interaction_type, user_tier='Iron'):
    """Get cost of interaction based on type and user tier"""
    # This would return the cost in resources
    costs = {
        'mindblown': {'mccc': 0.1, 'fuel': 0.01, 'gas': 0.01},
        'collab_request': {'mccc': 0.05, 'fuel': 0.005, 'gas': 0.005},
        'favourite': {'mccc': 0.02, 'fuel': 0.002, 'gas': 0.002},
        # Add more interaction costs
    }
    
    return costs.get(interaction_type, {'mccc': 0.01, 'fuel': 0.001, 'gas': 0.001})
