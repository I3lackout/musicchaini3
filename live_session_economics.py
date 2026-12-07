"""
Live Session Economics System
Implements viewer block-based costs and resource tracking for MusicChain live sessions
"""

import json
import hashlib
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple, Dict, Any, Set
from blockchain_models import (
    LiveSession, User, LiveSessionViewerResource, 
    LiveSessionTransaction, LiveSessionBlock, LiveSessionView,
)
from extensions import db
from flask import current_app
from flask_socketio import emit
from sqlalchemy import func

# Constants for the economic model (matching existing playtime system)
VIEWER_BLOCK_SIZE = 100
BASE_VIEWER_COST = Decimal('0.02')  # MCCC cost per 100-viewer block

# Resource rates per second (matching existing system)
LIVE_SESSION_RATES = {
    'viewer': {
        'mccc': Decimal('0.0000003521316'),   # Gains MCCC
        'fuel': Decimal('-0.0000007'),        # Spends Fuel  
        'gas': Decimal('0.0000003')           # Gains Gas
    },
    'host': {
        'mccc': Decimal('0.00000000361'),     # Gains MCCC (small amount)
        'fuel': Decimal('0.0000000045313'),   # Gains Fuel
        'gas': Decimal('-0.0000000131')       # Spends Gas
    }
}

# Fee rates (13% for both host and viewer)
FEE_RATE = Decimal('0.13')

# Watchtime blocks batch like library playtime commits (MIN_LISTEN_SECONDS = 90).
# Scheduler ticks every 30s for resource accrual; blocks mint only after this threshold.
MIN_WATCHTIME_BLOCK_SECONDS = 90
VIEWER_RESOURCE_TICK_SECONDS = 30

# In-memory fallback when pending_block_seconds column is not yet migrated
_pending_block_seconds_mem: Dict[Tuple[int, int], int] = {}

# Interaction costs (base amounts before multipliers)
# Viewers SPEND all three resources for interactions
INTERACTION_COSTS = {
    'love': {'mccc': Decimal('0.00034'), 'fuel': Decimal('0.006'), 'gas': Decimal('0.0021')},
    'boost': {'mccc': Decimal('0.00105'), 'fuel': Decimal('0.0125'), 'gas': Decimal('0.0042')},
    'tip': {'mccc': Decimal('0.0033'), 'fuel': Decimal('0.022'), 'gas': Decimal('0.0095')}
}

# Standard multipliers for interactions
INTERACTION_MULTIPLIERS = [1, 3, 5, 8, 13]

# Base scoreboard points per SIA type (before x1/x3/x5/x8/x13 multiplier)
SIA_BASE_POINTS = {
    'love': 1,
    'boost': 2,
    'tip': 4,
}


def sia_points_for(interaction_type: str, multiplier=1) -> float:
    """Scoreboard points for one SIA interaction: base points × multiplier."""
    base = SIA_BASE_POINTS.get(str(interaction_type or '').lower(), 1)
    try:
        mult = max(float(multiplier), 1.0)
    except (TypeError, ValueError):
        mult = 1.0
    return float(base) * mult


def infer_sia_multiplier_from_payload(payload: Dict[str, Any], interaction_type: str = None) -> float:
    """Read multiplier from tx payload, or infer from spend vs base interaction cost."""
    if not isinstance(payload, dict):
        return 1.0
    if payload.get('multiplier') is not None:
        try:
            return max(float(payload['multiplier']), 1.0)
        except (TypeError, ValueError):
            pass
    interaction_type = str(interaction_type or payload.get('interaction') or '').lower()
    costs = INTERACTION_COSTS.get(interaction_type, {})
    base_mccc = float(costs.get('mccc', 0) or 0)
    if base_mccc <= 0:
        return 1.0
    spent = abs(float(payload.get('viewer_mccc') or 0))
    if spent <= 0:
        return 1.0
    ratio = spent / base_mccc
    for known in INTERACTION_MULTIPLIERS:
        if abs(ratio - known) < max(0.05, 0.01 * known):
            return float(known)
    return max(1.0, round(ratio))


def sia_points_from_tx_payload(payload: Dict[str, Any], interaction_type: str = None) -> float:
    """Derive scored SIA points from a blockchain tx data dict (new + legacy blocks)."""
    if not isinstance(payload, dict):
        return 0.0
    interaction_type = str(interaction_type or payload.get('interaction') or '').lower()
    if interaction_type in SIA_BASE_POINTS:
        return sia_points_for(interaction_type, infer_sia_multiplier_from_payload(payload, interaction_type))
    for key in ('sia_points', 'points'):
        try:
            val = float(payload.get(key) or 0)
        except (TypeError, ValueError):
            val = 0.0
        if val > 0:
            return val
    return 0.0


def float_to_decimal(value, default=Decimal('0')):
    """
    Safely convert Float to Decimal with proper error handling.
    This helps maintain precision when working with database Float fields.
    """
    if value is None:
        return default
    try:
        return Decimal(str(float(value)))
    except (ValueError, TypeError, InvalidOperation):
        return default


def decimal_to_float(decimal_value):
    """
    Safely convert Decimal to Float for database storage.
    """
    if decimal_value is None:
        return 0.0
    try:
        return float(decimal_value)
    except (ValueError, TypeError):
        return 0.0


