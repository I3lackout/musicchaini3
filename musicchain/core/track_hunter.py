"""
Track Hunter — reward users who follow emerging tracks before they boom.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

HUNTER_FACTOR = Decimal('0.0001')
MIN_RANK_GAIN_FOR_REWARD = 5


def record_hunter_position(
    session,
    user_id: int,
    track_id: int,
    entered_rank: int,
    entered_weight: float,
) -> Optional[Dict[str, Any]]:
    """Create hunter position on first follow (idempotent per user/track)."""
    from blockchain_models import TrackHunterPosition

    existing = session.query(TrackHunterPosition).filter_by(
        user_id=user_id,
        track_id=track_id,
    ).first()
    if existing:
        return None

    pos = TrackHunterPosition(
        user_id=user_id,
        track_id=track_id,
        entered_rank=max(1, int(entered_rank)),
        entered_weight=float(entered_weight or 0),
        best_rank_seen=max(1, int(entered_rank)),
    )
    session.add(pos)
    session.flush()
    return pos.to_dict()


def evaluate_hunter_reward(
    entered_rank: int,
    current_rank: int,
) -> Decimal:
    """Reward proportional to rank climb since entry."""
    rank_gain = int(entered_rank) - int(current_rank)
    if rank_gain < MIN_RANK_GAIN_FOR_REWARD:
        return Decimal('0')
    return Decimal(str(rank_gain)) * HUNTER_FACTOR


def update_hunter_positions_for_rankings(
    session,
    ranked_tracks: List[Dict[str, Any]],
) -> int:
    """
    Batch-update pending hunter rewards from current Live-313 rankings.
    ranked_tracks: list of {track_id, rank, weight_score}
    """
    from blockchain_models import TrackHunterPosition

    rank_by_track = {int(t['track_id']): int(t['rank']) for t in ranked_tracks}
    if not rank_by_track:
        return 0

    positions = session.query(TrackHunterPosition).filter(
        TrackHunterPosition.track_id.in_(list(rank_by_track.keys()))
    ).all()

    now = datetime.now(timezone.utc)
    updated = 0
    for pos in positions:
        current_rank = rank_by_track.get(pos.track_id)
        if current_rank is None:
            continue
        if pos.best_rank_seen is None or current_rank < pos.best_rank_seen:
            pos.best_rank_seen = current_rank
        pending = evaluate_hunter_reward(pos.entered_rank, current_rank)
        pos.reward_pending_mccc = pending
        pos.last_evaluated_at = now
        updated += 1
    return updated


def claim_hunter_reward(session, user_id: int, track_id: int) -> Dict[str, Any]:
    """Credit pending hunter MCCC to user balance."""
    from blockchain_models import Track, TrackHunterPosition, User

    pos = session.query(TrackHunterPosition).filter_by(
        user_id=user_id,
        track_id=track_id,
    ).first()
    if not pos:
        return {'ok': False, 'error': 'No hunter position'}

    pending = Decimal(str(pos.reward_pending_mccc or 0))
    if pending <= 0:
        return {'ok': False, 'error': 'No pending hunter reward'}

    user = session.get(User, user_id)
    if not user:
        return {'ok': False, 'error': 'User not found'}

    user.mccc_balance = float(Decimal(str(user.mccc_balance or 0)) + pending)
    pos.reward_mccc_claimed = Decimal(str(pos.reward_mccc_claimed or 0)) + pending
    pos.reward_pending_mccc = Decimal('0')
    return {
        'ok': True,
        'claimed_mccc': float(pending),
        'entered_rank': pos.entered_rank,
        'best_rank_seen': pos.best_rank_seen,
    }
