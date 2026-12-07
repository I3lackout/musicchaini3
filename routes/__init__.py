"""
Main Routes Registry
Central registration point for all route blueprints in the MusicChain application.

This module provides a unified interface for registering all route blueprints
with the main Flask application, ensuring proper organization and maintainability.
"""

import logging
import os
import sys
from datetime import datetime
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

# Add the parent directory to Python path for imports
sys.path.append(os.path.dirname(__file__))

logger = logging.getLogger(__name__)


ROUTE_CLASS_CONSENSUS = "consensus"
ROUTE_CLASS_OBSERVATION = "observation"
ROUTE_CLASS_UX = "ux"
ROUTE_CLASS_TRANSPORT = "transport"


@dataclass(frozen=True)
class Capability:
    capability_id: str
    route_class: str
    deterministic: bool
    consensus_touching: bool
    authority: str
    ingress_schema: Optional[str] = None
    blueprint: Optional[str] = None


@dataclass(frozen=True)
class CapabilityDefinition:
    capability_id: str
    route_class: str
    deterministic: bool
    consensus_touching: bool
    authority: str
    ingress_schema: Optional[str] = None


@dataclass(frozen=True)
class CapabilityBinding:
    capability_id: str
    blueprint: str


@dataclass(frozen=True)
class CapabilityContract:
    capability_id: str
    input_schema: Optional[str]
    output_schema: Optional[str]
    state_transition: Optional[str]
    side_effects: str
    determinism: str


@dataclass(frozen=True)
class TransitionDefinition:
    transition_id: str
    transition_type: str
    operation: str
    deterministic: bool
    authority: str
    input_schema: Optional[str]
    output_schema: Optional[str]
    allowed_side_effects: str


@dataclass(frozen=True)
class TransitionInstance:
    transition_instance_id: str
    transition_id: str
    caused_by_capability: str
    execution_epoch: int
    canonical_input_hash: str
    canonical_output_hash: str
    authority: str
    commitment_hash: str
    status: str = "committed"  # committed, rejected, rolled_back, pending


_CAPABILITY_DEFINITIONS: Dict[str, CapabilityDefinition] = {
    "transport.track.like_async": CapabilityDefinition(
        capability_id="transport.track.like_async",
        route_class=ROUTE_CLASS_TRANSPORT,
        deterministic=False,
        consensus_touching=False,
        authority="python",
        ingress_schema="AsyncInteractionEnvelope",
    ),
    "transport.track.boost_async": CapabilityDefinition(
        capability_id="transport.track.boost_async",
        route_class=ROUTE_CLASS_TRANSPORT,
        deterministic=False,
        consensus_touching=False,
        authority="python",
        ingress_schema="AsyncInteractionEnvelope",
    ),
    "observation.async_event_status": CapabilityDefinition(
        capability_id="observation.async_event_status",
        route_class=ROUTE_CLASS_OBSERVATION,
        deterministic=False,
        consensus_touching=False,
        authority="python",
        ingress_schema=None,
    ),
    "observation.track_stats_realtime": CapabilityDefinition(
        capability_id="observation.track_stats_realtime",
        route_class=ROUTE_CLASS_OBSERVATION,
        deterministic=False,
        consensus_touching=False,
        authority="python",
        ingress_schema=None,
    ),
    "consensus.transaction": CapabilityDefinition(
        capability_id="consensus.transaction",
        route_class=ROUTE_CLASS_CONSENSUS,
        deterministic=True,
        consensus_touching=True,
        authority="rust",
        ingress_schema="CanonicalTxEnvelope",
    ),
}


# Transition instances are now stored persistently in database
# See: musicchain/models/transition_instance.py


_TRANSITION_DEFINITIONS: Dict[str, TransitionDefinition] = {
    "AppendCanonicalTransaction": TransitionDefinition(
        transition_id="AppendCanonicalTransaction",
        transition_type="CANONICAL_TX_APPEND",
        operation="append_canonical_tx",
        deterministic=True,
        authority="rust",
        input_schema="CanonicalTxEnvelope",
        output_schema="CanonicalTxReceipt",
        allowed_side_effects="db_commit,canonical_log",
    )
}


