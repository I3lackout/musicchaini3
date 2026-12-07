"""
MusicChain Neural Economy Layer (NEL) — full architecture.

Layer stack (bottom → top):
  L0 Event Ingress      — interaction hooks (play, like, follow, …)
  L1 Local Activation   — per-track neural node activation
  L2 Boom Coupling      — sync with TrackPressureState / glow field
  L3 Influence Graph    — cross-track propagation (artist/genre neighborhood)
  L4 Ghost Field        — phantom listener echo & latent attention
  L5 Decay Memory       — exponential decay tick (scheduler)
  L6 Economic Emission  — micro activation-linked MCCC (hot nodes only)
  L7 Observability      — API + Matrix / Live-313 enrichment

Sits above boom_pressure_engine and beside TFPS / Live-313 — does not replace them.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

NEL_VERSION = 1

# L1 — event → local activation delta
EVENT_ACTIVATION: Dict[str, float] = {
    'play': 0.012,
    'like': 0.09,
    'follow': 0.16,
    'boost': 0.12,
    'comment': 0.06,
    'share': 0.14,
    'download': 0.14,
    'repeat': 0.05,
}

# L3 — propagation
PROPAGATION_FRACTION = 0.08
MAX_NEIGHBORS = 5
NEIGHBOR_WEIGHT_SAME_ARTIST = 0.85
NEIGHBOR_WEIGHT_SAME_GENRE = 0.45

# L4 — ghost field
GHOST_PLAY_INCREMENT = 0.0025
GHOST_PHANTOM_FACTOR = 0.35

# L5 — decay
DEFAULT_DECAY_SIGMA = 0.008
GHOST_DECAY = 0.985

# L6 — emission
ACTIVATION_MCCC_FACTOR = 0.00000005
EMISSION_ACTIVATION_FLOOR = 0.25

REGIME_THRESHOLDS = (
    (0.08, 'dormant'),
    (0.22, 'coupling'),
    (0.45, 'resonance'),
    (0.72, 'cascade'),
)


def _regime_from_activation(activation: float) -> str:
    a = float(activation or 0)
    regime = 'dormant'
    for threshold, name in REGIME_THRESHOLDS:
        if a >= threshold:
            regime = name
    return regime


def get_or_create_neural_node(session, track_id: int):
    from blockchain_models import NeuralTrackNode

    node = session.query(NeuralTrackNode).filter_by(track_id=int(track_id)).first()
    if node:
        return node
    node = NeuralTrackNode(track_id=int(track_id), decay_sigma=DEFAULT_DECAY_SIGMA)
    session.add(node)
    session.flush()
    return node


def get_or_create_ghost_signal(session, track_id: int):
    from blockchain_models import NeuralGhostSignal

    row = session.query(NeuralGhostSignal).filter_by(track_id=int(track_id)).first()
    if row:
        return row
    row = NeuralGhostSignal(track_id=int(track_id))
    session.add(row)
    session.flush()
    return row


def _sync_boom_coupling(session, node, track_id: int) -> None:
    """L2 — mirror boom pressure into latent field."""
    from blockchain_models import TrackPressureState

    boom = session.query(TrackPressureState).filter_by(track_id=int(track_id)).first()
    if not boom:
        node.latent_pressure = float(node.latent_pressure or 0) * 0.99
        return
    boom_p = float(boom.pressure or 0)
    boom_g = float(boom.glow_intensity or 0)
    node.latent_pressure = min(150.0, boom_p + boom_g * 20.0)


def _neighbor_tracks(session, track_id: int) -> List[Tuple[int, float]]:
    """L3 — artist + genre neighborhood for influence edges."""
    from blockchain_models import Track

    source = session.get(Track, int(track_id))
    if not source:
        return []

    neighbors: Dict[int, float] = {}
    if source.user_id:
        rows = session.query(Track.id).filter(
            Track.id != source.id,
            Track.user_id == source.user_id,
            Track.is_deleted.isnot(True),
        ).limit(MAX_NEIGHBORS).all()
        for (tid,) in rows:
            neighbors[int(tid)] = NEIGHBOR_WEIGHT_SAME_ARTIST

    if source.genre and len(neighbors) < MAX_NEIGHBORS:
        rows = session.query(Track.id).filter(
            Track.id != source.id,
            Track.genre == source.genre,
            Track.is_deleted.isnot(True),
        ).limit(MAX_NEIGHBORS).all()
        for (tid,) in rows:
            tid = int(tid)
            if tid not in neighbors:
                neighbors[tid] = NEIGHBOR_WEIGHT_SAME_GENRE

    items = list(neighbors.items())[:MAX_NEIGHBORS]
    return sorted(items, key=lambda x: x[1], reverse=True)


def _upsert_influence_edge(session, source_id: int, target_id: int, weight: float, pulse: float) -> None:
    from blockchain_models import NeuralInfluenceEdge

    edge = session.query(NeuralInfluenceEdge).filter_by(
        source_track_id=int(source_id),
        target_track_id=int(target_id),
    ).first()
    if not edge:
        edge = NeuralInfluenceEdge(
            source_track_id=int(source_id),
            target_track_id=int(target_id),
            weight=float(weight),
        )
        session.add(edge)
    edge.weight = float(weight)
    edge.propagation_count = int(edge.propagation_count or 0) + 1
    edge.last_pulse = float(pulse)
    edge.last_pulse_at = datetime.utcnow()


def propagate_influence(session, source_track_id: int, pulse: float) -> int:
    """L3 — spread activation pulse to graph neighbors."""
    if pulse <= 0:
        return 0
    propagated = 0
    source_node = get_or_create_neural_node(session, source_track_id)
    for target_id, weight in _neighbor_tracks(session, source_track_id):
        transfer = pulse * PROPAGATION_FRACTION * weight
        if transfer <= 1e-9:
            continue
        target = get_or_create_neural_node(session, target_id)
        target.activation = min(1.5, float(target.activation or 0) + transfer)
        target.influence_in = float(target.influence_in or 0) + transfer
        target.regime = _regime_from_activation(target.activation)
        target.last_event_at = datetime.utcnow()

        source_node.influence_out = float(source_node.influence_out or 0) + transfer

        _upsert_influence_edge(session, source_track_id, target_id, weight, transfer)
        propagated += 1
    return propagated


def pulse_ghost_field(session, track_id: int, event_type: str) -> None:
    """L4 — phantom listener echo on plays / repeats."""
    if event_type not in ('play', 'repeat'):
        return
    ghost = get_or_create_ghost_signal(session, track_id)
    ghost.ghost_listeners = float(ghost.ghost_listeners or 0) + GHOST_PLAY_INCREMENT
    if event_type == 'play':
        ghost.validated_listeners = int(ghost.validated_listeners or 0) + 1
    node = get_or_create_neural_node(session, track_id)
    phantom = float(ghost.ghost_listeners or 0) * GHOST_PHANTOM_FACTOR * float(node.activation or 0.1)
    ghost.phantom_pressure = phantom
    node.ghost_echo = phantom
    ghost.last_pulse_at = datetime.utcnow()


def calculate_neural_mccc_emission(node) -> float:
    """L6 — tiny emission when activation crosses resonance."""
    activation = float(node.activation or 0)
    if activation < EMISSION_ACTIVATION_FLOOR:
        return 0.0
    regime = node.regime or 'dormant'
    if regime in ('dormant', 'coupling'):
        return 0.0
    multiplier = 2.0 if regime == 'cascade' else 1.0
    return ACTIVATION_MCCC_FACTOR * activation * multiplier


def process_neural_event(
    session,
    track_id: int,
    event_type: str,
    *,
    creator_user=None,
    pressure_delta: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Main L0→L6 pipeline — call from boom_pressure_hook or directly.
    Does not commit.
    """
    event_key = (event_type or 'play').lower()
    if event_key == 'download':
        event_key = 'share'

    node = get_or_create_neural_node(session, int(track_id))
    delta = EVENT_ACTIVATION.get(event_key, EVENT_ACTIVATION['play'])
    if pressure_delta and pressure_delta > 0:
        delta += float(pressure_delta) * 0.02

    node.activation = min(1.5, float(node.activation or 0) + delta)
    node.last_event_at = datetime.utcnow()
    _sync_boom_coupling(session, node, int(track_id))
    pulse_ghost_field(session, int(track_id), event_key)
    neighbors = propagate_influence(session, int(track_id), delta)
    node.regime = _regime_from_activation(node.activation)

    emission = 0.0
    if creator_user is None:
        from blockchain_models import Track, User
        track = session.get(Track, int(track_id))
        if track:
            creator_user = session.get(User, track.user_id)
    bonus = calculate_neural_mccc_emission(node)
    if bonus > 0 and creator_user is not None:
        creator_user.mccc_balance = float(creator_user.mccc_balance or 0) + bonus
        node.neural_mccc_emitted = float(node.neural_mccc_emitted or 0) + bonus
        emission = bonus

    session.flush()
    return {
        'version': NEL_VERSION,
        'track_id': int(track_id),
        'event': event_key,
        'activation': round(float(node.activation or 0), 6),
        'latent_pressure': round(float(node.latent_pressure or 0), 4),
        'ghost_echo': round(float(node.ghost_echo or 0), 6),
        'regime': node.regime,
        'neighbors_pulsed': neighbors,
        'neural_mccc_emitted': emission,
    }