def get_viewer_block(viewers: int) -> int:
    """
    Calculate which viewer block a given viewer count falls into.
    Block 1: 1-100 viewers
    Block 2: 101-200 viewers
    etc.
    """
    if viewers <= 0:
        return 0
    return ((viewers - 1) // VIEWER_BLOCK_SIZE) + 1


def calculate_session_cost(viewers: int) -> Decimal:
    """
    Calculate total cost for a live session based on current viewer count.
    Each 100-viewer block costs the base amount.
    """
    blocks = get_viewer_block(viewers)
    return Decimal(blocks) * BASE_VIEWER_COST


def get_block_viewer_range(block_index: int) -> Tuple[int, int]:
    """
    Get the viewer range for a given block index.
    Block 1: 1-100, Block 2: 101-200, etc.
    """
    start = (block_index - 1) * VIEWER_BLOCK_SIZE + 1
    end = block_index * VIEWER_BLOCK_SIZE
    return start, end


def create_session_block(session_id: int, block_index: int) -> LiveSessionBlock:
    """
    Create a new viewer capacity block for a live session.
    """
    viewer_start, viewer_end = get_block_viewer_range(block_index)
    
    block = LiveSessionBlock(
        session_id=session_id,
        block_index=block_index,
        viewer_start=viewer_start,
        viewer_end=viewer_end,
        mccc_cost=BASE_VIEWER_COST,
        created_at=datetime.now(timezone.utc)
    )
    
    # Generate block hash
    block_data = {
        'session_id': session_id,
        'block_index': block_index,
        'viewer_start': viewer_start,
        'viewer_end': viewer_end,
        'mccc_cost': str(BASE_VIEWER_COST),
        'created_at': block.created_at.isoformat()
    }
    
    block_hash = generate_block_hash(block_data)
    block.block_hash = block_hash
    
    return block


def generate_block_hash(block_data: Dict[str, Any], previous_hash: str = None, nonce: int = 0) -> str:
    """
    Generate a SHA256 hash for a block.
    """
    block_str = json.dumps(block_data, sort_keys=True)
    if previous_hash:
        block_str += previous_hash
    block_str += str(nonce)
    
    return hashlib.sha256(block_str.encode('utf-8')).hexdigest()


def unlock_next_block(session_id: int, current_viewers: int, host_user_id: int) -> Optional[LiveSessionBlock]:
    """
    Unlock the next viewer block when viewer count increases.
    Returns the new block if unlocked, None if no new block needed.
    """
    current_block = get_viewer_block(current_viewers)
    
    # Check if we already have this block
    existing_block = LiveSessionBlock.query.filter_by(
        session_id=session_id,
        block_index=current_block
    ).first()
    
    if existing_block:
        return None  # Block already exists
    
    # Get previous block for hash chain
    previous_block = LiveSessionBlock.query.filter_by(
        session_id=session_id,
        block_index=current_block - 1
    ).first()
    
    # Create new block
    new_block = create_session_block(session_id, current_block)
    
    if previous_block:
        new_block.previous_hash = previous_block.block_hash
    
    # Mark as active and paid (host pays immediately)
    new_block.is_active = True
    new_block.is_paid = True
    new_block.unlocked_at = datetime.now(timezone.utc)
    
    db.session.add(new_block)
    db.session.flush()  # assign live_session_block.id before FK insert

    # Charge the host
    charge_host_for_block(host_user_id, new_block)
    
    return new_block


def charge_host_for_block(host_user_id: int, block: LiveSessionBlock) -> bool:
    """
    Charge the host for unlocking a viewer block.
    """
    try:
        # Get host user
        host = User.query.get(host_user_id)
        if not host:
            return False

        if block.id is None:
            db.session.flush()

        if block.id is None:
            current_app.logger.error(
                "Cannot charge host for block: live_session_block has no id (session=%s)",
                block.session_id,
            )
            return False
        
        # Check if host has enough MCCC
        if host.mccc_balance < block.mccc_cost:
            return False
        
        # Deduct MCCC from host
        host.mccc_balance -= block.mccc_cost
        
        # Create transaction record
        transaction = LiveSessionTransaction(
            session_id=block.session_id,
            block_id=block.id,
            user_id=host_user_id,
            interaction_type='block_unlock',
            resource_type='MCCC',
            mccc_delta=-block.mccc_cost,
            amount=block.mccc_cost,
            timestamp=datetime.now(timezone.utc)
        )
        
        db.session.add(transaction)
        return True
        
    except Exception as e:
        print(f"Error charging host for block: {e}")
        return False


def initialize_viewer_resources(session_id: int, user_id: int, is_host: bool = False) -> LiveSessionViewerResource:
    """
    Initialize resource tracking for a viewer or host.
    Returns existing or new LiveSessionViewerResource.
    """
    role = 'host' if is_host else 'viewer'
    rates = LIVE_SESSION_RATES[role]
    
    # Check if viewer resource already exists
    viewer_resource = LiveSessionViewerResource.query.filter_by(
        session_id=session_id, 
        user_id=user_id
    ).first()
    
    if viewer_resource:
        # Reactivate existing resource if it was deactivated
        viewer_resource.is_active = True
        viewer_resource.is_paused = False
        viewer_resource.last_active_at = datetime.now(timezone.utc)
        if viewer_resource.current_session_start is None:
            viewer_resource.current_session_start = datetime.now(timezone.utc)
        db.session.commit()
        return viewer_resource
    
    # Create new viewer resource if none exists
    new_viewer_resource = LiveSessionViewerResource(
        session_id=session_id,
        user_id=user_id,
        joined_at=datetime.now(timezone.utc),
        last_active_at=datetime.now(timezone.utc),
        current_session_start=datetime.now(timezone.utc),
        mccc_rate=rates['mccc'],
        fuel_rate=rates['fuel'],
        gas_rate=rates['gas']
    )
    
    db.session.add(new_viewer_resource)
    return new_viewer_resource


def _pending_key(session_id: int, user_id: int) -> Tuple[int, int]:
    return (session_id, user_id)


def get_pending_watch_seconds(session_id: int, user_id: int) -> int:
    """Uncommitted watch seconds waiting for a boundary commit."""
    key = _pending_key(session_id, user_id)
    if key in _pending_block_seconds_mem:
        return int(_pending_block_seconds_mem[key])
    viewer_resource = LiveSessionViewerResource.query.filter_by(
        session_id=session_id,
        user_id=user_id,
    ).first()
    if viewer_resource is not None:
        stored = getattr(viewer_resource, "pending_block_seconds", None)
        if stored is not None:
            return max(0, int(stored or 0))
    return 0


def add_pending_watch_seconds(session_id: int, user_id: int, seconds: float) -> int:
    key = _pending_key(session_id, user_id)
    total = get_pending_watch_seconds(session_id, user_id) + max(0, int(seconds))
    if total <= 0:
        _pending_block_seconds_mem.pop(key, None)
        return 0
    _pending_block_seconds_mem[key] = total
    return total


def _sec_watchtime_rewards(seconds: int, viewer: User, host: User):
    """Track-style SEC economics for live watchtime (listener + creator + chain)."""
    from blockchain_models import MusicChain
    from routes.tier.tier_functions import apply_rewards, calculate_resource_gain

    rewards = calculate_resource_gain("SEC", seconds, viewer, host)
    musicchain = MusicChain.query.first()
    apply_rewards(rewards, viewer, host, musicchain)

    viewer_deltas = {
        token: Decimal(str(rewards["listener"].get(token, 0) or 0))
        for token in ("mccc", "fuel", "gas")
    }
    host_deltas = {
        token: Decimal(str(rewards["creator"].get(token, 0) or 0))
        for token in ("mccc", "fuel", "gas")
    }
    chain_deltas = {
        token: Decimal(str(rewards["chain"].get(token, 0) or 0))
        for token in ("mccc", "fuel", "gas")
    }
    return rewards, viewer_deltas, host_deltas, chain_deltas


def accumulate_live_watch_seconds(session_id: int, user_id: int, seconds: float) -> Dict[str, Any]:
    """Record watch seconds only — no balance or blockchain commit."""
    seconds = max(0.0, min(float(seconds), 1800.0))
    if seconds <= 0:
        return {
            "added": 0.0,
            "pending_seconds": get_pending_watch_seconds(session_id, user_id),
        }

    view_entry = LiveSessionView.query.filter_by(session_id=session_id, user_id=user_id).first()
    if not view_entry:
        view_entry = LiveSessionView(session_id=session_id, user_id=user_id, seconds_viewed=0.0)
        db.session.add(view_entry)

    session = LiveSession.query.get(session_id)
    if session and session.start_time:
        start_time = session.start_time
        end_time = session.ended_at or datetime.now(timezone.utc)
        if start_time.tzinfo is None:
            start_time = start_time.replace(tzinfo=timezone.utc)
        if end_time.tzinfo is None:
            end_time = end_time.replace(tzinfo=timezone.utc)
        max_seconds = max(0.0, (end_time - start_time).total_seconds())
        current_seconds = float(view_entry.seconds_viewed or 0.0)
        seconds = min(seconds, max(0.0, max_seconds - current_seconds))
        if seconds <= 0:
            return {
                "added": 0.0,
                "pending_seconds": get_pending_watch_seconds(session_id, user_id),
            }

    view_entry.seconds_viewed = float(view_entry.seconds_viewed or 0.0) + seconds
    view_entry.last_watched_at = datetime.now(timezone.utc)

    viewer = User.query.get(user_id)
    host = User.query.get(session.host_id) if session else None
    if viewer:
        viewer.user_total_given_playtime = (viewer.user_total_given_playtime or 0.0) + seconds
    if host:
        host.user_total_received_playtime = (host.user_total_received_playtime or 0.0) + seconds

    pending = add_pending_watch_seconds(session_id, user_id, seconds)

    viewer_resource = LiveSessionViewerResource.query.filter_by(
        session_id=session_id,
        user_id=user_id,
    ).first()
    if viewer_resource:
        _set_pending_block_seconds(viewer_resource, pending)
        viewer_resource.last_active_at = datetime.now(timezone.utc)

    return {
        "added": seconds,
        "pending_seconds": pending,
        "total_viewed": float(view_entry.seconds_viewed or 0.0),
    }


def commit_pending_live_watchtime(
    session_id: int,
    user_id: int,
    *,
    flush: bool = False,
    mint_blockchain: bool = True,
) -> Dict[str, Any]:
    """
    Commit accumulated watch seconds using SEC + apply_rewards (track playtime parity).

    flush=False: commit only when pending >= MIN_WATCHTIME_BLOCK_SECONDS (pause/stop boundary).
    flush=True: commit all pending seconds (leave / session end).
    """
    pending = get_pending_watch_seconds(session_id, user_id)
    if pending <= 0:
        return {"committed_seconds": 0, "pending_seconds": 0, "block": None, "deferred": False}

    if not flush and pending < MIN_WATCHTIME_BLOCK_SECONDS:
        return {
            "committed_seconds": 0,
            "pending_seconds": pending,
            "block": None,
            "deferred": True,
        }

    session = LiveSession.query.get(session_id)
    viewer = User.query.get(user_id)
    if not session or not viewer or user_id == session.host_id:
        return {"committed_seconds": 0, "pending_seconds": pending, "block": None, "deferred": False}

    host = User.query.get(session.host_id)
    if not host:
        return {"committed_seconds": 0, "pending_seconds": pending, "block": None, "deferred": False}

    commit_seconds = pending
    rewards, viewer_deltas, host_deltas, chain_deltas = _sec_watchtime_rewards(
        commit_seconds, viewer, host
    )

    viewer_resource = LiveSessionViewerResource.query.filter_by(
        session_id=session_id,
        user_id=user_id,
    ).first()
    if viewer_resource:
        viewer_resource.total_watch_time = (viewer_resource.total_watch_time or 0) + commit_seconds
        viewer_resource.mccc_earned = Decimal(str(viewer_resource.mccc_earned or 0)) + viewer_deltas["mccc"]
        viewer_resource.fuel_earned = Decimal(str(viewer_resource.fuel_earned or 0)) + viewer_deltas["fuel"]
        viewer_resource.gas_burned = Decimal(str(viewer_resource.gas_burned or 0)) + abs(
            viewer_deltas["gas"]
        )

    block = None
    if mint_blockchain:
        from live_session_blockchain import create_live_session_watchtime_block

        block = create_live_session_watchtime_block(
            session_id=session_id,
            user_id=user_id,
            watch_time_seconds=commit_seconds,
            resource_deltas=viewer_deltas,
            host_deltas=host_deltas,
            chain_deltas=chain_deltas,
        )

    _pending_block_seconds_mem.pop(_pending_key(session_id, user_id), None)
    if viewer_resource:
        _set_pending_block_seconds(viewer_resource, 0)

    try:
        db.session.commit()
    except Exception as exc:
        current_app.logger.warning("live watchtime commit rollback: %s", exc)
        db.session.rollback()
        return {
            "committed_seconds": 0,
            "pending_seconds": pending,
            "block": None,
            "deferred": False,
            "error": str(exc),
        }

    current_app.logger.info(
        "✅ Committed %ss live watchtime for user %s session %s (flush=%s)",
        commit_seconds,
        user_id,
        session_id,
        flush,
    )

    return {
        "committed_seconds": commit_seconds,
        "pending_seconds": 0,
        "block": block,
        "deferred": False,
        "rewards": rewards,
        "viewer_deltas": viewer_deltas,
        "host_deltas": host_deltas,
        "chain_deltas": chain_deltas,
    }


def _get_pending_block_seconds(viewer_resource) -> int:
    key = (viewer_resource.session_id, viewer_resource.user_id)
    return _pending_block_seconds_mem.get(key, 0)


def _set_pending_block_seconds(viewer_resource, seconds: int) -> None:
    key = (viewer_resource.session_id, viewer_resource.user_id)
    value = max(0, int(seconds))
    if value == 0:
        _pending_block_seconds_mem.pop(key, None)
    else:
        _pending_block_seconds_mem[key] = value
    if hasattr(viewer_resource, "pending_block_seconds"):
        try:
            viewer_resource.pending_block_seconds = value
        except Exception:
            pass


def flush_pending_watchtime_for_user(
    session_id: int,
    user_id: int,
    *,
    flush: bool = True,
) -> Dict[str, Any]:
    """Commit pending watchtime for one viewer (leave / session end)."""
    return commit_pending_live_watchtime(
        session_id,
        user_id,
        flush=flush,
        mint_blockchain=True,
    )


def _accrue_unflushed_segment_watchtime(session_id: int, user_id: int) -> int:
    """On session end, accrue watch seconds for viewers who never got a boundary flush."""
    if get_pending_watch_seconds(session_id, user_id) > 0:
        return 0

    resource = LiveSessionViewerResource.query.filter_by(
        session_id=session_id,
        user_id=user_id,
    ).first()
    if not resource or not getattr(resource, "is_active", True):
        return 0

    start = (
        getattr(resource, "current_session_start", None)
        or getattr(resource, "last_active_at", None)
    )
    if not start:
        return 0

    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    elapsed = max(0, int((datetime.now(timezone.utc) - start).total_seconds()))
    if elapsed <= 0:
        return 0

    accumulate_live_watch_seconds(session_id, user_id, float(elapsed))
    return elapsed


def flush_all_pending_watchtime_for_session(session_id: int) -> int:
    """Mint watchtime blocks for every viewer with pending seconds on this session."""
    from blockchain_models import LiveSessionView

    committed = 0
    user_ids: Set[int] = set()

    for (sid, uid) in list(_pending_block_seconds_mem.keys()):
        if int(sid) == int(session_id):
            user_ids.add(int(uid))

    for (uid,) in (
        db.session.query(LiveSessionView.user_id)
        .filter(
            LiveSessionView.session_id == session_id,
            LiveSessionView.user_id.isnot(None),
        )
        .distinct()
        .all()
    ):
        if uid:
            user_ids.add(int(uid))

    for (uid,) in (
        db.session.query(LiveSessionViewerResource.user_id)
        .filter(
            LiveSessionViewerResource.session_id == session_id,
            LiveSessionViewerResource.user_id.isnot(None),
        )
        .distinct()
        .all()
    ):
        if uid:
            user_ids.add(int(uid))

    session = LiveSession.query.get(session_id)
    host_id = int(session.host_id) if session and session.host_id else None

    for uid in user_ids:
        if host_id and uid == host_id:
            continue
        _accrue_unflushed_segment_watchtime(session_id, uid)
        result = flush_pending_watchtime_for_user(session_id, uid, flush=True)
        if result.get("committed_seconds"):
            committed += 1

    return committed


def finalize_live_session_viewers(session_id: int) -> int:
    """
    On session end/expiry: mint pending watchtime blocks and deactivate viewer resources.
    """
    flush_all_pending_watchtime_for_session(session_id)

    finalized = 0
    viewers = LiveSessionViewerResource.query.filter_by(session_id=session_id).filter(
        db.or_(
            LiveSessionViewerResource.is_active.is_(True),
            LiveSessionViewerResource.is_paused.is_(True),
        )
    ).all()
    for viewer_resource in viewers:
        if viewer_resource.is_paused:
            viewer_resource.is_paused = False
            db.session.flush()
        viewer_resource.is_active = False
        viewer_resource.left_at = datetime.now(timezone.utc)
        finalized += 1

    try:
        db.session.commit()
    except Exception as exc:
        current_app.logger.warning("finalize_live_session_viewers commit: %s", exc)
        db.session.rollback()
    return finalized


def update_viewer_resources(
    session_id: int,
    user_id: int,
    is_disconnect: bool = False,
    is_pause: bool = False,
    create_block: bool = False,
    finalize_on_end: bool = False,
) -> Dict[str, Decimal]:
    """
    Boundary handler for live watchtime — does not accrue seconds (see /watch).

    Commits pending watchtime only on pause, leave/disconnect, or session end (always flush).
    """
    try:
        viewer_resource = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            user_id=user_id,
        ).first()

        now = datetime.now(timezone.utc)
        if is_pause and viewer_resource:
            viewer_resource.is_paused = True
            viewer_resource.paused_at = now

        if is_disconnect and viewer_resource:
            viewer_resource.is_active = False
            viewer_resource.left_at = now

        mccc_delta = Decimal("0")
        fuel_delta = Decimal("0")
        gas_delta = Decimal("0")

        boundary = is_disconnect or is_pause or finalize_on_end
        if boundary and create_block:
            flush = True
            pending = get_pending_watch_seconds(session_id, user_id)
            current_app.logger.info(
                "live watchtime boundary session=%s user=%s disconnect=%s pending=%ss",
                session_id,
                user_id,
                is_disconnect,
                pending,
            )
            result = commit_pending_live_watchtime(
                session_id,
                user_id,
                flush=flush,
                mint_blockchain=True,
            )
            viewer_deltas = result.get("viewer_deltas") or {}
            mccc_delta = Decimal(str(viewer_deltas.get("mccc", 0)))
            fuel_delta = Decimal(str(viewer_deltas.get("fuel", 0)))
            gas_delta = Decimal(str(viewer_deltas.get("gas", 0)))

            if result.get("deferred"):
                current_app.logger.info(
                    "⏰ Deferring watchtime commit: %ss pending (need %ss) on boundary",
                    result.get("pending_seconds", 0),
                    MIN_WATCHTIME_BLOCK_SECONDS,
                )

        db.session.commit()
        return {"mccc": mccc_delta, "fuel": fuel_delta, "gas": gas_delta}

    except Exception as e:
        current_app.logger.error(f"Error updating viewer resources: {e}")
        db.session.rollback()
        return {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0")}

def process_interaction(session_id: int, user_id: int, interaction_type: str, 
                       resource_type: str = 'MCCC', amount: Decimal = None, 
                       multiplier: Decimal = Decimal('1'), message: str = None) -> bool:
    """
    Process a viewer interaction (love, boost, tip).
    Supports multipliers (x1, x3, x5, x8, x13) and custom amounts.
    Applies new resource distribution rules and creates blockchain block for integration.
    """
    try:
        # Import LiveSessionChat at function level to avoid circular imports
        from blockchain_models import LiveSessionChat
        
        # Ensure live_session_chat table exists before any operations
        LiveSessionChat.__table__.create(db.engine, checkfirst=True)
        current_app.logger.info("✅ Ensured live_session_chat table exists")
        
        if interaction_type not in INTERACTION_COSTS:
            return False
        
        # Get base costs for the interaction type
        base_costs = INTERACTION_COSTS[interaction_type]
        
        # Calculate the base amount for the resource type
        if amount is None:
            # Use base cost from interaction costs with multiplier
            base_amount = base_costs.get(resource_type.lower(), Decimal('0'))
            # Apply multiplier for preset amounts (1, 3, 5, 8, 13)
            multiplier = Decimal(str(multiplier)) if not isinstance(multiplier, Decimal) else multiplier
            raw_amount = base_amount * multiplier
            current_app.logger.info(f"🧮 Using base cost with multiplier: base={base_amount}, multiplier={multiplier}, raw_amount={raw_amount}")
        else:
            # Use custom amount directly (no multiplier applied)
            raw_amount = Decimal(str(amount)) if not isinstance(amount, Decimal) else amount
            current_app.logger.info(f"🧮 Using custom amount: amount={raw_amount}")
            # For custom amounts, set multiplier to 1 to avoid double application
            multiplier = Decimal('1')
        
        # Get user
        user = User.query.get(user_id)
        if not user:
            return False
        
        # NEW RESOURCE DISTRIBUTION LOGIC - Users spend all three resources
        resource_deltas = {}
        host_deltas = {}
        
        # Get interaction costs for all three resources
        interaction_costs = INTERACTION_COSTS[interaction_type]
        
        # Apply multiplier to all costs
        mccc_cost = interaction_costs['mccc'] * multiplier
        fuel_cost = interaction_costs['fuel'] * multiplier  
        gas_cost = interaction_costs['gas'] * multiplier
        
        # Check if user has sufficient balance for all resources
        mccc_balance = float_to_decimal(user.mccc_balance)
        fuel_balance = float_to_decimal(user.fuel_balance)
        gas_balance = float_to_decimal(user.gas_balance)
        
        current_app.logger.info(f"💰 User balance check: MCCC={mccc_balance}, FUEL={fuel_balance}, GAS={gas_balance}")
        current_app.logger.info(f"💰 Required costs: MCCC={mccc_cost}, FUEL={fuel_cost}, GAS={gas_cost}")
        
        # Check if user has sufficient balance for all three resources
        if mccc_balance < mccc_cost or fuel_balance < fuel_cost or gas_balance < gas_cost:
            # Determine which resources are insufficient
            insufficient = []
            if mccc_balance < mccc_cost:
                insufficient.append(f"MCCC ({mccc_balance} < {mccc_cost})")
            if fuel_balance < fuel_cost:
                insufficient.append(f"Fuel ({fuel_balance} < {fuel_cost})")
            if gas_balance < gas_cost:
                insufficient.append(f"Gas ({gas_balance} < {gas_cost})")
            
            error_msg = f"Insufficient resources: {', '.join(insufficient)}"
            current_app.logger.warning(f"User {user_id} insufficient balance: {error_msg}")
            raise ValueError(error_msg)
        
        # Deduct all three resources from user
        user.mccc_balance = decimal_to_float(mccc_balance - mccc_cost)
        user.fuel_balance = decimal_to_float(fuel_balance - fuel_cost)
        user.gas_balance = decimal_to_float(gas_balance - gas_cost)
        
        # Resource deltas for blockchain (all three resources - user spends)
        resource_deltas = {
            'mccc': -mccc_cost,   # User spends MCCC
            'fuel': -fuel_cost,      # User spends Fuel
            'gas': -gas_cost         # User spends Gas
        }
        
        current_app.logger.info(f"💰 {interaction_type.upper()}: User {user_id} charged {mccc_cost} MCCC, {fuel_cost} Fuel, {gas_cost} Gas")
        
        # Calculate host rewards (5% of viewer MCCC spend, plus fuel and gas rewards)
        host_mccc_reward = mccc_cost * Decimal('0.05')  # 5% of MCCC spent
        host_fuel_reward = fuel_cost * Decimal('0.05')   # 5% of fuel spent
        host_gas_reward = gas_cost * Decimal('0.05')     # 5% of gas spent
        
        host_user = User.query.get(LiveSession.query.get(session_id).host_id)
        if host_user:
            host_current_mccc_balance = float_to_decimal(host_user.mccc_balance)
            host_current_fuel_balance = float_to_decimal(host_user.fuel_balance)
            host_current_gas_balance = float_to_decimal(host_user.gas_balance)
            
            host_user.mccc_balance = decimal_to_float(host_current_mccc_balance + host_mccc_reward)
            host_user.fuel_balance = decimal_to_float(host_current_fuel_balance + host_fuel_reward)
            host_user.gas_balance = decimal_to_float(host_current_gas_balance + host_gas_reward)
            
            host_deltas = {
                'mccc': host_mccc_reward,
                'fuel': host_fuel_reward,
                'gas': host_gas_reward
            }
            current_app.logger.info(f"💰 Host {host_user.id} rewarded MCCC: {host_mccc_reward}, Fuel: {host_fuel_reward}, Gas: {host_gas_reward} (5% of viewer spend)")
        else:
            host_deltas = {}
            current_app.logger.warning(f"⚠️ Could not find host user for session {session_id}")
        
        # Log the actual resource deltas being used
        current_app.logger.info(f"💰 Resource deltas for blockchain: {resource_deltas}")
        current_app.logger.info(f"💰 Host deltas for blockchain: {host_deltas}")
        
        # Commit user balance updates to database BEFORE creating blockchain block
        db.session.add(user)
        if host_user:
            db.session.add(host_user)
        db.session.commit()
        
        # Create blockchain block for SIA
        from live_session_blockchain import create_live_session_sia_block
        block = create_live_session_sia_block(
            session_id=session_id,
            user_id=user_id,
            interaction_type=interaction_type,
            resource_deltas=resource_deltas,
            host_deltas=host_deltas if host_deltas else None,
            message=message,
            multiplier=multiplier,
        )
        
        if block:
            current_app.logger.info(f"🔗 Created SIA blockchain block: {block.index}")
        
        # Create SIA chat message and broadcast to all users
        session_obj = LiveSession.query.get(session_id)
        if session_obj:
            # Format message with multiplier information
            if amount is None:
                # Preset amount with multiplier
                multiplier = Decimal(str(multiplier)) if not isinstance(multiplier, Decimal) else multiplier
                formatted_message = f"Sent {interaction_type} x{multiplier} with {resource_type}"
            else:
                # Custom amount
                formatted_message = f"Sent {interaction_type} with {resource_type} (custom: {raw_amount})"
            
            if message:
                formatted_message += f": {message}"
            
            # Save chat message to database
            try:
                chat_entry = LiveSessionChat(
                    session_id=session_id,
                    user_id=user_id,
                    username=user.username,
                    message=formatted_message,
                    timestamp=datetime.utcnow(),
                    message_type='system',
                    interaction_type=interaction_type
                )
                db.session.add(chat_entry)
                db.session.commit()
                current_app.logger.info(f"💬 Saved SIA chat message to database: {formatted_message}")
            except Exception as db_error:
                current_app.logger.warning(f"⚠️ Could not save chat message to database: {db_error}")
                db.session.rollback()
            
            # Broadcast chat message to all users in session (not just current user)
            try:
                from flask_socketio import emit
                emit('chat-message', {
                    'session_id': session_id,
                    'user_id': user_id,
                    'username': user.username,
                    'message': formatted_message,
                    'timestamp': datetime.utcnow().isoformat(),
                    'isSystem': True,
                    'action': interaction_type
                }, room=f'live:{session_id}', namespace='/live-session')
                
                current_app.logger.info(f"💬 Broadcast SIA chat message: {formatted_message}")
            except Exception as emit_error:
                current_app.logger.warning(f"⚠️ Could not broadcast chat message: {emit_error}")
        
        # Success - return True
        return True

    except ValueError:
        raise
    except Exception as e:
        current_app.logger.error(f"Error processing interaction: {e}")
        current_app.logger.error(f"Exception type: {type(e).__name__}")
        current_app.logger.error(f"Exception args: {e.args}")
        import traceback
        current_app.logger.error(f"Traceback: {traceback.format_exc()}")
        return False


def update_host_resources(session_id: int):
    """
    Update host resources based on viewer count and total watch time.
    Host gains MCCC and Fuel, spends Gas (based on viewer activity).
    Creates blockchain transaction for integration.
    """
    try:
        session_obj = LiveSession.query.get(session_id)
        if not session_obj:
            return
        
        host_user = User.query.get(session_obj.host_id)
        if not host_user:
            return
        
        # Get active viewers
        active_viewers = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            is_active=True,
            is_paused=False
        ).all()
        
        if not active_viewers:
            return

        total_viewer_mccc = sum(
            float_to_decimal(v.mccc_earned) for v in active_viewers
        )
        total_viewer_fuel = sum(
            abs(float_to_decimal(v.fuel_earned)) for v in active_viewers
        )
        total_viewer_gas = sum(
            float_to_decimal(v.gas_burned) for v in active_viewers
        )
        
        # Host gains based on viewer activity (before fees)
        host_mccc_gain = total_viewer_mccc * Decimal('0.05')  # 5% of viewer MCCC
        host_fuel_gain = total_viewer_fuel * Decimal('0.1')   # 10% of viewer fuel spent
        host_gas_cost = total_viewer_gas * Decimal('0.2')    # 20% of viewer gas as cost
        
        # Apply 13% fee to host
        fee_multiplier = (Decimal('1') - FEE_RATE)
        
        net_host_mccc = host_mccc_gain * fee_multiplier
        net_host_fuel = host_fuel_gain * fee_multiplier
        net_host_gas = host_gas_cost * fee_multiplier
        
        # Update host balances using helper functions
        host_current_mccc = float_to_decimal(host_user.mccc_balance)
        host_current_fuel = float_to_decimal(host_user.fuel_balance)
        host_current_gas = float_to_decimal(host_user.gas_balance)
        
        host_user.mccc_balance = decimal_to_float(host_current_mccc + net_host_mccc)
        host_user.fuel_balance = decimal_to_float(host_current_fuel + net_host_fuel)
        host_user.gas_balance = decimal_to_float(host_current_gas - net_host_gas)  # Host spends gas
        
        # Create host transaction record (block_id must reference live_session_block.id)
        block_id = get_current_block_id(session_id)
        if block_id is not None and not LiveSessionBlock.query.get(block_id):
            current_app.logger.warning(
                "Ignoring invalid live_session_block id %s for session %s",
                block_id,
                session_id,
            )
            block_id = None

        host_transaction = LiveSessionTransaction(
            session_id=session_id,
            block_id=block_id,
            user_id=session_obj.host_id,
            interaction_type='host_generation',
            resource_type='MCCC',
            mccc_delta=net_host_mccc,
            fuel_delta=net_host_fuel,
            gas_delta=-net_host_gas,
            interaction_metadata={
                'viewer_count': len(active_viewers),
                'total_viewer_mccc': str(total_viewer_mccc),
                'total_viewer_fuel': str(total_viewer_fuel),
                'total_viewer_gas': str(total_viewer_gas),
                'fee_rate': str(FEE_RATE)
            },
            timestamp=datetime.now(timezone.utc)
        )
        
        db.session.add(host_transaction)
        
        # Create individual blockchain block for this host generation immediately
        blockchain_data = {
            'mccc': float(net_host_mccc),
            'fuel': float(net_host_fuel),
            'gas': float(-net_host_gas),
            'viewer_count': len(active_viewers),
            'total_viewer_mccc': float(total_viewer_mccc),
            'total_viewer_fuel': float(total_viewer_fuel),
            'total_viewer_gas': float(total_viewer_gas),
            'metadata': {
                'fee_rate': str(FEE_RATE),
                'host_mccc_gain': str(host_mccc_gain),
                'host_fuel_gain': str(host_fuel_gain),
                'host_gas_cost': str(host_gas_cost)
            },
            'event_sequence': db.session.query(func.count(LiveSessionTransaction.id)).filter_by(session_id=session_id).scalar() + 1
        }
        
        create_individual_blockchain_block(session_id, session_obj.host_id, 'host_generation', blockchain_data)
        
    except Exception as e:
        current_app.logger.error(f"Error updating host resources: {e}")


