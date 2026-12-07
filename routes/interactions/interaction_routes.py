"""
Interaction routes module
Handles user interactions like mindblown, collabwish, pinteractions, and tinteractions
"""

from flask import Blueprint, request, jsonify, render_template
from flask_login import login_required, current_user
from datetime import datetime
import json

# Create blueprint
interaction_bp = Blueprint('interactions', __name__, url_prefix='/interact')


# Import required dependencies (these would be available in the main app)
# from models import User, PInteraction, UserInteraction, TransactionModel
# from utils import safe_commit, create_notification, calculate_resource_gain
# from decorators import interaction_limit_required, requires_min_resources


@interaction_bp.route('/mindblown/<int:to_user_id>', methods=['POST'])
@interaction_limit_required("mindblown")
@login_required
def send_mindblown(to_user_id):
    """Send a mindblown interaction to another user"""
    try:
        # Validate target user
        target_user = User.query.get(to_user_id)
        if not target_user or target_user.is_deleted:
            return jsonify({'error': 'User not found'}), 404
            
        if target_user.id == current_user.id:
            return jsonify({'error': 'Cannot mindblown yourself'}), 400
            
        # Check user has enough PInteractions available
        if current_user.pinteraction_balance <= 0:
            return jsonify({'error': 'Not enough PInteractions available'}), 400
            
        # Create PInteraction
        new_pinteraction = PInteraction(
            user_id=current_user.id,
            target_user_id=to_user_id,
            interaction_type='mindblown',
            timestamp=datetime.utcnow()
        )
        db.session.add(new_pinteraction)
        
        # Also create UserInteraction for compatibility
        interaction = UserInteraction(
            from_user_id=current_user.id,
            to_user_id=to_user_id,
            interaction_type="mindblown"
        )
        db.session.add(interaction)
        
        # Deduct PInteraction balance
        current_user.pinteraction_balance = (current_user.pinteraction_balance or 0) - 1
        
        # Calculate and apply rewards (similar to like but for PInteractions)
        tier_rewards = calculate_resource_gain(
            action_type="PInteraction",
            play_seconds=1,
            listener=current_user,
            creator=target_user
        )
        
        listener_rewards = {k: float(v) for k, v in tier_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in tier_rewards["creator"].items()}
        
        # Apply rewards
        current_user.fuel_balance = (current_user.fuel_balance or 0) + listener_rewards.get("fuel", 0)
        current_user.gas_balance = (current_user.gas_balance or 0) + listener_rewards.get("gas", 0)
        current_user.mccc_balance = (current_user.mccc_balance or 0) + listener_rewards.get("mccc", 0)
        
        target_user.fuel_balance = (target_user.fuel_balance or 0) + creator_rewards.get("fuel", 0)
        target_user.gas_balance = (target_user.gas_balance or 0) + creator_rewards.get("gas", 0)
        target_user.mccc_balance = (target_user.mccc_balance or 0) + creator_rewards.get("mccc", 0)
        
        # Create notification
        create_notification(
            user_id=to_user_id,
            notif_type='mindblown',
            message=f"🤯 {current_user.username} is mindblown by you! 🤯",
            message2=(
                f"🤑 You received {creator_rewards.get('mccc', 0):+.10f} McCC 💎, "
                f"{creator_rewards.get('fuel', 0):+.10f} FUEL ⛽, "
                f"{creator_rewards.get('gas', 0):+.10f} GAS 🛢️ from this mindblown."
            )
        )
        
        safe_commit(db.session)
        
        # Create blockchain transaction and block for PInteraction
        tx_timestamp = datetime.utcnow()
        tx_payload = {
            'activist_fuel': listener_rewards.get("fuel", 0),
            'activist_gas': listener_rewards.get("gas", 0),
            'activist_mccc': listener_rewards.get("mccc", 0),
            'creator_fuel': creator_rewards.get("fuel", 0),
            'creator_gas': creator_rewards.get("gas", 0),
            'creator_mccc': creator_rewards.get("mccc", 0),
            'PIA': -1,
            'interaction': 'mindblown',
            'emoji': '🤯',
            'target_user_id': to_user_id
        }

        tx = TransactionModel(
            from_user=current_user.id,
            to_user=to_user_id,
            track_id=None,  # PInteractions are user-to-user, not track-based
            amount=0.0,
            tx_type='pinteraction_mindblown',
            user_id=current_user.id,
            data=json.dumps(tx_payload),
            timestamp=tx_timestamp
        )

        # Blockchain processing would continue here
        # ... (blockchain transaction creation and processing logic)
        
        return jsonify({
            'success': True,
            'message': 'Mindblown sent successfully!',
            'rewards': {
                'listener': listener_rewards,
                'creator': creator_rewards
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send mindblown'}), 500


@interaction_bp.route('/collabwish/<int:to_user_id>', methods=['POST'])
@interaction_limit_required("collabwish")
@login_required
def send_collabwish(to_user_id):
    """Send a collabwish interaction to another user"""
    try:
        # Validate target user
        target_user = User.query.get(to_user_id)
        if not target_user or target_user.is_deleted:
            return jsonify({'error': 'User not found'}), 404
            
        if target_user.id == current_user.id:
            return jsonify({'error': 'Cannot collabwish yourself'}), 400
            
        # Check user has enough PInteractions available
        if current_user.pinteraction_balance <= 0:
            return jsonify({'error': 'Not enough PInteractions available'}), 400
            
        # Create PInteraction
        new_pinteraction = PInteraction(
            user_id=current_user.id,
            target_user_id=to_user_id,
            interaction_type='collabwish',
            timestamp=datetime.utcnow()
        )
        db.session.add(new_pinteraction)
        
        # Also create UserInteraction for compatibility
        interaction = UserInteraction(
            from_user_id=current_user.id,
            to_user_id=to_user_id,
            interaction_type="collabwish"
        )
        db.session.add(interaction)
        
        # Deduct PInteraction balance
        current_user.pinteraction_balance = (current_user.pinteraction_balance or 0) - 1
        
        # Create notification
        create_notification(
            user_id=to_user_id,
            notif_type='collabwish',
            message=f"🤝 {current_user.username} wants to collaborate with you!",
            message2="Check their profile and reach out!"
        )
        
        safe_commit(db.session)
        
        # Create blockchain transaction
        tx_timestamp = datetime.utcnow()
        tx_payload = {
            'PIA': -1,
            'interaction': 'collabwish',
            'emoji': '🤝',
            'target_user_id': to_user_id
        }

        tx = TransactionModel(
            from_user=current_user.id,
            to_user=to_user_id,
            track_id=None,
            amount=0.0,
            tx_type='pinteraction_collabwish',
            user_id=current_user.id,
            data=json.dumps(tx_payload),
            timestamp=tx_timestamp
        )
        
        # Blockchain processing would continue here
        # ... (blockchain transaction creation and processing logic)
        
        log_track_event("pinteraction.sent", interaction_type="collabwish", from_user_id=current_user.id, to_user_id=to_user_id)
        return jsonify({"success": "Collab wish sent!"})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send collabwish'}), 500


@interaction_bp.route('/<int:user_id>', methods=['POST'])
@login_required
def interact_with_user(user_id):
    """Generic interaction endpoint for various interaction types"""
    # Get interaction type and validate it
    data = request.get_json() or {}
    interaction_type = data.get('interaction_type')
    
    if not interaction_type:
        return jsonify({'error': 'Interaction type is required'}), 400
    
    # Route to specific interaction handler
    if interaction_type == 'mindblown':
        return send_mindblown(user_id)
    elif interaction_type == 'collabwish':
        return send_collabwish(user_id)
    else:
        return jsonify({'error': 'Unknown interaction type'}), 400


# PInteraction routes
@interaction_bp.route('/pinteraction/<string:interaction_type>', methods=['POST'])
@interaction_bp.route('/pinteraction/<string:interaction_type>/<int:user_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def pinteraction_user_route(interaction_type, user_id=None):
    """Handle PInteractions with resource requirements"""
    try:
        # Validate interaction type
        valid_interactions = ['like', 'boost', 'comment', 'share', 'download']
        if interaction_type not in valid_interactions:
            return jsonify({'error': 'Invalid interaction type'}), 400
            
        # Get target user if provided
        target_user = None
        if user_id:
            target_user = User.query.get(user_id)
            if not target_user or target_user.is_deleted:
                return jsonify({'error': 'User not found'}), 404
                
        # Process interaction based on type
        if interaction_type == 'like':
            return handle_like_interaction(target_user)
        elif interaction_type == 'boost':
            return handle_boost_interaction(target_user)
        elif interaction_type == 'comment':
            return handle_comment_interaction(target_user, data.get('comment'))
        elif interaction_type == 'share':
            return handle_share_interaction(target_user)
        elif interaction_type == 'download':
            return handle_download_interaction(target_user)
            
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to process {interaction_type} interaction'}), 500


# Helper functions for different interaction types
def handle_like_interaction(target_user):
    """Handle like interaction"""
    # Like interaction logic would continue here
    return jsonify({'success': True, 'message': 'Like processed'})


def handle_boost_interaction(target_user):
    """Handle boost interaction"""
    # Boost interaction logic would continue here
    return jsonify({'success': True, 'message': 'Boost processed'})


def handle_comment_interaction(target_user, comment):
    """Handle comment interaction"""
    if not comment:
        return jsonify({'error': 'Comment text is required'}), 400
        
    # Comment interaction logic would continue here
    return jsonify({'success': True, 'message': 'Comment processed'})


def handle_share_interaction(target_user):
    """Handle share interaction"""
    # Share interaction logic would continue here
    return jsonify({'success': True, 'message': 'Share processed'})


def handle_download_interaction(target_user):
    """Handle download interaction"""
    # Download interaction logic would continue here
    return jsonify({'success': True, 'message': 'Download processed'})
