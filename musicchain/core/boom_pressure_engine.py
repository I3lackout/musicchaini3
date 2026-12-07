"""
Boom Pressure & Glow Engine — attention physics layer.

Interactions feed a nonlinear pressure field → heat state, glow intensity,
and micro MCCC burst bonuses for hot/viral tracks.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

INTERACTION_BASE: Dict[str, float] = {
    'play': 0.01,
    'like': 0.15,
    'follow': 0.35,
    'share': 0.55,
    'repeat': 0.08,
    'boost': 0.28,
    'comment': 0.12,
    'download': 0.55,
}

HEAT_DORMANT_MAX = 5.0
HEAT_EMERGING_MAX = 25.0
HEAT_HOT_MAX = 80.0

PRESSURE_NONLINEAR_EXP = 0.6
GLOW_PRESSURE_DIVISOR = 100.0
GLOW_MOMENTUM_FACTOR = 2.5

VIRAL_MCCC_FACTOR = 0.0000008
HOT_MCCC_FACTOR = 0.0000002


def calculate_pressure_mccc_bonus(state) -> float:
    heat = (state.heat_state or 'dormant').lower()
    pressure = float(state.pressure or 0)
    if heat == 'viral':
        return VIRAL_MCCC_FACTOR * pressure
    if heat == 'hot':
        return HOT_MCCC_FACTOR * pressure
    return 0.0


def update_heat_and_glow(state) -> None:
    p = float(state.pressure or 0)
    if p < HEAT_DORMANT_MAX:
        state.heat_state = 'dormant'
    elif p < HEAT_EMERGING_MAX:
        state.heat_state = 'emerging'
    elif p < HEAT_HOT_MAX:
        state.heat_state = 'hot'
    else:
        state.heat_state = 'viral'

    momentum = float(state.momentum or 0)
    state.glow_intensity = min(
        1.0,
        (p / GLOW_PRESSURE_DIVISOR) + (momentum * GLOW_MOMENTUM_FACTOR),
    )


def get_or_create_pressure_state(session, track_id: int):
    from blockchain_models import TrackPressureState

    state = session.query(TrackPressureState).filter_by(track_id=track_id).first()
    if state:
        return state
    state = TrackPressureState(track_id=track_id)
    session.add(state)
    session.flush()
    return state


def apply_interaction_pressure(
    session,
    track_id: int,
    event_type: str,
    *,
    creator_user=None,
    apply_mccc_bonus: bool = True,
) -> Dict[str, Any]:
    """
    Core engine hook — call from likes, follows, plays, etc.
    Does not commit; caller owns the transaction.
    """
    from blockchain_models import Track

    event_key = (event_type or 'play').lower()
    if event_key == 'download':
        event_key = 'share'

    base = INTERACTION_BASE.get(event_key, INTERACTION_BASE['play'])
    state = get_or_create_pressure_state(session, int(track_id))

    pressure_before = float(state.pressure or 0)
    nonlinear = 1.0 + (max(pressure_before, 0.0) ** PRESSURE_NONLINEAR_EXP)
    boost = base * nonlinear

    state.pressure = pressure_before + boost
    state.momentum = boost
    state.last_update = datetime.utcnow()
    update_heat_and_glow(state)

    bonus_applied = 0.0
    if apply_mccc_bonus:
        bonus = calculate_pressure_mccc_bonus(state)
        if bonus > 0:
            if creator_user is None:
                track = session.get(Track, int(track_id))
                if track:
                    from blockchain_models import User
                    creator_user = session.get(User, track.user_id)
            if creator_user is not None:
                creator_user.mccc_balance = float(creator_user.mccc_balance or 0) + bonus
                state.pressure_mccc_emitted = float(state.pressure_mccc_emitted or 0) + bonus
                bonus_applied = bonus

    session.flush()
    payload = state.to_api_dict()
    payload['boost_applied'] = round(boost, 8)
    payload['mccc_bonus_applied'] = bonus_applied

    try:
        from musicchain.core.neural_economy_layer import neural_economy_hook
        nel = neural_economy_hook(
            session,
            int(track_id),
            event_key,
            creator_user=creator_user,
            pressure_delta=boost,
        )
        if nel:
            payload['neural_economy'] = nel
    except Exception:
        pass

    return payload


def boom_pressure_hook(
    session,
    track_id: int,
    event_type: str,
    *,
    creator_user=None,
    apply_mccc_bonus: bool = True,
) -> Optional[Dict[str, Any]]:
    """Safe wrapper for route handlers — never raises."""
    try:
        return apply_interaction_pressure(
            session,
            track_id,
            event_type,
            creator_user=creator_user,
            apply_mccc_bonus=apply_mccc_bonus,
        )
    except Exception as exc:
        logger.warning('Boom pressure hook failed track=%s event=%s: %s', track_id, event_type, exc)
        return None


def enrich_track_dict_with_boom_pressure(session, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Attach boom pressure fields to a live-313 track row."""
    from blockchain_models import TrackPressureState

    tid = entry.get('track_id')
    if not tid:
        return entry
    state = session.query(TrackPressureState).filter_by(track_id=int(tid)).first()
    if not state:
        entry['boom_pressure'] = 0.0
        entry['boom_momentum'] = 0.0
        entry['boom_heat'] = 'dormant'
        entry['boom_glow'] = 0.0
        return entry
    entry.update({
        'boom_pressure': round(float(state.pressure or 0), 4),
        'boom_momentum': round(float(state.momentum or 0), 6),
        'boom_heat': state.heat_state or 'dormant',
        'boom_glow': round(float(state.glow_intensity or 0), 4),
    })
    return entry


def enrich_track_list_with_boom_pressure(session, entries: list) -> list:
    if not entries:
        return entries
    from blockchain_models import TrackPressureState

    ids = [int(e['track_id']) for e in entries if e.get('track_id')]
    if not ids:
        return entries
    states = {
        int(s.track_id): s
        for s in session.query(TrackPressureState).filter(TrackPressureState.track_id.in_(ids)).all()
    }
    for entry in entries:
        tid = int(entry.get('track_id') or 0)
        state = states.get(tid)
        if not state:
            entry['boom_pressure'] = 0.0
            entry['boom_momentum'] = 0.0
            entry['boom_heat'] = 'dormant'
            entry['boom_glow'] = 0.0
            continue
        entry['boom_pressure'] = round(float(state.pressure or 0), 4)
        entry['boom_momentum'] = round(float(state.momentum or 0), 6)
        entry['boom_heat'] = state.heat_state or 'dormant'
        entry['boom_glow'] = round(float(state.glow_intensity or 0), 4)
    return entries