def get_current_block_id(session_id: int) -> Optional[int]:
    """
    Get the current live-session viewer capacity block id.

    LiveSessionTransaction.block_id FK references live_session_block.id,
    not the main blockchain blocks table.
    """
    try:
        block = (
            LiveSessionBlock.query.filter_by(session_id=session_id, is_active=True)
            .order_by(LiveSessionBlock.block_index.desc())
            .first()
        )
        if block:
            return block.id

        block = (
            LiveSessionBlock.query.filter_by(session_id=session_id)
            .order_by(LiveSessionBlock.block_index.desc())
            .first()
        )
        return block.id if block else None

    except Exception as e:
        current_app.logger.error(f"Error getting current live session block ID: {e}")
        return None


def update_block_resources(block_id: int, interaction_type: str, amount: Decimal):
    """
    Update resource generation for a block based on interactions.
    """
    try:
        block = LiveSessionBlock.query.get(block_id)
        if not block:
            return
        
        # Add interaction amount to block's generated resources
        # These represent the resources flowing into the ecosystem
        if interaction_type in ['love', 'boost', 'tip']:
            block.fuel_generated += amount * Decimal('0.5')  # 50% becomes fuel
            block.gas_generated += amount * Decimal('0.2')   # 20% becomes gas
        
    except Exception as e:
        print(f"Error updating block resources: {e}")