def neural_economy_hook(
    session,
    track_id: int,
    event_type: str,
    *,
    creator_user=None,
    pressure_delta: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    try:
        return process_neural_event(
            session,
            track_id,
            event_type,
            creator_user=creator_user,
            pressure_delta=pressure_delta,
        )
    except Exception as exc:
        logger.warning('Neural economy hook failed track=%s: %s', track_id, exc)
        return None


def decay_neural_fields(session) -> Dict[str, int]:
    """L5 — periodic decay (scheduler)."""
    from blockchain_models import NeuralGhostSignal, NeuralTrackNode

    now = datetime.utcnow()
    nodes = session.query(NeuralTrackNode).all()
    node_count = 0
    for node in nodes:
        sigma = float(node.decay_sigma or DEFAULT_DECAY_SIGMA)
        node.activation = float(node.activation or 0) * (1.0 - sigma)
        node.influence_in = float(node.influence_in or 0) * (1.0 - sigma * 0.5)
        node.influence_out = float(node.influence_out or 0) * (1.0 - sigma * 0.5)
        node.regime = _regime_from_activation(node.activation)
        node.last_decay_at = now
        node_count += 1

    ghosts = session.query(NeuralGhostSignal).all()
    ghost_count = 0
    for ghost in ghosts:
        ghost.ghost_listeners = float(ghost.ghost_listeners or 0) * GHOST_DECAY
        ghost.phantom_pressure = float(ghost.phantom_pressure or 0) * GHOST_DECAY
        ghost_count += 1

    session.flush()
    return {'nodes_decayed': node_count, 'ghosts_decayed': ghost_count}


def build_track_neural_profile(session, track_id: int) -> Dict[str, Any]:
    from blockchain_models import NeuralGhostSignal, NeuralInfluenceEdge, NeuralTrackNode, Track

    node = session.query(NeuralTrackNode).filter_by(track_id=int(track_id)).first()
    ghost = session.query(NeuralGhostSignal).filter_by(track_id=int(track_id)).first()
    track = session.get(Track, int(track_id))

    out_edges = session.query(NeuralInfluenceEdge).filter_by(source_track_id=int(track_id)).limit(8).all()
    in_edges = session.query(NeuralInfluenceEdge).filter_by(target_track_id=int(track_id)).limit(8).all()

    if not node:
        return {
            'track_id': int(track_id),
            'title': (track.title.upper() if track and track.title else f'TRACK #{track_id}'),
            'activation': 0.0,
            'regime': 'dormant',
            'ghost_listeners': 0.0,
            'phantom_pressure': 0.0,
            'influence_out': 0,
            'influence_in': 0,
        }

    return {
        'track_id': int(track_id),
        'title': (track.title.upper() if track and track.title else f'TRACK #{track_id}'),
        'activation': round(float(node.activation or 0), 6),
        'latent_pressure': round(float(node.latent_pressure or 0), 4),
        'ghost_echo': round(float(node.ghost_echo or 0), 6),
        'regime': node.regime or 'dormant',
        'ghost_listeners': round(float(ghost.ghost_listeners or 0), 6) if ghost else 0.0,
        'phantom_pressure': round(float(ghost.phantom_pressure or 0), 6) if ghost else 0.0,
        'neural_mccc_emitted': round(float(node.neural_mccc_emitted or 0), 12),
        'influence_out': len(out_edges),
        'influence_in': len(in_edges),
        'outbound': [
            {'target_track_id': e.target_track_id, 'weight': round(float(e.weight or 0), 4), 'pulses': int(e.propagation_count or 0)}
            for e in out_edges
        ],
        'inbound': [
            {'source_track_id': e.source_track_id, 'weight': round(float(e.weight or 0), 4), 'pulses': int(e.propagation_count or 0)}
            for e in in_edges
        ],
    }


def build_network_snapshot(session, limit: int = 20) -> Dict[str, Any]:
    from blockchain_models import NeuralGhostSignal, NeuralTrackNode, Track

    nodes = session.query(NeuralTrackNode).order_by(NeuralTrackNode.activation.desc()).limit(limit).all()
    hot: List[Dict[str, Any]] = []
    for node in nodes:
        track = session.get(Track, node.track_id)
        hot.append({
            'track_id': int(node.track_id),
            'title': (track.title.upper() if track and track.title else f'T#{node.track_id}'),
            'activation': round(float(node.activation or 0), 4),
            'regime': node.regime or 'dormant',
            'latent_pressure': round(float(node.latent_pressure or 0), 3),
        })

    ghost_total = session.query(NeuralGhostSignal).count()
    phantom_sum = sum(float(g.phantom_pressure or 0) for g in session.query(NeuralGhostSignal).limit(500).all())

    regimes: Dict[str, int] = {}
    for n in nodes:
        r = n.regime or 'dormant'
        regimes[r] = regimes.get(r, 0) + 1

    return {
        'version': NEL_VERSION,
        'hot_nodes': hot,
        'regime_counts': regimes,
        'ghost_tracks': ghost_total,
        'phantom_pressure_total': round(phantom_sum, 6),
        'layers': [
            'L0 Event Ingress',
            'L1 Local Activation',
            'L2 Boom Coupling',
            'L3 Influence Graph',
            'L4 Ghost Field',
            'L5 Decay Memory',
            'L6 Economic Emission',
            'L7 Observability',
        ],
    }


def neural_economy_decay_job():
    try:
        from app import app
        from extensions import db

        with app.app_context():
            result = decay_neural_fields(db.session)
            db.session.commit()
            return result
    except Exception as exc:
        try:
            from flask import current_app
            current_app.logger.warning('Neural economy decay job failed: %s', exc)
        except Exception:
            pass
        return None
