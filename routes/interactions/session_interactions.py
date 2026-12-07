"""
Session Interactions (SIA) Routes
Extracted from app.py for better organization and maintainability.

These routes handle live session interactions like love, boost, tip with blockchain integration.
"""

from flask import Blueprint, request, jsonify, session
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime
import logging

from decimal import Decimal

# Import database models and utilities
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

# Import from current directory structure
try:
    from models import User, LiveSession, LiveSessionViewerResource
    from utils.decorators import api_login_required
    from utils.logging import log_track_event
    from musicchain.adapters.ecvm_commit import build_edge, compute_transition
    from musicchain.adapters.tia_rewards import persist_ecvm_edge_transition
    from musicchain.graph.economic_graph_models import EconomicMode, EdgeType
    # These will be available when the routes are loaded in app.py context
    db = None
    safe_commit = None
except ImportError:
    # Fallback for testing
    User = None
    LiveSession = None
    LiveSessionViewerResource = None
    
    # Create mock decorators for testing
    def api_login_required(f):
        return f
    
    def login_required(f):
        return f
    
    log_track_event = lambda *args, **kwargs: None
    db = None
    safe_commit = lambda session: None

    build_edge = None
    compute_transition = None
    persist_ecvm_edge_transition = None
    EconomicMode = None
    EdgeType = None

from routes.helpers.guardian_guard import register_guardian_write_guard

# Create blueprint
session_interactions_bp = Blueprint('session_interactions', __name__)
register_guardian_write_guard(session_interactions_bp, "social", label="Session interaction")

logger = logging.getLogger(__name__)


@session_interactions_bp.route("/<int:session_id>/interactions", methods=["POST"])
@login_required
def api_live_session_interaction(session_id):
    """Process viewer interactions in live sessions."""
    try:
        live_session_obj = db.session.get(LiveSession, session_id)
        if not live_session_obj:
            return jsonify({'error': 'Session not found'}), 404
        
        # Get interaction data
        interaction_data = request.json
        interaction_type = interaction_data.get('interaction_type')
        multiplier = interaction_data.get('multiplier', 'x1')  # Default to x1
        
        if not interaction_type:
            return jsonify({'error': 'Interaction type is required'}), 400
        
        # Validate multiplier
        valid_multipliers = ['x1', 'x3', 'x5', 'x8', 'x13']
        if multiplier not in valid_multipliers:
            return jsonify({'error': f'Invalid multiplier. Must be one of: {valid_multipliers}'}), 400
        
        # Validate interaction type
        valid_interactions = ['love', 'boost', 'tip']
        if interaction_type not in valid_interactions:
            return jsonify({'error': 'Invalid interaction type'}), 400
        
        # Process interaction based on type with multiplier
        if interaction_type == 'love':
            return handle_session_love(live_session_obj, multiplier)
        elif interaction_type == 'boost':
            return handle_session_boost(live_session_obj, multiplier)
        elif interaction_type == 'tip':
            return handle_session_tip(live_session_obj, multiplier)
        
    except Exception as e:
        logger.error(f"Error processing session interaction: {str(e)}")
        return jsonify({'error': 'Failed to process interaction'}), 500


def _emit_sia_notifications(live_session, kind: str, multiplier: str, detail: str = "") -> None:
    try:
        from routes.helpers.play_notifications import notify_session_interaction
        if notify_session_interaction(
            sender=current_user,
            live_session=live_session,
            interaction_type=kind,
            multiplier=multiplier,
            custom_message=detail,
        ):
            safe_commit(db.session)
    except Exception:
        logger.debug("SIA notification skipped kind=%s", kind, exc_info=True)