def settle_viewer_resources(session_id: int, user_id: int) -> bool:
    """
    Settle accumulated resources for a viewer (add to their balance).
    """
    try:
        viewer_resource = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            user_id=user_id
        ).first()
        
        if not viewer_resource:
            return False
        
        user = User.query.get(user_id)
        if not user:
            return False
        
        # Add accumulated resources to user balance (ensure both sides are Decimal)
        user.mccc_balance = float(Decimal(str(user.mccc_balance)) + viewer_resource.mccc_earned)
        user.fuel_balance = float(Decimal(str(user.fuel_balance)) + viewer_resource.fuel_earned)
        # Gas is burned, not added to balance
        
        # Update settlement records (ensure both sides are Decimal)
        viewer_resource.total_settled_mccc = float(Decimal(str(viewer_resource.total_settled_mccc)) + viewer_resource.mccc_earned)
        viewer_resource.total_settled_fuel = float(Decimal(str(viewer_resource.total_settled_fuel)) + viewer_resource.fuel_earned)
        viewer_resource.total_settled_gas = float(Decimal(str(viewer_resource.total_settled_gas)) + viewer_resource.gas_burned)
        viewer_resource.last_settled_at = datetime.now(timezone.utc)
        
        # Reset accumulated resources
        viewer_resource.mccc_earned = Decimal('0')
        viewer_resource.fuel_earned = Decimal('0')
        viewer_resource.gas_burned = Decimal('0')
        
        return True
        
    except Exception as e:
        print(f"Error settling viewer resources: {e}")
        return False


