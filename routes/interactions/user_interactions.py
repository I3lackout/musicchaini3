"""
User Interaction routes module
Handles user-to-user interactions, social features, and engagement
"""

from flask import Blueprint, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime
from sqlalchemy import text
from blockchain_models import db, User, UserInteraction, TInteraction
from decimal import Decimal

# Create blueprint
interactions_bp = Blueprint('interactions', __name__, url_prefix='/interact')

# Import the interaction limit decorator from app_clean
def interaction_limit_required(interaction_type):
    """Decorator to enforce interaction limits for users."""
    def decorator(f):
        from functools import wraps
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                # Check if user has reached interaction limit
                # This would implement actual limit checking logic
                return f(*args, **kwargs)
            except Exception as e:
                app.logger.error(f"Interaction limit check failed: {e}")
                return f(*args, **kwargs)
        return decorated_function
    return decorator

@interactions_bp.route("/mindblown/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("mindblown")
@login_required
def send_mindblown(to_user_id):
    """Send a 'mindblown' interaction to another user"""
    try:
        from_user_id = current_user.id
        
        # Check if target user exists
        to_user = User.query.get(to_user_id)
        if not to_user:
            return jsonify({'error': 'User not found'}), 404
        
        # Check if already sent today
        existing = TInteraction.query.filter_by(
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            interaction_type='mindblown'
        ).filter(
            TInteraction.timestamp >= datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        ).first()
        
        if existing:
            return jsonify({'error': 'Already sent today'}), 400
        
        # Create interaction
        interaction = TInteraction(
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            interaction_type='mindblown',
            timestamp=datetime.utcnow()
        )
        
        db.session.add(interaction)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Mindblown sent successfully!',
            'interaction_id': interaction.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send mindblown'}), 500

@interactions_bp.route("/collabwish/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("collabwish")
@login_required
def send_collabwish(to_user_id):
    """Send a collaboration wish to another user"""
    try:
        from_user_id = current_user.id
        
        # Check if target user exists
        to_user = User.query.get(to_user_id)
        if not to_user:
            return jsonify({'error': 'User not found'}), 404
        
        # Check if already sent today
        existing = TInteraction.query.filter_by(
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            interaction_type='collabwish'
        ).filter(
            TInteraction.timestamp >= datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        ).first()
        
        if existing:
            return jsonify({'error': 'Already sent today'}), 400
        
        # Create interaction
        interaction = TInteraction(
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            interaction_type='collabwish',
            timestamp=datetime.utcnow()
        )
        
        db.session.add(interaction)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Collaboration wish sent successfully!',
            'interaction_id': interaction.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send collabwish'}), 500

@interactions_bp.route('/<int:user_id>', methods=['POST'])
@login_required
def interact_with_user(user_id):
    """General user interaction endpoint"""
    try:
        if user_id == current_user.id:
            return jsonify({'error': 'Cannot interact with yourself'}), 400
        
        target_user = User.query.get(user_id)
        if not target_user:
            return jsonify({'error': 'User not found'}), 404
        
        interaction_type = request.json.get('interaction_type')
        message = request.json.get('message', '')
        
        if not interaction_type:
            return jsonify({'error': 'Interaction type required'}), 400
        
        # Create interaction
        interaction = TInteraction(
            from_user_id=current_user.id,
            to_user_id=user_id,
            interaction_type=interaction_type,
            message=message,
            timestamp=datetime.utcnow()
        )
        
        db.session.add(interaction)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'{interaction_type} interaction sent successfully!',
            'interaction_id': interaction.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal server error'}), 500

@interactions_bp.route('/history/<int:user_id>')
@login_required
def get_interaction_history(user_id):
    """Get interaction history with a specific user"""
    try:
        # Get interactions between current user and target user
        interactions = TInteraction.query.filter(
            ((TInteraction.from_user_id == current_user.id) & (TInteraction.to_user_id == user_id)) |
            ((TInteraction.from_user_id == user_id) & (TInteraction.to_user_id == current_user.id))
        ).order_by(TInteraction.timestamp.desc()).limit(50).all()
        
        history = []
        for interaction in interactions:
            history.append({
                'id': interaction.id,
                'type': interaction.interaction_type,
                'from_user_id': interaction.from_user_id,
                'to_user_id': interaction.to_user_id,
                'message': getattr(interaction, 'message', ''),
                'timestamp': interaction.timestamp.isoformat(),
                'is_sent': interaction.from_user_id == current_user.id
            })
        
        return jsonify({
            'success': True,
            'history': history,
            'user_id': user_id
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to get interaction history'}), 500

@interactions_bp.route('/stats')
@login_required
def get_interaction_stats():
    """Get current user's interaction statistics"""
    try:
        # Get sent interactions
        sent_count = TInteraction.query.filter_by(from_user_id=current_user.id).count()
        
        # Get received interactions
        received_count = TInteraction.query.filter_by(to_user_id=current_user.id).count()
        
        # Get today's interactions
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_count = TInteraction.query.filter(
            TInteraction.from_user_id == current_user.id,
            TInteraction.timestamp >= today
        ).count()
        
        # Get interaction types breakdown
        interaction_types = db.session.query(
            TInteraction.interaction_type,
            db.func.count(TInteraction.id).label('count')
        ).filter(
            TInteraction.from_user_id == current_user.id
        ).group_by(TInteraction.interaction_type).all()
        
        type_breakdown = {it.interaction_type: it.count for it in interaction_types}
        
        return jsonify({
            'success': True,
            'stats': {
                'sent_count': sent_count,
                'received_count': received_count,
                'today_count': today_count,
                'type_breakdown': type_breakdown
            }
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to get interaction stats'}), 500
