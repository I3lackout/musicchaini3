"""
Track Follow → Resonance → Crystal charge system.

103 weighted follow points → 1 activatable resonance crystal (charge).
Follows create boost opportunities, not large direct MCCC mints.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

RESONANCE_THRESHOLD = 103
FOLLOW_POINTS_NORMAL = 1
FOLLOW_POINTS_PREMIUM = 2
FOLLOW_POINTS_CREATOR = 3
FOLLOW_POINTS_VALIDATOR = 5

# Active boost when creator activates a crystal
CRYSTAL_ATTRACTION_BONUS = 0.03
CRYSTAL_PRESSURE_BONUS = 0.02
CRYSTAL_DURATION_HOURS = 24


def follow_points_for_user(user) -> int:
    """Weighted follow points based on follower profile."""
    if user is None:
        return FOLLOW_POINTS_NORMAL

    tier = (getattr(user, 'tier', '') or '').lower()
    validator_tiers = {'diamond', 'emerald', 'saphir', 'pearl', 'platinum'}
    premium_tiers = {'gold', 'silver', 'bronze'} | validator_tiers

    if getattr(user, 'is_admin', False) or tier in validator_tiers:
        return FOLLOW_POINTS_VALIDATOR
    if (getattr(user, 'total_uploads', 0) or 0) > 0:
        return FOLLOW_POINTS_CREATOR
    if tier in premium_tiers:
        return FOLLOW_POINTS_PREMIUM
    return FOLLOW_POINTS_NORMAL


def get_or_create_resonance(session, track_id: int, creator_id: int):
    from blockchain_models import TrackFollowResonance

    row = session.query(TrackFollowResonance).filter_by(track_id=track_id).first()
    if row:
        return row
    row = TrackFollowResonance(
        track_id=track_id,
        creator_id=creator_id,
        resonance_points=0,
        charges_available=0,
    )
    session.add(row)
    session.flush()
    return row


def apply_follow_resonance(
    session,
    track,
    follower_user,
    *,
    points: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Increment resonance on follow; mint crystals when threshold crossed.
    Returns summary dict for API / flash messages.
    """
    from blockchain_models import TrackFollowResonance

    pts = points if points is not None else follow_points_for_user(follower_user)
    resonance = get_or_create_resonance(session, track.id, track.user_id)
    resonance.resonance_points = int(resonance.resonance_points or 0) + pts
    crystals_gained = 0

    while resonance.resonance_points >= RESONANCE_THRESHOLD:
        resonance.resonance_points -= RESONANCE_THRESHOLD
        resonance.charges_available = int(resonance.charges_available or 0) + 1
        crystals_gained += 1

    resonance.updated_at = datetime.now(timezone.utc)
    return {
        'points_added': pts,
        'resonance_points': int(resonance.resonance_points),
        'charges_available': int(resonance.charges_available),
        'crystals_gained': crystals_gained,
        'progress_to_next': int(resonance.resonance_points) % RESONANCE_THRESHOLD,
        'threshold': RESONANCE_THRESHOLD,
    }


def activate_resonance_charges(
    session,
    track_id: int,
    creator_id: int,
    count: int = 1,
) -> Dict[str, Any]:
    """Creator activates stored crystals — applies TFPS-style field boost metadata."""
    from blockchain_models import TrackFollowResonance

    if count < 1:
        return {'ok': False, 'error': 'count must be >= 1'}

    resonance = session.query(TrackFollowResonance).filter_by(
        track_id=track_id,
        creator_id=creator_id,
    ).first()
    if not resonance or int(resonance.charges_available or 0) < count:
        return {'ok': False, 'error': 'Not enough resonance crystals'}

    now = datetime.utcnow()
    if resonance.last_activation:
        elapsed = (now - resonance.last_activation).total_seconds()
        if elapsed < 3600:
            return {'ok': False, 'error': 'Activation cooldown — wait before stacking again'}

    resonance.charges_available -= count
    resonance.charges_activated_total = int(resonance.charges_activated_total or 0) + count
    resonance.last_activation = now
    resonance.updated_at = now

    duration_hours = CRYSTAL_DURATION_HOURS * count
    return {
        'ok': True,
        'activated': count,
        'charges_remaining': int(resonance.charges_available),
        'attraction_bonus': CRYSTAL_ATTRACTION_BONUS * count,
        'pressure_bonus': CRYSTAL_PRESSURE_BONUS * count,
        'duration_hours': duration_hours,
        'expires_at': (now + timedelta(hours=duration_hours)).isoformat(),
    }