def create_individual_blockchain_block(session_id: int, user_id: int, event_type: str, resource_data: Dict[str, Any]) -> bool:
    """
    Create an individual MusicChain blockchain block for each live session event.
    Each SIA, watch time update, and host generation gets its own block immediately.
    """
    try:
        from app import store_pentablock
        from datetime import datetime, timezone
        
        # Get session and user info
        session_obj = LiveSession.query.get(session_id)
        if not session_obj:
            return False
            
        user = User.query.get(user_id)
        if not user:
            return False
        
        # Create individual blockchain event data
        blockchain_event = {
            "pentablock_type": f"LIVE_SESSION_{event_type.upper()}_BLOCK",
            "type": f"live_session_{event_type}_block",
            "session_id": session_id,
            "host_id": session_obj.host_id,
            "user_id": user_id,
            "source_user": user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "emoji": get_emoji_for_transaction(event_type),
            
            # Resource data for this specific event
            "mccc": float(resource_data.get('mccc', 0.0)),
            "fuel": float(resource_data.get('fuel', 0.0)),
            "gas": float(resource_data.get('gas', 0.0)),
            
            # Fee information for this event
            "fee_rate": float(FEE_RATE),
            "burned": {
                "mccc": float(resource_data.get('mccc', 0.0) * FEE_RATE),
                "fuel": float(resource_data.get('fuel', 0.0) * FEE_RATE),
                "gas": float(resource_data.get('gas', 0.0) * FEE_RATE)
            },
            
            # Session context
            "session_title": session_obj.title,
            "session_type": session_obj.session_type,
            "viewers_count": session_obj.viewers_count,
            
            # Event-specific metadata
            "interaction_metadata": resource_data.get('metadata', {}),
            "blockchain_integrated": True,
            "individual_block": True,
            "event_sequence": resource_data.get('event_sequence', 0)
        }
        
        # Add event-specific data
        if event_type == 'interaction':
            blockchain_event.update({
                "interaction_type": resource_data.get('interaction_type'),
                "amount": float(resource_data.get('amount', 0.0)),
                "message": resource_data.get('message', ''),
                "multiplier": float(resource_data.get('multiplier', 1.0)),
                "sia_block": True
            })
        elif event_type == 'watch_time':
            blockchain_event.update({
                "seconds": float(resource_data.get('seconds', 0.0)),
                "total_watch_time": float(resource_data.get('total_watch_time', 0.0)),
                "is_disconnect": resource_data.get('is_disconnect', False),
                "is_pause": resource_data.get('is_pause', False),
                "watch_time_block": True
            })
        elif event_type == 'host_generation':
            blockchain_event.update({
                "viewer_count": resource_data.get('viewer_count', 0),
                "total_viewer_mccc": float(resource_data.get('total_viewer_mccc', 0.0)),
                "total_viewer_fuel": float(resource_data.get('total_viewer_fuel', 0.0)),
                "total_viewer_gas": float(resource_data.get('total_viewer_gas', 0.0)),
                "host_block": True
            })
        
        # Store individual blockchain block immediately
        store_pentablock(blockchain_event)
        
        return True
        
    except Exception as e:
        print(f"Error creating individual blockchain block: {e}")
        return False


