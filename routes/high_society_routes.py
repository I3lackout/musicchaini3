"""
MusicChain High Society Dashboard Routes

API endpoints for the Economic Cognition System dashboard
Provides real-time data for the 5-panel governance interface
"""

from flask import Blueprint, jsonify, request
from datetime import datetime, timezone, timedelta

from extensions import db
from protocol_compliance import (
    integer_arithmetic, unicode_normalizer, canonical_cbor, blake3_hasher,
    conservation_enforcer, DeterministicError
)
from chunk_attribution_models import (
    ChunkUser, IX3Event, IX3Block, Chunk, ChunkAttribution, GovernanceSnapshot,
    update_user_uis_cache, create_governance_snapshot
)
from economic_flow_engine import economic_engine
from blockchain_models import User as MusicChainUser

high_society_bp = Blueprint('high_society', __name__, url_prefix='/api/high-society')


@high_society_bp.route('/dashboard', methods=['GET'])
def get_dashboard_data():
    """Get comprehensive dashboard data for user and system state"""
    try:
        user_id = request.args.get('user_id', type=int)
        
        # Get user data
        if user_id:
            user_data = get_user_dashboard_data(user_id)
        else:
            user_data = get_system_overview_data()
        
        # Get system-wide data
        system_data = get_system_dashboard_data()
        
        # Normalize timestamp data
        timestamp_data = {
            'user': user_data,
            'system': system_data,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        # Use canonical CBOR for serialization
        normalize_result = unicode_normalizer.normalize_data_structure(timestamp_data)
        if not normalize_result.success:
            return jsonify({'error': 'Data normalization failed'}), 500
        
        return jsonify(normalize_result.data)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@high_society_bp.route('/simulate', methods=['POST'])
def run_governance_simulation():
    """Run governance simulation based on user parameters"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        influence_change = Decimal(str(data.get('influenceChange', 0)))
        itc_supply_change = Decimal(str(data.get('itcSupplyChange', 0)))
        chunk_density_shift = Decimal(str(data.get('chunkDensityShift', 0)))
        
        # Get current system state
        system_state = get_system_simulation_state()
        
        # Apply changes to system state
        modified_state = apply_simulation_changes(
            system_state, influence_change, itc_supply_change, chunk_density_shift
        )
        
        # Run simulation
        simulation_results = economic_engine.simulate_governance_impact(
            str(user_id) if user_id else 'system',
            influence_change,
            modified_state
        )
        
        return jsonify({
            'simulation': simulation_results,
            'parameters': data,
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@high_society_bp.route('/chunks', methods=['GET'])
def get_chunks_data():
    """Get recent chunks and their attributions"""
    try:
        limit = request.args.get('limit', 10, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        chunks = Chunk.query.order_by(Chunk.created_at.desc()).offset(offset).limit(limit).all()
        
        chunks_data = []
        for chunk in chunks:
            chunk_data = {
                'id': chunk.id,
                'epoch_id': chunk.chunk_epoch_id,
                'total_itc_at_snapshot': float(chunk.total_itc_at_snapshot),
                'total_ix3_value': float(chunk.total_ix3_value),
                'system_density_factor': float(chunk.chunk_density_factor),
                'activation_window_start': chunk.activation_window_start.isoformat(),
                'activation_window_end': chunk.activation_window_end.isoformat(),
                'created_at': chunk.created_at.isoformat(),
                'finalized_at': chunk.finalized_at.isoformat() if chunk.finalized_at else None,
                'attributions_count': chunk.attributions.count(),
                'events_count': chunk.events.count()
            }
            chunks_data.append(chunk_data)
        
        return jsonify({
            'chunks': chunks_data,
            'total': Chunk.query.count(),
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@high_society_bp.route('/user/<int:user_id>/attributions', methods=['GET'])
def get_user_attributions(user_id):
    """Get user's chunk attributions across all time"""
    try:
        attributions = ChunkAttribution.query.filter_by(user_id=user_id).order_by(
            ChunkAttribution.created_at.desc()
        ).all()
        
        attributions_data = []
        for attr in attributions:
            attr_data = {
                'id': attr.id,
                'chunk_id': attr.chunk_id,
                'role': attr.role,
                'contribution_score': float(attr.contribution_score),
                'share_percent': float(attr.share_percent),
                'itc_attributed': float(attr.itc_attributed),
                'events_count': attr.events_count,
                'activist_score': float(attr.activist_score),
                'creator_score': float(attr.creator_score),
                'chain_score': float(attr.chain_score),
                'created_at': attr.created_at.isoformat(),
                'chunk_epoch': attr.chunk.chunk_epoch_id if attr.chunk else None
            }
            attributions_data.append(attr_data)
        
        return jsonify({
            'attributions': attributions_data,
            'total': len(attributions_data),
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@high_society_bp.route('/system/metrics', methods=['GET'])
def get_system_metrics():
    """Get current system-wide economic metrics"""
    try:
        # Get current system state
        total_users = ChunkUser.query.count()
        total_itc = db.session.query(db.func.sum(ChunkUser.itc_balance)).scalar() or 0
        total_chunks = Chunk.query.count()
        
        # Get latest chunk for density factor
        latest_chunk = Chunk.query.order_by(Chunk.created_at.desc()).first()
        sdf = float(latest_chunk.chunk_density_factor) if latest_chunk else 1.0
        
        # Calculate UIS statistics
        uis_scores = [float(u.uis_score_cached or 0) for u in ChunkUser.query.all()]
        avg_uis = sum(uis_scores) / len(uis_scores) if uis_scores else 0
        
        # Get attribution totals
        activist_total = db.session.query(db.func.sum(ChunkAttribution.activist_score)).scalar() or 0
        creator_total = db.session.query(db.func.sum(ChunkAttribution.creator_score)).scalar() or 0
        chain_total = db.session.query(db.func.sum(ChunkAttribution.chain_score)).scalar() or 0
        
        metrics = {
            'total_users': total_users,
            'total_itc_circulating': float(total_itc),
            'total_chunks': total_chunks,
            'system_density_factor': sdf,
            'average_uis_score': avg_uis,
            'total_activist_attributions': float(activist_total),
            'total_creator_attributions': float(creator_total),
            'total_chain_attributions': float(chain_total),
            'latest_chunk_epoch': latest_chunk.chunk_epoch_id if latest_chunk else None,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        return jsonify(metrics)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@high_society_bp.route('/chunks/create', methods=['POST'])
def create_new_chunk():
    """Create a new chunk from recent unprocessed events"""
    try:
        data = request.get_json()
        start_time_str = data.get('start_time')
        end_time_str = data.get('end_time')
        
        if start_time_str and end_time_str:
            start_time = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))
            end_time = datetime.fromisoformat(end_time_str.replace('Z', '+00:00'))
        else:
            # Create default 24-hour window
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(hours=24)
        
        # Get unprocessed events in window
        events = IX3Event.query.filter(
            IX3Event.timestamp >= start_time,
            IX3Event.timestamp < end_time,
            IX3Event.processed == False
        ).all()
        
        if not events:
            return jsonify({'error': 'No unprocessed events found in window'}), 400
        
        # Create chunk
        from chunk_attribution_models import create_chunk_from_window
        chunk = create_chunk_from_window(start_time, end_time)
        
        # Mark events as processed
        for event in events:
            event.processed = True
            event.chunk_id = chunk.id
        
        # Calculate attributions for the chunk
        attributions_data = calculate_chunk_attributions(chunk, events)
        
        # Create governance snapshot
        snapshot = create_governance_snapshot(chunk.id)
        if snapshot:
            db.session.add(snapshot)
        
        db.session.add(chunk)
        db.session.commit()
        
        return jsonify({
            'chunk': {
                'id': chunk.id,
                'epoch_id': chunk.chunk_epoch_id,
                'total_ix3_value': float(chunk.total_ix3_value),
                'system_density_factor': float(chunk.chunk_density_factor),
                'events_processed': len(events),
                'attributions_created': len(attributions_data)
            },
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# Helper functions

def get_user_dashboard_data(user_id):
    """Get comprehensive user data for dashboard"""
    # Get or create chunk user profile
    chunk_user = ChunkUser.query.filter_by(user_id=user_id).first()
    if not chunk_user:
        # Create from MusicChain user
        mc_user = MusicChainUser.query.get(user_id)
        if mc_user:
            chunk_user = ChunkUser(
                user_id=user_id,
                username=mc_user.username,
                itc_balance=mc_user.itc_balance or 0
            )
            db.session.add(chunk_user)
            db.session.commit()
        else:
            return None
    
    # Update UIS cache
    update_user_uis_cache(user_id)
    
    # Get recent attributions
    recent_attributions = ChunkAttribution.query.filter_by(user_id=user_id).order_by(
        ChunkAttribution.created_at.desc()
    ).limit(10).all()
    
    # Calculate UIS components
    uis_components = economic_engine.calculate_unified_influence_score({
        'off_chain_value': chunk_user.activist_dominance or 0,
        'bridge_contribution': chunk_user.creator_dominance or 0,
        'high_society_impact': chunk_user.chain_dominance or 0
    })
    
    return {
        'id': chunk_user.id,
        'user_id': chunk_user.user_id,
        'username': chunk_user.username,
        'itc_balance': float(chunk_user.itc_balance),
        'uis_score_cached': float(chunk_user.uis_score_cached),
        'uis_rank_percentile': chunk_user.uis_rank_percentile,
        'total_chunks_owned': float(chunk_user.total_chunks_owned),
        'itc_influence_efficiency': float(chunk_user.itc_influence_efficiency),
        'activist_dominance': chunk_user.activist_dominance,
        'creator_dominance': chunk_user.creator_dominance,
        'chain_dominance': chunk_user.chain_dominance,
        'uis_components': uis_components,
        'chunk_attributions': [
            {
                'role': attr.role,
                'contribution_score': float(attr.contribution_score),
                'share_percent': float(attr.share_percent),
                'created_at': attr.created_at.isoformat()
            } for attr in recent_attributions
        ]
    }


def get_system_overview_data():
    """Get system overview when no specific user is provided"""
    return {
        'message': 'System overview - specify user_id for detailed user data',
        'total_users': ChunkUser.query.count(),
        'active_chunks': Chunk.query.filter(Chunk.finalized_at != None).count()
    }


def get_system_dashboard_data():
    """Get system-wide dashboard data"""
    # System metrics
    total_users = ChunkUser.query.count()
    total_itc = db.session.query(db.func.sum(ChunkUser.itc_balance)).scalar() or 0
    total_chunks = Chunk.query.count()
    
    # Latest system state
    latest_chunk = Chunk.query.order_by(Chunk.created_at.desc()).first()
    latest_snapshot = GovernanceSnapshot.query.order_by(GovernanceSnapshot.timestamp.desc()).first()
    
    return {
        'total_users': total_users,
        'total_itc_circulating': float(total_itc),
        'total_chunks': total_chunks,
        'system_density_factor': float(latest_chunk.chunk_density_factor) if latest_chunk else 1.0,
        'latest_chunk_epoch': latest_chunk.chunk_epoch_id if latest_chunk else None,
        'governance_snapshot': {
            'avg_uis_score': float(latest_snapshot.avg_uis_score) if latest_snapshot else 0,
            'gini_coefficient': float(latest_snapshot.gini_coefficient) if latest_snapshot else 0,
            'total_active_users': latest_snapshot.total_active_users if latest_snapshot else 0
        } if latest_snapshot else None
    }


def get_system_simulation_state():
    """Get current system state for simulation"""
    return {
        'total_itc': float(db.session.query(db.func.sum(ChunkUser.itc_balance)).scalar() or 0),
        'total_chunks': Chunk.query.count(),
        'total_uis': float(db.session.query(db.func.sum(ChunkUser.uis_score_cached)).scalar() or 0),
        'total_users': ChunkUser.query.count(),
        'users_below_current': 0  # Would need more complex calculation
    }


def apply_simulation_changes(system_state, influence_change, itc_supply_change, chunk_density_shift):
    """Apply simulation parameter changes to system state"""
    modified_state = system_state.copy()
    
    # Apply ITC supply change
    if itc_supply_change != 0:
        modified_state['total_itc'] *= (1 + itc_supply_change / 100)
    
    # Apply chunk density shift
    if chunk_density_shift != 0:
        modified_state['total_chunks'] *= (1 + chunk_density_shift / 100)
    
    # Apply influence change
    if influence_change != 0:
        modified_state['total_uis'] *= (1 + influence_change / 100)
    
    return modified_state


def calculate_chunk_attributions(chunk, events):
    """Calculate and create attributions for a chunk"""
    # Group events by user
    user_events = {}
    for event in events:
        if event.user_id not in user_events:
            user_events[event.user_id] = []
        user_events[event.user_id].append(event)
    
    attributions = []
    
    for user_id, events_list in user_events.items():
        # Calculate user contributions by role
        activist_score = Decimal("0")
        creator_score = Decimal("0")
        chain_score = Decimal("0")
        
        for event in events_list:
            # Determine role based on event type
            if event.event_type in ['playtime', 'like', 'boost']:
                activist_score += Decimal(str(event.mc_cc))
            elif event.event_type in ['forge', 'bridge_conversion']:
                creator_score += Decimal(str(event.mc_cc))
            elif event.event_type in ['pinteraction', 'tinteraction']:
                chain_score += Decimal(str(event.mc_cc))
        
        # Create attribution for each role with non-zero score
        for role, score in [('activist', activist_score), ('creator', creator_score), ('chain', chain_score)]:
            if score > 0:
                attribution = ChunkAttribution(
                    chunk_id=chunk.id,
                    user_id=user_id,
                    role=role,
                    contribution_score=score,
                    activist_score=activist_score if role == 'activist' else Decimal("0"),
                    creator_score=creator_score if role == 'creator' else Decimal("0"),
                    chain_score=chain_score if role == 'chain' else Decimal("0"),
                    events_count=len(events_list)
                )
                
                # Calculate share percentage
                attribution.calculate_share_percent(chunk.total_ix3_value)
                
                db.session.add(attribution)
                attributions.append(attribution)
    
    return attributions