_CAPABILITY_CONTRACTS: Dict[str, CapabilityContract] = {
    "consensus.transaction": CapabilityContract(
        capability_id="consensus.transaction",
        input_schema="CanonicalTxEnvelope",
        output_schema="CanonicalTxReceipt",
        state_transition="AppendCanonicalTransaction",
        side_effects="db_commit,canonical_log",
        determinism="strict",
    )
}


_CAPABILITY_BINDINGS: Dict[str, CapabilityBinding] = {}


_CAPABILITIES: Dict[str, Capability] = {}


def register_capability(capability: Capability) -> None:
    if capability.capability_id in _CAPABILITIES:
        raise ValueError(f"Duplicate capability_id: {capability.capability_id}")
    _CAPABILITIES[capability.capability_id] = capability


def list_capabilities() -> List[Capability]:
    return [_CAPABILITIES[k] for k in sorted(_CAPABILITIES.keys())]


def list_capability_definitions() -> List[CapabilityDefinition]:
    return [_CAPABILITY_DEFINITIONS[k] for k in sorted(_CAPABILITY_DEFINITIONS.keys())]


def list_capability_bindings() -> List[CapabilityBinding]:
    return [_CAPABILITY_BINDINGS[k] for k in sorted(_CAPABILITY_BINDINGS.keys())]


def list_capability_contracts() -> List[CapabilityContract]:
    return [_CAPABILITY_CONTRACTS[k] for k in sorted(_CAPABILITY_CONTRACTS.keys())]


def list_transition_definitions() -> List[TransitionDefinition]:
    return [_TRANSITION_DEFINITIONS[k] for k in sorted(_TRANSITION_DEFINITIONS.keys())]


def record_transition_instance(instance: TransitionInstance) -> None:
    """Record transition instance to persistent database storage."""
    if instance.transition_id not in _TRANSITION_DEFINITIONS:
        raise ValueError(f"Unknown transition_id: {instance.transition_id}")
    
    from musicchain.models.transition_instance import TransitionInstanceModel
    from musicchain.core.transition_lifecycle import enforce_transition
    
    # Check if instance already exists
    existing = TransitionInstanceModel.find_by_id(instance.transition_instance_id)
    if existing:
        # Update existing instance
        existing.status = getattr(instance, 'status', instance.status)
        existing.canonical_output_hash = instance.canonical_output_hash
        existing.commitment_hash = instance.commitment_hash
        existing.updated_at = datetime.utcnow()
    else:
        # Create new instance
        db_instance = TransitionInstanceModel(
            transition_instance_id=instance.transition_instance_id,
            transition_id=instance.transition_id,
            caused_by_capability=instance.caused_by_capability,
            execution_epoch=instance.execution_epoch,
            authority=instance.authority,
            status=getattr(instance, 'status', 'committed'),
            canonical_input_hash=instance.canonical_input_hash,
            canonical_output_hash=instance.canonical_output_hash,
            commitment_hash=instance.commitment_hash,
            created_at=datetime.utcnow()
        )
        from blockchain_models import db
        db.session.add(db_instance)
    
    try:
        from blockchain_models import db
        db.session.commit()
    except Exception as e:
        from blockchain_models import db
        db.session.rollback()
        raise ValueError(f"Failed to record transition instance: {str(e)}")


def list_transition_instances(limit: int = 100) -> List[TransitionInstance]:
    """List transition instances from persistent database storage."""
    from musicchain.models.transition_instance import TransitionInstanceModel
    
    if limit <= 0:
        return []
    
    # Get recent instances from database
    db_instances = TransitionInstanceModel.find_recent(limit=limit)
    
    # Convert to TransitionInstance dataclass format
    instances = []
    for db_instance in db_instances:
        instance = TransitionInstance(
            transition_instance_id=db_instance.transition_instance_id,
            transition_id=db_instance.transition_id,
            caused_by_capability=db_instance.caused_by_capability,
            execution_epoch=db_instance.execution_epoch,
            canonical_input_hash=db_instance.canonical_input_hash,
            canonical_output_hash=db_instance.canonical_output_hash,
            authority=db_instance.authority,
            commitment_hash=db_instance.commitment_hash,
            status=db_instance.status
        )
        instances.append(instance)
    
    return instances