def create_host_summary_block(session_id: int, host_id: int, summary_data: Dict[str, Any]) -> bool:
    """
    Create the final host summary blockchain block at session end.
    This consolidates all session activity into a final summary including all transactions.
    """
    try:
        from app import store_pentablock
        from datetime import datetime, timezone
        
        # Get session info
        session_obj = LiveSession.query.get(session_id)
        if not session_obj:
            return False
        
        # Get all transactions for this session
        all_transactions = db.session.query(LiveSessionTransaction).filter_by(session_id=session_id).all()
        
        # Initialize transaction lists
        interaction_transactions = []
        watch_time_transactions = []
        host_transactions = []
        
        # Calculate totals for each transaction type
        interaction_totals = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0}
        watch_time_totals = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0}
        host_totals = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0}
        
        for tx in all_transactions:
            tx_data = {
                'transaction_id': tx.id,
                'user_id': tx.user_id,
                'interaction_type': tx.interaction_type,
                'resource_type': tx.resource_type,
                'mccc_delta': float(tx.mccc_delta),
                'fuel_delta': float(tx.fuel_delta),
                'gas_delta': float(tx.gas_delta),
                'amount': float(tx.amount),
                'timestamp': tx.timestamp.isoformat() if tx.timestamp else None,
                'metadata': tx.interaction_metadata or {}
            }
            
            if tx.interaction_type == 'interaction':
                interaction_transactions.append(tx_data)
                interaction_totals["mccc"] += tx_data["mccc_delta"]
                interaction_totals["fuel"] += tx_data["fuel_delta"]
                interaction_totals["gas"] += tx_data["gas_delta"]
                interaction_totals["count"] += 1
            elif tx.interaction_type == 'watch_time':
                watch_time_transactions.append(tx_data)
                watch_time_totals["mccc"] += tx_data["mccc_delta"]
                watch_time_totals["fuel"] += tx_data["fuel_delta"]
                watch_time_totals["gas"] += tx_data["gas_delta"]
                watch_time_totals["count"] += 1
            elif tx.interaction_type == 'host_generation':
                host_transactions.append(tx_data)
                host_totals["mccc"] += tx_data["mccc_delta"]
                host_totals["fuel"] += tx_data["fuel_delta"]
                host_totals["gas"] += tx_data["gas_delta"]
                host_totals["count"] += 1
        
        # Create host summary blockchain event
        summary_event = {
            "pentablock_type": "LIVE_SESSION_HOST_SUMMARY",
            "type": "live_session_host_summary",
            "session_id": session_id,
            "host_id": host_id,
            "source_user": host_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "emoji": "📊",
            
            # Total session resources
            "mccc": float(summary_data.get('mccc', 0.0)),
            "fuel": float(summary_data.get('fuel', 0.0)),
            "gas": float(summary_data.get('gas', 0.0)),
            
            # Session summary data
            "total_viewers": summary_data.get('total_viewers', 0),
            "total_watch_time": float(summary_data.get('total_watch_time', 0.0)),
            "total_interactions": summary_data.get('total_interactions', 0),
            "total_sia_points": float(summary_data.get('total_sia_points', 0.0)),
            
            # Fee summary
            "fee_rate": float(FEE_RATE),
            "total_fees_collected": float(summary_data.get('total_fees_collected', 0.0)),
            "burned": {
                "mccc": float(summary_data.get('mccc', 0.0) * FEE_RATE),
                "fuel": float(summary_data.get('fuel', 0.0) * FEE_RATE),
                "gas": float(summary_data.get('gas', 0.0) * FEE_RATE)
            },
            
            # Session context
            "session_title": session_obj.title,
            "session_type": session_obj.session_type,
            "session_duration": summary_data.get('session_duration', 0),
            
            # Include all transactions in summary with totals
            "all_transactions": {
                "interaction_transactions": interaction_transactions,
                "watch_time_transactions": watch_time_transactions,
                "host_transactions": host_transactions,
                "transaction_totals": {
                    "interaction_totals": interaction_totals,
                    "watch_time_totals": watch_time_totals,
                    "host_totals": host_totals,
                    "grand_totals": {
                        "mccc": interaction_totals["mccc"] + watch_time_totals["mccc"] + host_totals["mccc"],
                        "fuel": interaction_totals["fuel"] + watch_time_totals["fuel"] + host_totals["fuel"],
                        "gas": interaction_totals["gas"] + watch_time_totals["gas"] + host_totals["gas"],
                        "total_count": interaction_totals["count"] + watch_time_totals["count"] + host_totals["count"]
                    }
                }
            },
            
            # Transaction counts
            "transaction_counts": {
                "total_transactions": len(all_transactions),
                "interaction_count": len(interaction_transactions),
                "watch_time_count": len(watch_time_transactions),
                "host_generation_count": len(host_transactions)
            },
            
            # Summary metadata
            "host_summary_block": True,
            "blockchain_integrated": True,
            "session_completed": True
        }
        
        # Store host summary blockchain block
        store_pentablock(summary_event)
        
        return True
        
    except Exception as e:
        print(f"Error creating host summary block: {e}")
        return False


