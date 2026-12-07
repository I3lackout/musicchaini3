"""
Tier and Multiplier Functions Module
# Moved from app.py during refactoring - lines ~4249-4400
Contains user tier management and multiplier calculation functions
"""

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import Optional
import hashlib
import json

from flask import current_app

try:
    from critical_fixes import add_musicchain_balance_safely
except ImportError:
    add_musicchain_balance_safely = None

try:
    from helpers_complete import safe_decimal
except ImportError:
    try:
        from routes.helpers.helpers import safe_decimal
    except ImportError:
        from helpers import safe_decimal

try:
    from routes.constants.constants import (
        TIER_MULTIPLIERS,
        TIER_FLAG_FIELDS,
        IRON_TIER_STUB,
        MCCC_PER_SEC,
        FUEL_PER_SEC,
        GAS_PER_SEC,
        MCCC_PER_LIKE,
        FUEL_PER_LIKE,
        GAS_PER_LIKE,
        MCCC_PER_BOOST,
        FUEL_PER_BOOST,
        GAS_PER_BOOST,
        MCCC_PER_COMMENT,
        FUEL_PER_COMMENT,
        GAS_PER_COMMENT,
        MCCC_PER_DOWNLOAD,
        FUEL_PER_DOWNLOAD,
        GAS_PER_DOWNLOAD,
        MCCC_PER_TRACK_FOLLOW,
        FUEL_PER_TRACK_FOLLOW,
        GAS_PER_TRACK_FOLLOW,
        LIVE_SESSION_CREATE_BASE,
    )
except ImportError:
    from routes.constants.constants import (
        TIER_MULTIPLIERS,
        TIER_FLAG_FIELDS,
        IRON_TIER_STUB,
        MCCC_PER_SEC,
        FUEL_PER_SEC,
        GAS_PER_SEC,
        MCCC_PER_LIKE,
        FUEL_PER_LIKE,
        GAS_PER_LIKE,
        MCCC_PER_BOOST,
        FUEL_PER_BOOST,
        GAS_PER_BOOST,
        MCCC_PER_COMMENT,
        FUEL_PER_COMMENT,
        GAS_PER_COMMENT,
        MCCC_PER_DOWNLOAD,
        FUEL_PER_DOWNLOAD,
        GAS_PER_DOWNLOAD,
        MCCC_PER_TRACK_FOLLOW,
        FUEL_PER_TRACK_FOLLOW,
        GAS_PER_TRACK_FOLLOW,
        LIVE_SESSION_CREATE_BASE,
    )

MCCC_PER_Like = MCCC_PER_LIKE
FUEL_PER_Like = FUEL_PER_LIKE
GAS_PER_Like = GAS_PER_LIKE
MCCC_PER_Boost = MCCC_PER_BOOST
FUEL_PER_Boost = FUEL_PER_BOOST
GAS_PER_Boost = GAS_PER_BOOST
MCCC_PER_Comment = MCCC_PER_COMMENT
FUEL_PER_Comment = FUEL_PER_COMMENT
GAS_PER_Comment = GAS_PER_COMMENT
MCCC_PER_Download = MCCC_PER_DOWNLOAD
FUEL_PER_Download = FUEL_PER_DOWNLOAD
GAS_PER_Download = GAS_PER_DOWNLOAD
MCCC_PER_TrackFollow = MCCC_PER_TRACK_FOLLOW
FUEL_PER_TrackFollow = FUEL_PER_TRACK_FOLLOW
GAS_PER_TrackFollow = GAS_PER_TRACK_FOLLOW


def normalize_tier_name(tier: Optional[str]) -> str:
    """
    Normalize tier name to standard format
    # Moved from app.py during refactoring - lines ~4249-4255
    """
    if not tier:
        return "Iron"
    raw = str(tier).strip().replace("-User", "")
    # Remove common prefixes/suffixes and normalize case
    normalized = raw.replace("tier_", "").replace("_tier", "").title()
    return normalized if normalized in TIER_MULTIPLIERS else "Iron"