def _bind_and_register_capabilities(blueprint_name: str, capability_ids: List[str]) -> None:
    missing = [cap_id for cap_id in capability_ids if cap_id not in _CAPABILITY_DEFINITIONS]
    if missing:
        raise ValueError(f"Unknown capability_id(s): {missing}")
    for cap_id in capability_ids:
        if cap_id in _CAPABILITY_BINDINGS:
            continue
        _CAPABILITY_BINDINGS[cap_id] = CapabilityBinding(capability_id=cap_id, blueprint=blueprint_name)

    for cap_id in capability_ids:
        contract = _CAPABILITY_CONTRACTS.get(cap_id)
        if contract and contract.state_transition:
            if contract.state_transition not in _TRANSITION_DEFINITIONS:
                raise ValueError(
                    f"CapabilityContract references unknown transition_id: {contract.state_transition} (capability_id={cap_id})"
                )
    for cap_id in capability_ids:
        if cap_id in _CAPABILITIES:
            continue
        d = _CAPABILITY_DEFINITIONS[cap_id]
        b = _CAPABILITY_BINDINGS[cap_id]
        register_capability(
            Capability(
                capability_id=d.capability_id,
                route_class=d.route_class,
                deterministic=d.deterministic,
                consensus_touching=d.consensus_touching,
                authority=d.authority,
                ingress_schema=d.ingress_schema,
                blueprint=b.blueprint,
            )
        )


def _strict_consensus_required() -> bool:
    return os.getenv("MUSICCHAIN_STRICT_CONSENSUS", "0") == "1"


def _register_blueprint_if_missing(app, blueprint, url_prefix=None) -> bool:
    try:
        if blueprint.name in app.blueprints:
            return True
        if url_prefix is not None:
            app.register_blueprint(blueprint, url_prefix=url_prefix)
        else:
            app.register_blueprint(blueprint)
        return True
    except Exception as e:
        logger.error(f"Failed to register blueprint {getattr(blueprint, 'name', '<unknown>')}: {str(e)}")
        return False