def get_viewer_resource_status(session_id: int, user_id: int) -> Dict[str, Any]:
    """
    Get the current resource status for a specific viewer in a session.
    Returns accumulated resources, rates, and session stats.
    """
    try:
        viewer_resource = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            user_id=user_id
        ).first()
        
        if not viewer_resource:
            return {
                'is_active': False,
                'joined_at': None,
                'session_duration_seconds': 0,
                'total_watch_time': 0,
                'accumulated_mccc': 0,
                'accumulated_fuel': 0,
                'accumulated_gas': 0,
                'current_rates': {
                    'mccc': 0,
                    'fuel': 0,
                    'gas': 0
                },
                'is_host': False
            }
        
        # Get session info to determine if user is host
        session_obj = LiveSession.query.get(session_id)
        is_host = session_obj and session_obj.host_id == user_id
        
        # Use appropriate rates based on whether user is host
        rates = LIVE_SESSION_RATES['host'] if is_host else LIVE_SESSION_RATES['viewer']

        duration_seconds = float(viewer_resource.total_watch_time or 0)
        if viewer_resource.is_active and viewer_resource.joined_at:
            joined = viewer_resource.joined_at
            if joined.tzinfo is None:
                joined = joined.replace(tzinfo=timezone.utc)
            live_secs = max(0.0, (datetime.now(timezone.utc) - joined).total_seconds())
            duration_seconds = max(duration_seconds, live_secs)

        accumulated_mccc = float(viewer_resource.mccc_earned or 0)
        accumulated_fuel = float(viewer_resource.fuel_earned or 0)
        accumulated_gas = float(viewer_resource.gas_burned or 0)

        return {
            'is_active': viewer_resource.is_active,
            'is_paused': viewer_resource.is_paused,
            'joined_at': viewer_resource.joined_at.isoformat() if viewer_resource.joined_at else None,
            'left_at': viewer_resource.left_at.isoformat() if viewer_resource.left_at else None,
            'session_duration_seconds': duration_seconds,
            'total_watch_time': float(viewer_resource.total_watch_time or 0),
            'accumulated_mccc': accumulated_mccc,
            'accumulated_fuel': accumulated_fuel,
            'accumulated_gas': accumulated_gas,
            'total_mccc_consumed': accumulated_mccc,
            'total_fuel_consumed': abs(accumulated_fuel),
            'total_gas_consumed': accumulated_gas,
            'current_rates': {
                'mccc': float(rates['mccc']),
                'fuel': float(rates['fuel']),
                'gas': float(rates['gas'])
            },
            'rates_per_min': {
                'mccc': float(rates['mccc']) * 60.0,
                'fuel': float(rates['fuel']) * 60.0,
                'gas': float(rates['gas']) * 60.0,
            },
            'is_host': is_host,
            'fee_rate': float(FEE_RATE)
        }
        
    except Exception as e:
        current_app.logger.warning("Error getting viewer resource status: %s", e)
        return {
            'is_active': False,
            'joined_at': None,
            'session_duration_seconds': 0,
            'total_watch_time': 0,
            'accumulated_mccc': 0,
            'accumulated_fuel': 0,
            'accumulated_gas': 0,
            'current_rates': {'mccc': 0, 'fuel': 0, 'gas': 0},
            'is_host': False,
            'error': str(e),
        }