def handle_session_love(live_session, multiplier='x1'):
    """Handle love interaction in live session with multiplier support."""
    try:
        # Get multiplier value
        multiplier_values = {'x1': 1, 'x3': 3, 'x5': 5, 'x8': 8, 'x13': 13}
        mult = multiplier_values.get(multiplier, 1)

        creator = live_session.user
        if not creator:
            return jsonify({'error': 'Session creator not found'}), 404

        if not (build_edge and compute_transition and EdgeType and EconomicMode):
            return jsonify({'error': 'Economic VM not available'}), 500

        edge = build_edge(
            source_user_id=current_user.id,
            target_user_id=creator.id,
            edge_type=EdgeType.LOVE,
            category="sia_interactions",
            mode=EconomicMode.TRIAD,
            count=mult,
            context={"session_id": live_session.id, "multiplier": multiplier},
        )

        rewards, edge_dict, transition_dict = compute_transition(listener=current_user, creator=creator, edge=edge)

        def _bal_field(obj, token: str) -> str:
            candidate = f"{token}_balance"
            if hasattr(obj, candidate):
                return candidate
            return token

        # Preview checks (prevent negative results)
        listener_delta = rewards["listener"]
        for token in ["fuel", "gas", "mccc"]:
            field = _bal_field(current_user, token)
            delta = listener_delta.get(token, Decimal("0"))
            bal = Decimal(str(getattr(current_user, field, 0) or 0))
            if bal + delta < Decimal("0"):
                return jsonify({'error': f'Insufficient {token}'}), 400

        # Apply deltas
        for token in ["fuel", "gas", "mccc"]:
            listener_field = _bal_field(current_user, token)
            creator_field = _bal_field(creator, token)
            setattr(
                current_user,
                listener_field,
                Decimal(str(getattr(current_user, listener_field, 0) or 0)) + rewards["listener"].get(token, Decimal("0")),
            )
            setattr(
                creator,
                creator_field,
                Decimal(str(getattr(creator, creator_field, 0) or 0)) + rewards["creator"].get(token, Decimal("0")),
            )
        
        # Update session metrics
        live_session.interaction_count += 1

        # Persist artifacts (best effort)
        if persist_ecvm_edge_transition:
            try:
                persist_ecvm_edge_transition(db.session, edge=edge_dict, transition=transition_dict, edge_hash=None)
            except Exception:
                pass
        
        safe_commit(db.session)
        _emit_sia_notifications(live_session, "love", multiplier)
        
        # Log interaction with multiplier
        fuel_cost = float(-rewards["listener"].get("fuel", Decimal("0")))
        gas_cost = float(-rewards["listener"].get("gas", Decimal("0")))
        mccc_cost = float(-rewards["listener"].get("mccc", Decimal("0")))
        creator_reward = {
            "fuel": float(rewards["creator"].get("fuel", Decimal("0"))),
            "gas": float(rewards["creator"].get("gas", Decimal("0"))),
            "mccc": float(rewards["creator"].get("mccc", Decimal("0"))),
        }
        log_track_event("sia.interaction", 
                       interaction_type="love", 
                       from_user_id=current_user.id, 
                       session_id=live_session.id,
                       multiplier=multiplier,
                       fuel_cost=fuel_cost,
                       gas_cost=gas_cost,
                       mccc_cost=mccc_cost,
                       creator_reward=creator_reward)
        
        return jsonify({
            'success': True,
            'message': f'Love sent successfully with {multiplier} multiplier!',
            'session_metrics': {
                'interaction_count': live_session.interaction_count
            },
            'new_balances': {
                'fuel': float(getattr(current_user, _bal_field(current_user, 'fuel'))),
                'gas': float(getattr(current_user, _bal_field(current_user, 'gas'))),
                'mccc': float(getattr(current_user, _bal_field(current_user, 'mccc')))
            },
            'multiplier_used': multiplier,
            'resource_costs': {
                'fuel': float(-rewards['listener'].get('fuel', Decimal('0'))),
                'gas': float(-rewards['listener'].get('gas', Decimal('0'))),
                'mccc': float(-rewards['listener'].get('mccc', Decimal('0')))
            },
            'creator_rewards': {
                'fuel': float(rewards['creator'].get('fuel', Decimal('0'))),
                'gas': float(rewards['creator'].get('gas', Decimal('0'))),
                'mccc': float(rewards['creator'].get('mccc', Decimal('0')))
            }
        })
        
    except Exception as e:
        logger.error(f"Error processing session love: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to send love'}), 500


def handle_session_boost(live_session, multiplier='x1'):
    """Handle boost interaction in live session with multiplier support."""
    try:
        multiplier_values = {'x1': 1, 'x3': 3, 'x5': 5, 'x8': 8, 'x13': 13}
        mult = multiplier_values.get(multiplier, 1)

        creator = live_session.user
        if not creator:
            return jsonify({'error': 'Session creator not found'}), 404

        if not (build_edge and compute_transition and EdgeType and EconomicMode):
            return jsonify({'error': 'Economic VM not available'}), 500

        edge = build_edge(
            source_user_id=current_user.id,
            target_user_id=creator.id,
            edge_type=EdgeType.BOOST,
            category="sia_interactions",
            mode=EconomicMode.TRIAD,
            count=mult,
            context={"session_id": live_session.id, "multiplier": multiplier},
        )

        rewards, edge_dict, transition_dict = compute_transition(listener=current_user, creator=creator, edge=edge)

        def _bal_field(obj, token: str) -> str:
            candidate = f"{token}_balance"
            if hasattr(obj, candidate):
                return candidate
            return token

        listener_delta = rewards["listener"]
        for token in ["fuel", "gas", "mccc"]:
            field = _bal_field(current_user, token)
            delta = listener_delta.get(token, Decimal("0"))
            bal = Decimal(str(getattr(current_user, field, 0) or 0))
            if bal + delta < Decimal("0"):
                return jsonify({'error': f'Insufficient {token}'}), 400

        for token in ["fuel", "gas", "mccc"]:
            listener_field = _bal_field(current_user, token)
            creator_field = _bal_field(creator, token)
            setattr(
                current_user,
                listener_field,
                Decimal(str(getattr(current_user, listener_field, 0) or 0)) + rewards["listener"].get(token, Decimal("0")),
            )
            setattr(
                creator,
                creator_field,
                Decimal(str(getattr(creator, creator_field, 0) or 0)) + rewards["creator"].get(token, Decimal("0")),
            )
        
        # Update session metrics
        live_session.interaction_count += 1
        live_session.boost_count = (live_session.boost_count or 0) + 1

        if persist_ecvm_edge_transition:
            try:
                persist_ecvm_edge_transition(db.session, edge=edge_dict, transition=transition_dict, edge_hash=None)
            except Exception:
                pass
        
        safe_commit(db.session)
        _emit_sia_notifications(live_session, "boost", multiplier)
        
        # Log interaction with multiplier
        fuel_cost = float(-rewards["listener"].get("fuel", Decimal("0")))
        gas_cost = float(-rewards["listener"].get("gas", Decimal("0")))
        mccc_cost = float(-rewards["listener"].get("mccc", Decimal("0")))
        creator_reward = {
            "fuel": float(rewards["creator"].get("fuel", Decimal("0"))),
            "gas": float(rewards["creator"].get("gas", Decimal("0"))),
            "mccc": float(rewards["creator"].get("mccc", Decimal("0"))),
        }
        log_track_event("sia.interaction", 
                       interaction_type="boost", 
                       from_user_id=current_user.id, 
                       session_id=live_session.id,
                       multiplier=multiplier,
                       fuel_cost=fuel_cost,
                       gas_cost=gas_cost,
                       mccc_cost=mccc_cost,
                       creator_reward=creator_reward)
        
        return jsonify({
            'success': True,
            'message': f'Boost sent successfully with {multiplier} multiplier!',
            'session_metrics': {
                'interaction_count': live_session.interaction_count,
                'boost_count': live_session.boost_count
            },
            'new_balances': {
                'fuel': float(current_user.fuel),
                'gas': float(current_user.gas),
                'mccc': float(current_user.mccc)
            },
            'multiplier_used': multiplier,
            'resource_costs': {
                'fuel': fuel_cost,
                'gas': gas_cost,
                'mccc': mccc_cost
            },
            'creator_rewards': {
                'fuel': creator_reward,
                'gas': creator_reward,
                'mccc': creator_reward
            }
        })
        
    except Exception as e:
        logger.error(f"Error processing session boost: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to send boost'}), 500


def handle_session_tip(live_session, multiplier='x1'):
    """Handle tip interaction in live session with multiplier support."""
    try:
        # Get tip amount
        base_tip_amount = request.json.get('amount', 0)
        if base_tip_amount <= 0:
            return jsonify({'error': 'Invalid tip amount'}), 400
        
        # Get multiplier value
        multiplier_values = {'x1': 1, 'x3': 3, 'x5': 5, 'x8': 8, 'x13': 13}
        mult = multiplier_values.get(multiplier, 1)
        
        # Apply multiplier to tip amount
        tip_amount = base_tip_amount * mult

        creator = live_session.user
        if not creator:
            return jsonify({'error': 'Session creator not found'}), 404

        if not (build_edge and compute_transition and EdgeType and EconomicMode):
            return jsonify({'error': 'Economic VM not available'}), 500

        edge = build_edge(
            source_user_id=current_user.id,
            target_user_id=creator.id,
            edge_type=EdgeType.TIP,
            category="sia_interactions",
            mode=EconomicMode.TRIAD,
            count=mult,
            context={"session_id": live_session.id, "multiplier": multiplier, "tip_itc": base_tip_amount},
        )

        rewards, edge_dict, transition_dict = compute_transition(listener=current_user, creator=creator, edge=edge)

        # Preview check: viewer must be able to pay ITC
        itc_delta = rewards["listener"].get("itc", Decimal("0"))
        viewer_itc = Decimal(str(getattr(current_user, "itc_coins", 0) or 0))
        if viewer_itc + itc_delta < Decimal("0"):
            return jsonify({'error': f'Insufficient ITC coins. Need {tip_amount}, have {current_user.itc_coins}'}), 400

        # Apply ITC deltas
        current_user.itc_coins = float(viewer_itc + itc_delta)
        creator_itc = Decimal(str(getattr(creator, "itc_coins", 0) or 0))
        creator.itc_coins = float(creator_itc + rewards["creator"].get("itc", Decimal("0")))
        
        # Update session metrics
        live_session.interaction_count += 1
        live_session.tip_total = (live_session.tip_total or 0) + tip_amount

        if persist_ecvm_edge_transition:
            try:
                persist_ecvm_edge_transition(db.session, edge=edge_dict, transition=transition_dict, edge_hash=None)
            except Exception:
                pass
        
        safe_commit(db.session)
        _emit_sia_notifications(live_session, "tip", multiplier, detail=f"Tip: {tip_amount} ITC")

        # Log interaction with multiplier
        log_track_event("sia.interaction", 
                       interaction_type="tip", 
                       from_user_id=current_user.id, 
                       session_id=live_session.id,
                       amount=tip_amount,
                       base_amount=base_tip_amount,
                       multiplier=multiplier)
        
        return jsonify({
            'success': True,
            'message': f'Tip of {tip_amount} ITC sent successfully with {multiplier} multiplier!',
            'session_metrics': {
                'interaction_count': live_session.interaction_count,
                'tip_total': live_session.tip_total
            },
            'new_balances': {
                'itc_coins': current_user.itc_coins
            },
            'multiplier_used': multiplier,
            'tip_details': {
                'base_amount': base_tip_amount,
                'final_amount': tip_amount,
                'multiplier_applied': mult
            }
        })
        
    except Exception as e:
        logger.error(f"Error processing session tip: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to send tip'}), 500


@session_interactions_bp.route("/<int:session_id>/interact", methods=["POST"])
@api_login_required
def api_live_session_interact(session_id):
    """Process viewer interactions (love, boost, tip) with blockchain integration."""
    try:
        live_session_obj = db.session.get(LiveSession, session_id)
        if not live_session_obj:
            return jsonify({'error': 'Session not found'}), 404
        
        # Get interaction data
        interaction_data = request.json
        interaction_type = interaction_data.get('interaction_type')
        multiplier = interaction_data.get('multiplier', 'x1')  # Default to x1
        
        if not interaction_type:
            return jsonify({'error': 'Interaction type is required'}), 400
        
        # Validate multiplier
        valid_multipliers = ['x1', 'x3', 'x5', 'x8', 'x13']
        if multiplier not in valid_multipliers:
            return jsonify({'error': f'Invalid multiplier. Must be one of: {valid_multipliers}'}), 400
        
        # Validate interaction type
        valid_interactions = ['love', 'boost', 'tip']
        if interaction_type not in valid_interactions:
            return jsonify({'error': 'Invalid interaction type'}), 400
        
        # Create viewer resource record
        viewer_resource = LiveSessionViewerResource(
            session_id=session_id,
            user_id=current_user.id,
            interaction_type=interaction_type,
            timestamp=datetime.utcnow(),
            resource_amount=interaction_data.get('amount', 1),
            multiplier=multiplier
        )
        
        db.session.add(viewer_resource)
        
        # Process the interaction with multiplier
        if interaction_type == 'love':
            result = handle_session_love(live_session, multiplier)
        elif interaction_type == 'boost':
            result = handle_session_boost(live_session, multiplier)
        elif interaction_type == 'tip':
            result = handle_session_tip(live_session, multiplier)
        
        # Add blockchain integration info
        if result.status_code == 200:
            result_json = result.get_json()
            result_json['blockchain'] = {
                'transaction_id': f"tx_{session_id}_{current_user.id}_{datetime.utcnow().timestamp()}",
                'block_height': live_session.interaction_count,
                'confirmed': True
            }
            return jsonify(result_json)
        
        return result
        
    except Exception as e:
        logger.error(f"Error processing blockchain session interaction: {str(e)}")
        return jsonify({'error': 'Failed to process interaction'}), 500


def register_session_interaction_routes(app):
    """Register session interaction routes with the Flask app."""
    app.register_blueprint(session_interactions_bp, url_prefix='/api/live-sessions')