def register_all_routes(app):
    """
    Register all route blueprints with the Flask app.
    
    Args:
        app: Flask application instance
        
    Returns:
        bool: True if registration successful, False otherwise
    """
    try:
        from .interactions import register_all_interaction_routes, validate_interaction_routes
        from .playtime import register_all_playtime_routes, validate_playtime_routes
        from .scoreboard import register_scoreboard_routes
        from .cash import register_cash_claim_routes
        from .trading import register_trading_routes
        from .trackblockchain import register_all_trackblockchain_routes
        from .advertising import register_advertising_routes
        from .utility import register_utility_routes
        from .seo import register_seo_routes

        # Register interaction routes
        register_all_interaction_routes(app)

        # Advertising HTML/API pages — register after interactions so ad_interactions
        # owns /advertising/record, /rate, /ratings (advertising_routes must not stub them).
        register_advertising_routes(app)

        try:
            from .interactions.track_interactions_async import track_interactions_async_bp
            if not _register_blueprint_if_missing(app, track_interactions_async_bp, url_prefix="/async"):
                return False
            _bind_and_register_capabilities(
                blueprint_name=track_interactions_async_bp.name,
                capability_ids=[
                    "transport.track.like_async",
                    "transport.track.boost_async",
                    "observation.async_event_status",
                    "observation.track_stats_realtime",
                ],
            )
        except Exception as e:
            if _strict_consensus_required():
                logger.critical(f"Consensus track interactions async unavailable: {str(e)}")
                raise SystemExit(1)
            logger.warning(f"Track interactions async blueprint not available: {str(e)}")
        
        # Register playtime routes
        register_all_playtime_routes(app)
        
        # Register scoreboard routes
        register_scoreboard_routes(app)
        
        # Register cash claim routes
        register_cash_claim_routes(app)
        
        # Register shop routes (isolated — must not block terminal/live-313/etc.)
        try:
            from .shop import register_shop_routes

            register_shop_routes(app)
        except Exception as e:
            logger.warning(f"Shop routes not available: {e}")

        # Register membership routes (isolated — must not block advertising/trading/etc.)
        try:
            from .membership import register_membership_routes
            register_membership_routes(app)
        except Exception as e:
            logger.warning(f"Membership routes not available: {e}")
        
        # Register trading routes
        register_trading_routes(app)
        
        # Register trackblockchain routes
        register_all_trackblockchain_routes(app)

        # Register userchain routes (third chain)
        try:
            from .userchain import register_all_userchain_routes
            register_all_userchain_routes(app)
        except Exception as e:
            logger.warning(f"User-Chain routes not available: {e}")

        try:
            from .terminal import register_all_terminal_routes
            register_all_terminal_routes(app)
        except Exception as e:
            logger.warning(f"Terminal routes not available: {e}")

        try:
            from .identity import register_identity_routes
            register_identity_routes(app)
        except Exception as e:
            logger.warning(f"Identity chain routes not available: {e}")
        
        # Register utility routes
        register_utility_routes(app)
        
        try:
            from routes.app.mobile_app_routes import register_mobile_app_routes
            register_mobile_app_routes(app)
        except Exception as e:
            logger.error(f"Mobile app gateway routes not available: {e}")
        
        # Register SEO routes
        register_seo_routes(app)

        try:
            from .live.live_session_api import register_live_session_api_routes
            register_live_session_api_routes(app)
        except Exception as e:
            logger.warning(f"Live session API routes not available: {e}")

        try:
            from .proof_explorer.proof_explorer_routes import proof_explorer_bp
            if not _register_blueprint_if_missing(app, proof_explorer_bp):
                return False
            logger.info("Proof Explorer blueprint registered at /proof-explorer")
        except Exception as e:
            logger.warning(f"Proof Explorer blueprint not available: {str(e)}")

        try:
            from .blockchain.blockchain_processor import blockchain_bp as protocol_blockchain_bp
            if not _register_blueprint_if_missing(app, protocol_blockchain_bp):
                return False
            _bind_and_register_capabilities(
                blueprint_name=protocol_blockchain_bp.name,
                capability_ids=[
                    "consensus.transaction",
                    "track.upload",
                    "interaction.claim",
                    "user.ban",
                    "user.balance_adjust",
                ],
            )
        except Exception as e:
            if _strict_consensus_required():
                logger.critical(f"Consensus blockchain processor unavailable: {str(e)}")
                raise SystemExit(1)
            logger.warning(f"Blockchain processor blueprint not available: {str(e)}")

        try:
            from .blockchain.economic_history_routes import economic_history_bp
            if not _register_blueprint_if_missing(app, economic_history_bp):
                return False
            logger.info("Economic history / inclusion-proof routes registered")
        except Exception as e:
            logger.warning(f"Economic history blueprint not available: {e}")
        
        try:
            from .api.api_routes import api_bp
            if not _register_blueprint_if_missing(app, api_bp):
                return False
            logger.info("API blueprint registered at /api")
        except Exception as e:
            logger.warning(f"API blueprint not available: {e}")

        # Validate all registered routes
        is_valid, errors = validate_interaction_routes()
        if not is_valid:
            logger.error(f"Route validation failed: {errors}")
            return False
        
        # Validate playtime routes
        is_valid_playtime, errors_playtime = validate_playtime_routes()
        if not is_valid_playtime:
            logger.error(f"Playtime route validation failed: {errors_playtime}")
            return False
        
        logger.info("✅ All routes registered successfully")
        return True
        
    except Exception as e:
        logger.error(f"Failed to register routes: {str(e)}")
        return False