def get_session_economics_summary(session_id: int) -> Dict[str, Any]:
    """
    Get a comprehensive economics summary for a live session.
    """
    empty = {
        'session_id': session_id,
        'current_viewers': 0,
        'total_viewers': 0,
        'total_mccc_generated': 0.0,
        'total_fuel_generated': 0.0,
        'total_gas_generated': 0.0,
        'avg_mccc_rate': 0.0,
        'avg_fuel_rate': 0.0,
        'avg_gas_rate': 0.0,
        'session_active': False,
    }

    try:
        session = LiveSession.query.get(session_id)
        if not session:
            return empty

        active_viewers = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            is_active=True
        ).count()

        total_viewers = LiveSessionViewerResource.query.filter_by(
            session_id=session_id
        ).count()

        totals = db.session.query(
            func.coalesce(func.sum(LiveSessionViewerResource.mccc_earned), 0),
            func.coalesce(func.sum(LiveSessionViewerResource.fuel_earned), 0),
            func.coalesce(func.sum(LiveSessionViewerResource.gas_burned), 0),
        ).filter(
            LiveSessionViewerResource.session_id == session_id
        ).one()

        total_mccc_generated = float(totals[0] or 0)
        total_fuel_generated = float(totals[1] or 0)
        total_gas_generated = float(totals[2] or 0)

        watch_totals = db.session.query(
            func.coalesce(func.sum(LiveSessionViewerResource.total_watch_time), 0),
        ).filter(
            LiveSessionViewerResource.session_id == session_id
        ).scalar()
        total_watch_time_seconds = float(watch_totals or 0)

        unique_viewers = (
            db.session.query(func.count(LiveSessionView.id))
            .filter(LiveSessionView.session_id == session_id)
            .scalar()
            or 0
        )

        sia_stats = db.session.query(
            func.count(LiveSessionTransaction.id),
            func.coalesce(func.sum(LiveSessionTransaction.mccc_delta), 0),
        ).filter(
            LiveSessionTransaction.session_id == session_id,
            LiveSessionTransaction.interaction_type == "interaction",
        ).one()
        total_sia_interactions = int(sia_stats[0] or 0)
        total_sia_mccc = float(sia_stats[1] or 0)

        viewer_rates = LIVE_SESSION_RATES["viewer"]
        rates_per_min = {
            "mccc": float(viewer_rates["mccc"]) * 60.0,
            "fuel": float(viewer_rates["fuel"]) * 60.0,
            "gas": float(viewer_rates["gas"]) * 60.0,
        }

        if active_viewers <= 0 and session.viewers_count:
            active_viewers = int(session.viewers_count or 0)

        avg_mccc_rate = rates_per_min["mccc"]
        avg_fuel_rate = rates_per_min["fuel"]
        avg_gas_rate = rates_per_min["gas"]

        return {
            'session_id': session_id,
            'current_viewers': active_viewers,
            'total_viewers': max(total_viewers, unique_viewers),
            'unique_viewers': unique_viewers,
            'total_mccc_generated': total_mccc_generated,
            'total_fuel_generated': total_fuel_generated,
            'total_gas_generated': total_gas_generated,
            'total_watch_time_seconds': total_watch_time_seconds,
            'total_sia_interactions': total_sia_interactions,
            'total_sia_mccc': total_sia_mccc,
            'avg_mccc_rate': avg_mccc_rate,
            'avg_fuel_rate': avg_fuel_rate,
            'avg_gas_rate': avg_gas_rate,
            'viewer_rates_per_min': rates_per_min,
            'fee_rate': float(FEE_RATE),
            'session_active': bool(session.is_active),
            'session_started_at': (
                session.start_time.isoformat()
                if hasattr(session.start_time, 'isoformat')
                else str(session.start_time)
                if session.start_time
                else None
            ),
        }

    except Exception as e:
        try:
            current_app.logger.warning("Error getting session economics summary: %s", e)
        except Exception:
            print(f"Error getting session economics summary: {e}")
        return {**empty, 'error': str(e)}


def get_emoji_for_transaction(transaction_type: str) -> str:
    """Get appropriate emoji for transaction type"""
    emoji_map = {
        'interaction': '💝',
        'watch_time': '⏱️',
        'host_generation': '🎯',
        'session_start': '🎥',
        'session_end': '📊',
        'viewer_join': '👋',
        'viewer_leave': '👋'
    }
    return emoji_map.get(transaction_type, '📄')