def to_utc(dt: datetime) -> datetime:
    """
    Convert datetime to UTC timezone
    # Moved from app.py during refactoring - lines ~4258-4261
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def resolve_tier(user, at: Optional[datetime] = None) -> str:
    """
    Resolve user's effective tier at a given time
    # Moved from app.py during refactoring - lines ~4264-4308
    """
    if not user:
        return "Iron"

    # Historical lookups use saved transition snapshots when available.
    if at is not None:
        history = getattr(user, 'tier_history', None)
        transitions = history.get('transitions', []) if isinstance(history, dict) else history
        if isinstance(transitions, list):
            parsed = []
            for item in transitions:
                if not isinstance(item, dict) or not item.get('effective_at'):
                    continue
                try:
                    parsed.append((to_utc(datetime.fromisoformat(item['effective_at'])), item))
                except (TypeError, ValueError):
                    continue
            if parsed:
                parsed.sort(key=lambda pair: pair[0])
                requested_at = to_utc(at)
                first = parsed[0][1]
                resolved = normalize_tier_name(first.get('from_tier')) if first.get('from_tier') else None
                for effective, item in parsed:
                    if effective > requested_at:
                        break
                    resolved = normalize_tier_name(item.get('to_tier') or item.get('tier'))
                if resolved:
                    return resolved
    
    # Check if user has explicit non-default tier attribute
    if hasattr(user, 'tier') and user.tier:
        tier_name = normalize_tier_name(user.tier)
        if tier_name != "Iron":
            return tier_name
    
    # Check membership boolean flags (highest tier wins)
    membership_tiers = [
        'pearl', 'saphir', 'diamond', 'emerald', 'platinum',
        'gold', 'silver', 'bronze',
    ]
    for tier_name in membership_tiers:
        field_name = f"membership_{tier_name}"
        if hasattr(user, field_name) and getattr(user, field_name, False):
            return tier_name.title()

    # Fall back to user.badge when tier is unset or still at default Iron
    if hasattr(user, 'badge') and user.badge:
        badge_tier = normalize_tier_name(user.badge)
        if badge_tier != "Iron":
            return badge_tier
    
    # Default to Iron tier
    return "Iron"


def set_membership_flags(user, tier: str):
    """
    Ensure the boolean membership_* flags reflect the active tier
    # Moved from app.py during refactoring - lines ~4311-4319
    """
    if not user:
        return
    
    normalized = normalize_tier_name(tier)
    for tier_name, field in TIER_FLAG_FIELDS.items():
        if hasattr(user, field):
            setattr(user, field, tier_name == normalized)


def record_tier_upgrade(user, new_tier: str, when: Optional[datetime] = None, previous_tier: Optional[str] = None, costs: Optional[dict] = None):
    """Append a hash-linked membership transition snapshot to the user's history."""
    if not user:
        return
    
    if when is None:
        when = datetime.now(timezone.utc)
    
    normalized_new = normalize_tier_name(new_tier)
    
    current_history = getattr(user, 'tier_history', None)
    if isinstance(current_history, dict):
        legacy = current_history.get('legacy', current_history if 'transitions' not in current_history else None)
        transitions = list(current_history.get('transitions') or [])
    elif isinstance(current_history, list):
        legacy, transitions = None, list(current_history)
    else:
        legacy, transitions = None, []

    old_tier = normalize_tier_name(previous_tier or getattr(user, 'tier', None) or getattr(user, 'badge', None))
    if old_tier == normalized_new:
        return
    previous_hash = next((item.get('snapshot_hash') for item in reversed(transitions)
                          if isinstance(item, dict) and item.get('snapshot_hash')), None)
    payload = {
        'snapshot_version': 1,
        'type': 'membership_transition',
        'from_tier': old_tier,
        'to_tier': normalized_new,
        'effective_at': to_utc(when).isoformat(),
        'membership_version': 'membership-tier-v1',
        'calculation_version': 'tier-multipliers-v1',
        'upgrade_costs': {str(key): float(value or 0) for key, value in (costs or {}).items()},
        'previous_snapshot_hash': previous_hash,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'))
    payload['snapshot_hash'] = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    payload['snapshot_id'] = payload['snapshot_hash'][:24]
    transitions.append(payload)
    user.tier_history = {'legacy': legacy, 'transitions': transitions} if legacy is not None else transitions


def get_tier_transition_snapshots(user):
    """Return saved transition records with hash-chain verification metadata."""
    history = getattr(user, 'tier_history', None)
    transitions = history.get('transitions', []) if isinstance(history, dict) else history
    if not isinstance(transitions, list):
        return []
    result = []
    previous_hash = None
    for item in transitions:
        if not isinstance(item, dict) or item.get('type') != 'membership_transition':
            continue
        payload = {key: value for key, value in item.items() if key not in ('snapshot_hash', 'snapshot_id')}
        canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'))
        expected = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
        valid = item.get('snapshot_hash') == expected and item.get('previous_snapshot_hash') == previous_hash
        result.append({**item, 'integrity_valid': valid})
        previous_hash = item.get('snapshot_hash')
    return result


def apply_user_tier(user, new_tier: str, when: Optional[datetime] = None):
    """
    Apply new tier to user and update related attributes
    # Moved from app.py during refactoring - lines ~4339-4353
    """
    if not user:
        return
    
    normalized_new = normalize_tier_name(new_tier)
    current_tier = resolve_tier(user)
    
    if normalized_new != current_tier:
        # Update tier attribute
        if hasattr(user, 'tier'):
            user.tier = normalized_new
        
        # Update membership flags
        set_membership_flags(user, normalized_new)
        
        # Record upgrade
        record_tier_upgrade(user, normalized_new, when, previous_tier=current_tier)


def get_tier_multipliers(user, as_of: Optional[datetime] = None):
    """
    Return tuple (mccc_mult, pia_tia_mult, fuel_mult, gas_mult) for the user's tier
    # Moved from app.py during refactoring - lines ~4356-4359
    """
    tier = resolve_tier(user, as_of)
    return TIER_MULTIPLIERS.get(tier, TIER_MULTIPLIERS["Iron"])


def split_mults(user, as_of: Optional[datetime] = None):
    """
    Split multipliers into individual gain/cost components
    # Moved from app.py during refactoring - lines ~4361-4396
    """
    tier = resolve_tier(user, as_of)
    tier = normalize_tier_name(tier)
    if tier not in TIER_MULTIPLIERS:
        tier = "Iron"

    mccc_mult, _pia_mult, _tia_mult, fuel_mult, gas_mult = TIER_MULTIPLIERS.get(
        tier, TIER_MULTIPLIERS["Iron"]
    )
    fuel_cost_discount = {
        "Iron": 1.00,
        "Bronze": 0.96,
        "Silver": 0.92,
        "Gold": 0.88,
        "Platinum": 0.84,
        "Emerald": 0.80,
        "Diamond": 0.76,
        "Saphir": 0.72,
        "Pearl": 0.68,
    }
    gas_cost_discount = {
        "Iron": 1.00,
        "Bronze": 0.97,
        "Silver": 0.94,
        "Gold": 0.90,
        "Platinum": 0.86,
        "Emerald": 0.82,
        "Diamond": 0.78,
        "Saphir": 0.74,
        "Pearl": 0.70,
    }
    return {
        "mccc_gain": mccc_mult,
        "fuel_gain": fuel_mult,
        "fuel_cost": fuel_cost_discount.get(tier, 1.0),
        "gas_gain": gas_mult,
        "gas_cost": gas_cost_discount.get(tier, 1.0),
    }


def apply_mult(value, gain_mult, cost_mult):
    """
    Apply multiplier to value, using gain_mult for positive values, cost_mult for negative
    # Moved from app.py during refactoring - lines ~4399-4408
    """
    value = safe_decimal(value)
    gain_mult = safe_decimal(gain_mult)
    cost_mult = safe_decimal(cost_mult)
    
    if value >= 0:
        return value * gain_mult
    else:
        return value * cost_mult


def calculate_live_session_creation_rewards(host):
    """Compute tier-aware resource flow when a creator launches a live session."""
    host_mults = split_mults(host)
    base_creator = LIVE_SESSION_CREATE_BASE["creator"]
    creator_rewards = {
        "mccc": float(base_creator["mccc"]) * host_mults["mccc_gain"],
        "fuel": float(
            apply_mult(
                float(base_creator["fuel"]),
                host_mults["fuel_gain"],
                host_mults["fuel_cost"],
            )
        ),
        "gas": float(
            apply_mult(
                float(base_creator["gas"]),
                host_mults["gas_gain"],
                host_mults["gas_cost"],
            )
        ),
    }
    chain_base = LIVE_SESSION_CREATE_BASE["chain"]
    chain_rewards = {resource: float(value) for resource, value in chain_base.items()}
    return {"creator": creator_rewards, "chain": chain_rewards}

IRON_MULTS = split_mults(IRON_TIER_STUB)
IRON_MCCC_MULT = IRON_MULTS["mccc_gain"]
MAX_MCCC_MULT = max(values[0] for values in TIER_MULTIPLIERS.values())


def scale_value_for_tier(user, min_value: float, max_value: float) -> float:
    """Scale a base value between min_value and max_value according to the user's tier."""
    if max_value <= min_value:
        return min_value

    mults = split_mults(user or IRON_TIER_STUB)
    tier_mult = mults["mccc_gain"]

    if MAX_MCCC_MULT == IRON_MCCC_MULT:
        normalized = 0.0
    else:
        normalized = (tier_mult - IRON_MCCC_MULT) / (MAX_MCCC_MULT - IRON_MCCC_MULT)
        normalized = max(0.0, min(1.0, normalized))

    return min_value + (max_value - min_value) * normalized


STATIC_RATE_MAP = {
    "SEC": (MCCC_PER_SEC, FUEL_PER_SEC, GAS_PER_SEC),
    "Like": (MCCC_PER_Like, FUEL_PER_Like, GAS_PER_Like),
    "Boost": (MCCC_PER_Boost, FUEL_PER_Boost, GAS_PER_Boost),
    "Comment": (MCCC_PER_Comment, FUEL_PER_Comment, GAS_PER_Comment),
    "Download": (MCCC_PER_Download, FUEL_PER_Download, GAS_PER_Download),
    "TrackFollow": (MCCC_PER_TrackFollow, FUEL_PER_TrackFollow, GAS_PER_TrackFollow),
}

ADJUSTABLE_ACTION_BOUNDS = {
    "Download": (0.231, 0.333),
    "TrackFollow": (0.025, 0.052),
}


def resolve_action_rates(action_type: str, listener=None, creator=None):
    rates = STATIC_RATE_MAP.get(action_type)
    if rates is None:
        return None
    if action_type == "SEC":
        try:
            from musicchain.economics.economic_policy import apply_policy_to_sec_rates

            return apply_policy_to_sec_rates(rates)
        except Exception:
            return rates
    return rates

def calculate_resource_gain(action_type: str, play_seconds: float, listener, creator, action_time: Optional[datetime] = None, *, apply_current_policy: bool = True):
    """
    Compute all per-action resource flows (MCCC, Fuel, Gas)
    with tier multipliers applied for both listener and creator.

    :param action_type: One of ["SEC", "Like", "Boost", "Comment", "Download", "TrackFollow"]
    :param play_seconds: Duration (in seconds) for playtime-based actions, else 1
    :param listener: User object
    :param creator: User object
    :return: dict {listener, creator, chain} with MCCC/Fuel/Gas values
    """

    listener_mults = split_mults(listener, action_time)
    creator_mults = split_mults(creator, action_time)

    rates = resolve_action_rates(action_type, listener, creator) if apply_current_policy else STATIC_RATE_MAP.get(action_type)
    if rates is None:
        raise ValueError(f"Unknown action_type: {action_type}")

    mccc_rate, fuel_rate, gas_rate = rates

    # Multiply base constants × seconds (or 1 for static actions) × tier multiplier
    factor = safe_decimal(play_seconds if action_type == "SEC" else 1)
    if action_type == "Boost":
        try:
            factor = safe_decimal(max(1, int(play_seconds or 1)))
        except (TypeError, ValueError):
            factor = Decimal("1")

    
    chain_mccc = safe_decimal(mccc_rate['chain']) * factor
    chain_fuel = safe_decimal(fuel_rate['chain']) * factor
    chain_gas  = safe_decimal(gas_rate['chain']) * factor

    result = {
        "listener": {
            "mccc": safe_decimal(mccc_rate['listener']) * factor * safe_decimal(listener_mults['mccc_gain']),
            "fuel": apply_mult(safe_decimal(fuel_rate['listener']) * factor, safe_decimal(listener_mults['fuel_gain']), safe_decimal(listener_mults['fuel_cost'])),
            "gas":  apply_mult(safe_decimal(gas_rate['listener']) * factor,  safe_decimal(listener_mults['gas_gain']),  safe_decimal(listener_mults['gas_cost'])),
        },
        "creator": {
            "mccc": safe_decimal(mccc_rate['creator']) * factor * safe_decimal(creator_mults['mccc_gain']),
            "fuel": apply_mult(safe_decimal(fuel_rate['creator']) * factor, safe_decimal(creator_mults['fuel_gain']), safe_decimal(creator_mults['fuel_cost'])),
            "gas":  apply_mult(safe_decimal(gas_rate['creator']) * factor,  safe_decimal(creator_mults['gas_gain']),  safe_decimal(creator_mults['gas_cost'])),
        },
        "chain": {
            "mccc": chain_mccc,
            "fuel": chain_fuel,
            "gas": chain_gas,
        },
    }
    for role in ("listener", "creator", "chain"):
        result[role].setdefault("itc", Decimal('0'))

    bounds = ADJUSTABLE_ACTION_BOUNDS.get(action_type)
    if bounds:
        min_mccc, max_mccc = bounds
        min_mccc_d = safe_decimal(min_mccc)
        max_mccc_d = safe_decimal(max_mccc)

        creator_mult_d = safe_decimal(creator_mults["mccc_gain"])
        listener_mult_raw = listener_mults["mccc_gain"] or IRON_MCCC_MULT
        listener_mult_d = safe_decimal(listener_mult_raw)
        ratio_d = (creator_mult_d / listener_mult_d) if listener_mult_d else Decimal("1")

        base_scaled_d = safe_decimal(scale_value_for_tier(creator, min_mccc, max_mccc)) * factor
        adjusted_d = base_scaled_d * ratio_d

        if adjusted_d < min_mccc_d:
            adjusted_d = min_mccc_d
        elif adjusted_d > max_mccc_d:
            adjusted_d = max_mccc_d

        result["creator"]["mccc"] = adjusted_d
        result["listener"]["mccc"] = -adjusted_d

    return result

def apply_rewards(rewards, listener, creator, musicchain):
    """Add rewards to each entity's balance safely."""
    # Apply listener rewards safely
    for resource in ["mccc", "fuel", "gas"]:
        amount = rewards["listener"].get(resource, 0)
        if amount != 0:
            # Check if acting as MusicChain - if so, use MusicChain balances
            from flask import session
            if session.get('acting_as') and session['acting_as'].get('acting_as_user_id') == 3:
                # Deduct negative amounts from MusicChain, add positive amounts to MusicChain
                if amount < 0:
                    if musicchain:
                        musicchain_field = f"musicchain_balance_{resource}"
                        current = safe_decimal(getattr(musicchain, musicchain_field, 0))
                        setattr(
                            musicchain,
                            musicchain_field,
                            current - safe_decimal(abs(amount)),
                        )
                else:
                    # Add positive amounts to MusicChain
                    if musicchain:
                        musicchain_field = f"musicchain_balance_{resource}"
                        current = safe_decimal(getattr(musicchain, musicchain_field, 0))
                        setattr(musicchain, musicchain_field, current + safe_decimal(amount))
            else:
                # Normal listener balance modification
                listener_field = f"{resource}_balance"
                current = safe_decimal(getattr(listener, listener_field, 0))
                setattr(listener, listener_field, current + safe_decimal(amount))
    
    # Apply creator rewards safely
    for resource in ["mccc", "fuel", "gas"]:
        amount = rewards["creator"].get(resource, 0)
        if amount != 0:
            creator_field = f"{resource}_balance"
            current = safe_decimal(getattr(creator, creator_field, 0))
            setattr(creator, creator_field, current + safe_decimal(amount))
    
    # Apply MusicChain rewards safely
    if musicchain:
        for resource in ["mccc", "fuel", "gas"]:
            amount = rewards["chain"].get(resource, 0)
            if amount > 0:
                if add_musicchain_balance_safely is None:
                    musicchain_field = f"musicchain_balance_{resource}"
                    current = safe_decimal(getattr(musicchain, musicchain_field, 0))
                    setattr(musicchain, musicchain_field, current + safe_decimal(amount))
                    continue
                success, msg, old_bal, new_bal = add_musicchain_balance_safely(resource, amount)
                if not success:
                    current_app.logger.error(
                        "Failed to add %s to MusicChain in apply_rewards: %s",
                        resource,
                        msg,
                    )
                    continue
        
        # Update interaction counter safely
        fuel_amount = rewards["chain"].get("fuel", 0)
        if fuel_amount > 0:
            old_interaction = safe_decimal(musicchain.musicchain_interaction or 0.0)
            new_interaction = old_interaction + safe_decimal(fuel_amount)
            musicchain.musicchain_interaction = new_interaction

def compute_track_reward_totals(track, session=None):
    """Aggregate tier-aware listener/creator/chain totals for a track."""
    from blockchain_models import (
        Commentings,
        Downloadings,
        TrackFollower,
        User,
        UserBoost,
        UserLike,
        UserListening,
        db,
    )

    if track is None:
        zero = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}
        return {
            'totals': {'listener': zero.copy(), 'creator': zero.copy(), 'chain': zero.copy()},
            'overall': zero.copy(),
            'overall_positive': zero.copy(),
            'breakdown': {},
        }

    session = session or db.session

    owner = getattr(track, "user", None)
    if owner is None and getattr(track, "user_id", None) is not None:
        owner = session.get(User, track.user_id)
    creator = owner or IRON_TIER_STUB

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "chain")

    def zero_role_dict():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    totals = zero_role_dict()
    breakdown = {}

    def safe_user(user):
        return user if isinstance(user, User) else IRON_TIER_STUB

    def accumulate(rewards, multiplier=1.0, key=None):
        if not rewards:
            return
        for role in roles:
            for token in tokens:
                amount = float(rewards[role][token]) * multiplier
                totals[role][token] += amount
                if key:
                    bucket = breakdown.setdefault(key, zero_role_dict())
                    bucket[role][token] += amount

    listening_rows = (
        session.query(UserListening)
        .filter_by(track_id=track.id)
        .all()
    )
    for row in listening_rows:
        play_seconds = float(row.playtime or 0.0)
        if play_seconds <= 0:
            continue
        listener = User.query.get(row.user_id)
        rewards = calculate_resource_gain("SEC", play_seconds, listener, creator)
        accumulate(rewards, key="listenings")

    like_rows = (
        session.query(UserLike)
        .filter_by(track_id=track.id)
        .all()
    )
    for row in like_rows:
        count = row.like_count or 1
        if count <= 0:
            continue
        listener = User.query.get(row.user_id)
        rewards = calculate_resource_gain("Like", 1, listener, creator)
        accumulate(rewards, multiplier=count, key="likes")

    boost_rows = (
        session.query(UserBoost)
        .filter_by(track_id=track.id)
        .all()
    )
    for row in boost_rows:
        count = row.boost_count or 1
        if count <= 0:
            continue
        listener = User.query.get(row.user_id)
        rewards = calculate_resource_gain("Boost", 1, listener, creator)
        accumulate(rewards, multiplier=count, key="boosts")

    follower_rows = (
        session.query(TrackFollower)
        .filter_by(track_id=track.id)
        .all()
    )
    for row in follower_rows:
        count = row.track_follower_count or row.count or 1
        if count <= 0:
            continue
        listener = safe_user(User.query.get(row.follower_id) or User.query.get(row.user_id))
        rewards = calculate_resource_gain("TrackFollow", 1, listener, creator)
        accumulate(rewards, multiplier=count, key="follows")

    download_rows = (
        session.query(Downloadings)
        .filter_by(track_id=track.id)
        .all()
    )
    for row in download_rows:
        count = row.download_count or 1
        if count <= 0:
            continue
        listener = User.query.get(row.user_id)
        rewards = calculate_resource_gain("Download", 1, listener, creator)
        accumulate(rewards, multiplier=count, key="downloads")

    comment_rows = (
        session.query(Commentings)
        .filter_by(track_id=track.id)
        .all()
    )
    for row in comment_rows:
        count = row.comment_count or row.count or 1
        if count <= 0:
            continue
        listener = User.query.get(row.user_id)
        rewards = calculate_resource_gain("Comment", 1, listener, creator)
        accumulate(rewards, multiplier=count, key="comments")

    overall = {
        token: totals["listener"][token] + totals["creator"][token] + totals["chain"][token]
        for token in tokens
    }

    overall_positive = {
        token: sum(max(totals[role][token], 0.0) for role in roles)
        for token in tokens
    }

    return {
        "totals": totals,
        "overall": overall,
        "overall_positive": overall_positive,
        "breakdown": breakdown,
    }