def get_route_registry_info():
    """
    Get information about all registered route groups.
    
    Returns:
        dict: Dictionary containing route registry information
    """
    from .interactions import get_interaction_route_info
    from .playtime import get_playtime_route_info
    from .trackblockchain import get_trackblockchain_route_info
    from .userchain import get_userchain_route_info
    
    return {
        'interaction_routes': get_interaction_route_info(),
        'playtime_routes': get_playtime_route_info(),
        'userchain_routes': get_userchain_route_info(),
        'scoreboard_routes': {
            'name': 'Scoreboard System',
            'prefix': '/scoreboard',
            'routes': [
                '/blockchain_scoreboard',
                '/user_today_scoreboard', 
                '/live_metrics_current_hour',
                '/in_depth_scoreboard'
            ],
            'methods': ['GET', 'POST'],
            'description': 'Daily and in-depth scoreboard with blockchain integration'
        },
        'cash_claim_routes': {
            'name': 'Cash Claim System',
            'prefix': '/cash',
            'routes': [
                '/claim',
                '/api/daily',
                '/api/scoreboard',
                '/api/generation-status'
            ],
            'methods': ['GET', 'POST'],
            'description': 'Daily claims and 3-day generation with tier multipliers'
        },
        'shop_routes': {
            'name': 'Shop System',
            'prefix': '/shop',
            'routes': [
                '/',
                '/buy',
                '/api/bundles',
                '/api/purchase-history',
                '/api/recommendations',
                '/purchase_premium_feature'
            ],
            'methods': ['GET', 'POST'],
            'description': 'Shop visits, purchases, and premium features'
        },
        'membership_routes': {
            'name': 'Membership System',
            'prefix': '/membership',
            'routes': [
                '/',
                '/api/tier-info',
                '/api/upgrade-check',
                '/api/deliver-resources',
                '/api/tier-requirements',
                '/api/upload-status'
            ],
            'methods': ['GET', 'POST'],
            'description': 'Membership tier management and upgrades'
        },
        'trading_routes': {
            'name': 'Trading Market',
            'prefix': '/trading',
            'routes': [
                '/market',
                '/api/offers',
                '/api/create-offer',
                '/api/accept-offer',
                '/api/cancel-offer',
                '/api/trade-history',
                '/api/market-stats'
            ],
            'methods': ['GET', 'POST'],
            'description': 'Trade offers, acceptances, and market operations'
        },
        'trackblockchain_routes': get_trackblockchain_route_info(),
        'capabilities': [
            {
                'capability_id': c.capability_id,
                'route_class': c.route_class,
                'deterministic': c.deterministic,
                'consensus_touching': c.consensus_touching,
                'authority': c.authority,
                'ingress_schema': c.ingress_schema,
                'blueprint': c.blueprint,
            }
            for c in list_capabilities()
        ],
        'capability_definitions': [
            {
                'capability_id': d.capability_id,
                'route_class': d.route_class,
                'deterministic': d.deterministic,
                'consensus_touching': d.consensus_touching,
                'authority': d.authority,
                'ingress_schema': d.ingress_schema,
            }
            for d in list_capability_definitions()
        ],
        'capability_bindings': [
            {
                'capability_id': b.capability_id,
                'blueprint': b.blueprint,
            }
            for b in list_capability_bindings()
        ],
        'capability_contracts': [
            {
                'capability_id': k.capability_id,
                'input_schema': k.input_schema,
                'output_schema': k.output_schema,
                'state_transition': k.state_transition,
                'side_effects': k.side_effects,
                'determinism': k.determinism,
            }
            for k in list_capability_contracts()
        ],
        'transition_definitions': [
            {
                'transition_id': t.transition_id,
                'transition_type': t.transition_type,
                'operation': t.operation,
                'deterministic': t.deterministic,
                'authority': t.authority,
                'input_schema': t.input_schema,
                'output_schema': t.output_schema,
                'allowed_side_effects': t.allowed_side_effects,
            }
            for t in list_transition_definitions()
        ],
        'transition_instances_recent': [
            {
                'transition_instance_id': i.transition_instance_id,
                'transition_id': i.transition_id,
                'caused_by_capability': i.caused_by_capability,
                'execution_epoch': i.execution_epoch,
                'canonical_input_hash': i.canonical_input_hash,
                'canonical_output_hash': i.canonical_output_hash,
                'authority': i.authority,
                'commitment_hash': i.commitment_hash,
            }
            for i in list_transition_instances()
        ],
    }


def validate_route_registry():
    """
    Validate that all route groups are properly configured.
    
    Returns:
        tuple: (is_valid, errors)
    """
    errors = []
    
    try:
        # Validate interaction routes
        is_valid, interaction_errors = validate_interaction_routes()
        if not is_valid:
            errors.extend([f"Interaction: {error}" for error in interaction_errors])
        
        # TODO: Add validation for other route groups
        # is_valid, advertising_errors = validate_advertising_routes()
        # if not is_valid:
        #     errors.extend([f"Advertising: {error}" for error in advertising_errors])
        
        return len(errors) == 0, errors
        
    except Exception as e:
        return False, [f"Validation error: {str(e)}"]


# Export the main registration function
__all__ = ['register_all_routes', 'get_route_registry_info', 'validate_route_registry']
