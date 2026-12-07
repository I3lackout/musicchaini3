"""
MusicChain Live Resource Terminal — velocity, weight, glow, network rollup.

Cache rebuilt every ~5s (scheduler or lazy refresh); UI polls every 1s.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import func, or_

_AUDIO_DURATION_CACHE: Dict[str, float] = {}


def resolve_track_audio_duration(track: Any) -> Optional[float]:
    """Return real audio duration in seconds (cached per audio_filename)."""
    if track is None:
        return None
    for attr in ('duration', 'length'):
        val = getattr(track, attr, None)
        if val is not None:
            try:
                fval = float(val)
                if 0 < fval < 72000:
                    return round(fval, 2)
            except (TypeError, ValueError):
                pass
    audio_fn = getattr(track, 'audio_filename', None)
    if not audio_fn:
        return None
    if audio_fn in _AUDIO_DURATION_CACHE:
        cached = _AUDIO_DURATION_CACHE[audio_fn]
        return cached if cached > 0 else None
    try:
        import mutagen  # type: ignore
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
        audio_path = os.path.join(base_dir, 'static', 'uploads', os.path.basename(audio_fn))
        if os.path.isfile(audio_path):
            mf = mutagen.File(audio_path)
            length_sec = float(getattr(getattr(mf, 'info', None), 'length', 0) or 0)
            if length_sec > 0:
                rounded = round(length_sec, 2)
                _AUDIO_DURATION_CACHE[audio_fn] = rounded
                return rounded
    except Exception:
        pass
    _AUDIO_DURATION_CACHE[audio_fn] = 0.0
    return None

LIVE_313_LIMIT = 313
CACHE_REBUILD_INTERVAL_SEC = 5.0
UI_REFRESH_INTERVAL_SEC = 1.0
LISTENING_ACTIVITY_WINDOW_MINUTES = 5

WEIGHT_LISTEN = 0.35
WEIGHT_PLAYTIME = 0.25
WEIGHT_FOLLOW = 0.15
WEIGHT_BOOST = 0.15
WEIGHT_COMMENT = 0.10

GLOW_QUIET_MAX = 10.0
GLOW_ACTIVE_MAX = 30.0
GLOW_BOOMING_MAX = 80.0
GLOW_EXPLODING_MAX = 150.0

# Per-second rate display precision (testing: MCCC 13 · FUEL 18 · GAS 21 decimals)
SEC_RATE_DECIMALS = {'mccc': 13, 'fuel': 18, 'gas': 21}
# Per-minute: ledger 60s accrual, real micro×60 for ledger/delta, else display/s×60.
MIN_RATE_DECIMALS = {'mccc': 9, 'fuel': 12, 'gas': 15}
# Per-hour: ledger accrual×60, real micro×3600, else display/s×3600 (matches /s scale).
HOUR_RATE_DECIMALS = {'mccc': 8, 'fuel': 10, 'gas': 12}
LEDGER_MIN_WINDOW_SEC = 60.0

# Display real micro rates (no mockup multiplier). Rank reservoir applies only with live sessions.
TERMINAL_FLOW_BOOST = 1.0
REAL_FLOW_SOURCES = frozenset({'ledger', 'delta', 'session'})
LEDGER_RATE_WINDOW_SEC = 60.0
EMA_RATE_ALPHA = 0.55


def round_sec_rate(value: float, token: str) -> float:
    places = SEC_RATE_DECIMALS.get(token, 13)
    return round(float(value or 0), places)


def round_min_rate(value: float, token: str) -> float:
    places = MIN_RATE_DECIMALS.get(token, 9)
    return round(float(value or 0), places)


def round_hour_rate(value: float, token: str) -> float:
    places = HOUR_RATE_DECIMALS.get(token, 8)
    return round(float(value or 0), places)


def hour_rate_from_row(row: Optional[Dict[str, Any]], token: str, micro_per_sec: float = 0.0) -> float:
    """Resolve /h from row fields — per_min×60, then per_sec×3600, then micro×3600."""
    if row:
        per_hour = row.get(f'{token}_per_hour')
        if per_hour is not None:
            return round_hour_rate(float(per_hour), token)
        per_min = row.get(f'{token}_per_min')
        if per_min is not None:
            return round_hour_rate(float(per_min) * 60.0, token)
        per_sec = row.get(f'{token}_per_sec')
        if per_sec is not None:
            return round_hour_rate(float(per_sec) * 3600.0, token)
    return round_hour_rate(float(micro_per_sec or 0) * 3600.0, token)


def _canonical_playtime_rates() -> Dict[str, float]:
    try:
        from routes.helpers.playtime_economics import canonical_playtime_sec_rates

        return canonical_playtime_sec_rates()
    except Exception:
        return {'mccc': 3.5886e-7, 'fuel': -6.669e-7, 'gas': 3.24e-7}


def _chain_role_rates() -> Dict[str, float]:
    """Chain-leg playtime rates only — fuel/gas magnitudes are gross (non-negative for chain fuel)."""
    try:
        from routes.constants.constants import FUEL_PER_SEC, GAS_PER_SEC, MCCC_PER_SEC

        return {
            'mccc': float(MCCC_PER_SEC['chain']),
            'fuel': abs(float(FUEL_PER_SEC['chain'])),
            'gas': abs(float(GAS_PER_SEC['chain'])),
        }
    except Exception:
        return {'mccc': 3.01e-9, 'fuel': 2.74e-8, 'gas': 3.81e-8}


def _chain_leg_micro(rank: int, session_count: int) -> Dict[str, float]:
    """Per-track chain-leg micro rate from live sessions only (chain role)."""
    chain_rates = _chain_role_rates()
    if session_count <= 0:
        return {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}
    return {token: session_count * chain_rates[token] for token in chain_rates}


def _ledger_sec_rates_by_track(session, window_sec: float = LEDGER_RATE_WINDOW_SEC) -> Dict[int, Dict[str, float]]:
    from blockchain_models import MusicChainLog

    cutoff = datetime.utcnow() - timedelta(seconds=window_sec)
    span = max(float(window_sec), 1.0)
    acc: Dict[int, Dict[str, float]] = {}

    try:
        rows = session.query(
            MusicChainLog.track_id,
            func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
            func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
        ).filter(
            MusicChainLog.timestamp >= cutoff,
            MusicChainLog.track_id.isnot(None),
        ).group_by(MusicChainLog.track_id).all()
    except Exception:
        return acc

    for tid, mccc, fuel, gas in rows:
        if not tid:
            continue
        acc[int(tid)] = {
            'mccc': float(mccc or 0) / span,
            'fuel': float(fuel or 0) / span,
            'gas': float(gas or 0) / span,
        }
    return acc


def _ledger_min_accrual_by_track(session, window_sec: float = LEDGER_MIN_WINDOW_SEC) -> Dict[int, Dict[str, float]]:
    """Sum of ledger deltas in the last `window_sec` — true accrual for /min columns."""
    from blockchain_models import MusicChainLog

    cutoff = datetime.utcnow() - timedelta(seconds=window_sec)
    acc: Dict[int, Dict[str, float]] = {}

    try:
        rows = session.query(
            MusicChainLog.track_id,
            func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
            func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
        ).filter(
            MusicChainLog.timestamp >= cutoff,
            MusicChainLog.track_id.isnot(None),
        ).group_by(MusicChainLog.track_id).all()
    except Exception:
        return acc

    for tid, mccc, fuel, gas in rows:
        if not tid:
            continue
        acc[int(tid)] = {
            'mccc': float(mccc or 0),
            'fuel': float(fuel or 0),
            'gas': float(gas or 0),
        }
    return acc


def _ledger_lifetime_totals_by_track(session) -> Dict[int, Dict[str, float]]:
    """All-time ledger sums per track — used when Track.* columns are stale."""
    from blockchain_models import MusicChainLog

    acc: Dict[int, Dict[str, float]] = {}
    try:
        rows = session.query(
            MusicChainLog.track_id,
            func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
            func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
        ).filter(
            MusicChainLog.track_id.isnot(None),
        ).group_by(MusicChainLog.track_id).all()
    except Exception:
        return acc

    for tid, mccc, fuel, gas in rows:
        if not tid:
            continue
        acc[int(tid)] = {
            'mccc': float(mccc or 0),
            'fuel': float(fuel or 0),
            'gas': float(gas or 0),
        }
    return acc


def _ledger_lifetime_totals_for_track(session, track_id: int) -> Dict[str, float]:
    """Lifetime ledger sums for one track."""
    from blockchain_models import MusicChainLog

    empty = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}
    try:
        row = session.query(
            func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
            func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
        ).filter(MusicChainLog.track_id == int(track_id)).first()
    except Exception:
        return empty
    if not row:
        return empty
    mccc, fuel, gas = row
    return {
        'mccc': float(mccc or 0),
        'fuel': float(fuel or 0),
        'gas': float(gas or 0),
    }


def _track_resource_totals(track, ledger_totals: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    """Prefer Track columns; fall back to ledger lifetime when ORM totals are zero."""
    ledger_totals = ledger_totals or {}
    out: Dict[str, float] = {}
    for token in ('mccc', 'fuel', 'gas'):
        orm_val = float(getattr(track, token, 0) or 0) if track else 0.0
        ledger_val = float(ledger_totals.get(token, 0) or 0)
        out[token] = orm_val if abs(orm_val) > 1e-12 else ledger_val
    return out


def _resolve_cached_track_row(
    track_id: int,
    cache_payload: Optional[Dict[str, Any]] = None,
    cache: Optional[LiveResourceCache] = None,
) -> Optional[Dict[str, Any]]:
    """Prefer finalized top-313 row, then tracks_by_id."""
    cache_payload = cache_payload or {}
    cache = cache or get_live_resource_cache()
    for row in cache_payload.get('tracks') or []:
        if int(row.get('track_id') or 0) == int(track_id):
            return row
    tracks_by_id = cache_payload.get('tracks_by_id') or cache.tracks_by_id or {}
    return tracks_by_id.get(int(track_id))


def _unique_listeners_by_track(session) -> Dict[int, int]:
    """Distinct users who have a UserListening row per track."""
    from blockchain_models import UserListening

    counts: Dict[int, int] = {}
    try:
        rows = (
            session.query(
                UserListening.track_id,
                func.count(func.distinct(UserListening.user_id)),
            )
            .group_by(UserListening.track_id)
            .all()
        )
        for tid, cnt in rows:
            if tid:
                counts[int(tid)] = int(cnt or 0)
    except Exception:
        pass
    return counts


def _network_listenings_total(session) -> int:
    from blockchain_models import Track
    from routes.user.listening_stats import sum_platform_listening_events

    try:
        col_total = (
            session.query(func.coalesce(func.sum(Track.listenings), 0))
            .filter(Track.is_deleted.isnot(True))
            .scalar()
        )
        return max(int(col_total or 0), sum_platform_listening_events())
    except Exception:
        return 0


def _network_unique_listeners(session) -> int:
    from blockchain_models import UserListening

    try:
        total = session.query(func.count(func.distinct(UserListening.user_id))).scalar()
        return int(total or 0)
    except Exception:
        return 0


def _listening_activity_at():
    """Best-effort last activity timestamp for a user_listening row."""
    from blockchain_models import UserListening

    return func.coalesce(
        UserListening.last_listen_at,
        UserListening.last_committed_at,
        UserListening.listened_at,
        UserListening.timestamp,
    )


def _active_session_counts(session) -> Dict[int, int]:
    from blockchain_models import UserListening

    cutoff = datetime.utcnow() - timedelta(minutes=LISTENING_ACTIVITY_WINDOW_MINUTES)
    activity_at = _listening_activity_at()
    counts: Dict[int, int] = {}
    try:
        rows = session.query(
            UserListening.track_id,
            func.count(UserListening.id),
        ).filter(
            or_(
                activity_at >= cutoff,
                UserListening.paused_pending_playtime > 0,
                UserListening.play_started_at >= cutoff,
            )
        ).group_by(UserListening.track_id).all()
        for tid, cnt in rows:
            if tid:
                counts[int(tid)] = int(cnt or 0)
    except Exception:
        pass
    return counts


def _field_ambient_rates(weight: float, active_sessions: int, play_rates: Dict[str, float]) -> Dict[str, float]:
    """Weight-scaled ambient flow — only when someone is actively listening on this track."""
    if active_sessions <= 0:
        return {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}
    weight_factor = max(0.05, min(1.5, float(weight or 0) / GLOW_EXPLODING_MAX))
    audience_factor = min(1.0, max(0.02, active_sessions / 3.0))
    scale = weight_factor * audience_factor * 0.35
    return {
        'mccc': play_rates['mccc'] * scale,
        'fuel': play_rates['fuel'] * scale,
        'gas': play_rates['gas'] * scale,
    }


def _pick_sec_rate(
    track_id: int,
    delta_rates: Dict[str, float],
    ledger_rates: Optional[Dict[str, float]],
    active_sessions: int,
    play_rates: Dict[str, float],
    weight: float,
    ema_prev: Optional[Dict[str, float]],
) -> Tuple[Dict[str, float], Dict[str, str]]:
    """Return (micro_rates, sources) merging ledger, sessions, delta, and field ambient."""
    ledger = ledger_rates or {}
    session_rates = {
        'mccc': active_sessions * play_rates['mccc'],
        'fuel': active_sessions * play_rates['fuel'],
        'gas': active_sessions * play_rates['gas'],
    }
    ambient = _field_ambient_rates(weight, active_sessions, play_rates)

    ledger_idle = all(abs(float(ledger.get(token, 0) or 0)) < 1e-15 for token in ('mccc', 'fuel', 'gas'))
    if active_sessions <= 0 and ledger_idle:
        ema_prev = None

    micro: Dict[str, float] = {}
    sources: Dict[str, str] = {}
    for token in ('mccc', 'fuel', 'gas'):
        candidates = [
            ('ledger', float(ledger.get(token, 0) or 0)),
            ('session', float(session_rates.get(token, 0) or 0)),
            ('delta', float(delta_rates.get(token, 0) or 0)),
            ('field', float(ambient.get(token, 0) or 0)),
        ]
        best_label, best_val = max(candidates, key=lambda item: abs(item[1]))
        if active_sessions <= 0 and best_label in {'field', 'session'} and ledger_idle:
            best_label, best_val = ('idle', 0.0)
        if ema_prev and token in ema_prev and best_label != 'idle':
            best_val = (EMA_RATE_ALPHA * best_val) + ((1.0 - EMA_RATE_ALPHA) * float(ema_prev[token]))
        micro[token] = best_val
        sources[token] = best_label

    return micro, sources


def _boost_terminal_rates(
    micro: Dict[str, float],
    sources: Optional[Dict[str, str]] = None,
) -> Dict[str, float]:
    sources = sources or {}
    boosted: Dict[str, float] = {}
    for token in ('mccc', 'fuel', 'gas'):
        val = float(micro.get(token, 0.0) or 0.0)
        src = sources.get(token, 'field')
        if src in REAL_FLOW_SOURCES:
            boosted[token] = val
        else:
            boosted[token] = val * TERMINAL_FLOW_BOOST
    return boosted


def _rank_reservoir_micro(rank: int, play_rates: Dict[str, float]) -> Dict[str, float]:
    """Small rank-weighted floor when a track has live listeners (not used when idle)."""
    if rank <= 0 or rank > LIVE_313_LIMIT:
        return {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}
    tier = (LIVE_313_LIMIT - rank + 1) / float(LIVE_313_LIMIT)
    factor = 0.12 + (0.88 * tier)
    return {token: play_rates[token] * factor for token in play_rates}


def _apply_flow_fields(
    entry: Dict[str, Any],
    micro: Dict[str, float],
    sources: Dict[str, str],
    ledger_min: Optional[Dict[str, float]] = None,
) -> None:
    display = _boost_terminal_rates(micro, sources)
    ledger_min = ledger_min or {}
    for token in ('mccc', 'fuel', 'gas'):
        sec = display[token]
        entry[f'{token}_per_sec'] = round_sec_rate(sec, token)
        src = sources.get(token, 'field')
        if abs(float(ledger_min.get(token, 0) or 0)) > 0:
            per_min = float(ledger_min[token])
            entry[f'rate_source_{token}_min'] = 'ledger_60s'
            per_hour_raw = per_min * 60.0
        elif src in REAL_FLOW_SOURCES:
            per_min = float(micro.get(token, 0) or 0) * 60.0
            entry[f'rate_source_{token}_min'] = src
            per_hour_raw = float(micro.get(token, 0) or 0) * 3600.0
        else:
            per_min = sec * 60.0
            entry[f'rate_source_{token}_min'] = sources.get(token, 'field')
            per_hour_raw = sec * 3600.0
        entry[f'{token}_per_min'] = round_min_rate(per_min, token)
        entry[f'{token}_per_hour'] = round_hour_rate(per_hour_raw, token)
        entry[f'rate_source_{token}_hour'] = entry.get(f'rate_source_{token}_min', src)
        entry[f'{token}_per_sec_micro'] = round_sec_rate(micro[token], token)
        entry[f'rate_source_{token}'] = sources.get(token)


def _finalize_track_flow(
    entry: Dict[str, Any],
    rank: int,
    play_rates: Dict[str, float],
    ledger_min: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    micro = {
        'mccc': float(entry.get('mccc_per_sec_micro') or 0),
        'fuel': float(entry.get('fuel_per_sec_micro') or 0),
        'gas': float(entry.get('gas_per_sec_micro') or 0),
    }
    sources = {
        'mccc': entry.get('rate_source_mccc') or 'field',
        'fuel': entry.get('rate_source_fuel') or 'field',
        'gas': entry.get('rate_source_gas') or 'field',
    }
    active_sessions = int(entry.get('active_sessions') or 0)
    if active_sessions > 0:
        reservoir = _rank_reservoir_micro(rank, play_rates)
        for token in ('mccc', 'fuel', 'gas'):
            if abs(reservoir[token]) >= abs(micro[token]):
                micro[token] = reservoir[token]
                sources[token] = 'rank'
    _apply_flow_fields(entry, micro, sources, ledger_min)
    return micro


def compute_track_weight(
    listen_velocity: float,
    playtime_velocity: float,
    follow_velocity: float,
    boost_velocity: float,
    comment_velocity: float,
) -> float:
    return (
        listen_velocity * WEIGHT_LISTEN
        + playtime_velocity * WEIGHT_PLAYTIME
        + follow_velocity * WEIGHT_FOLLOW
        + boost_velocity * WEIGHT_BOOST
        + comment_velocity * WEIGHT_COMMENT
    )


def get_glow_level(weight: float) -> int:
    w = float(weight or 0)
    if w < GLOW_QUIET_MAX:
        return 1
    if w < GLOW_ACTIVE_MAX:
        return 2
    if w < GLOW_BOOMING_MAX:
        return 3
    if w < GLOW_EXPLODING_MAX:
        return 4
    return 5


def glow_bar(level: int) -> str:
    level = max(1, min(5, int(level)))
    return '█' * level + '░' * (5 - level)


def weight_state_label(weight: float) -> str:
    w = float(weight or 0)
    if w < 3:
        return 'QUIET'
    if w < GLOW_QUIET_MAX:
        return 'EMERGING'
    if w < GLOW_ACTIVE_MAX:
        return 'ACTIVE'
    if w < GLOW_BOOMING_MAX:
        return 'BOOMING'
    if w < GLOW_EXPLODING_MAX:
        return 'EXPLODING'
    return 'SUPERNOVA'


def momentum_label_from_delta(pressure_delta: float) -> str:
    d = float(pressure_delta or 0)
    if d > 0.05:
        return 'BULLISH'
    if d < -0.05:
        return 'BEARISH'
    return 'NEUTRAL'


def tfps_forecast_labels(heat_state: str, momentum: str) -> Dict[str, str]:
    heat = (heat_state or '').lower()
    mom = (momentum or '').upper()
    if mom == 'BULLISH' or heat in ('resonating', 'saturated', 'hot'):
        return {
            '5_min': 'Growth likely',
            '30_min': 'Stable',
            '1_hour': 'Expansion probable',
        }
    if heat in ('emerging', 'dormant'):
        return {
            '5_min': 'Emerging',
            '30_min': 'Watch closely',
            '1_hour': 'Uncertain',
        }
    return {
        '5_min': 'Stable',
        '30_min': 'Flat',
        '1_hour': 'Consolidation',
    }


@dataclass
class TrackSample:
    track_id: int
    listenings: int = 0
    playtime: float = 0.0
    follows: int = 0
    boosts: int = 0
    comments: int = 0
    mccc: float = 0.0
    fuel: float = 0.0
    gas: float = 0.0


@dataclass
class LiveResourceCache:
    """Thread-safe in-process cache for Live-313 terminal."""

    lock: threading.RLock = field(default_factory=threading.RLock)
    built_at: float = 0.0
    rebuild_interval: float = CACHE_REBUILD_INTERVAL_SEC
    previous_samples: Dict[int, TrackSample] = field(default_factory=dict)
    payload: Dict[str, Any] = field(default_factory=dict)
    tracks_by_id: Dict[int, Dict[str, Any]] = field(default_factory=dict)
    last_sample_mono: float = 0.0
    ema_sec_rates: Dict[int, Dict[str, float]] = field(default_factory=dict)

    def needs_rebuild(self) -> bool:
        return (time.monotonic() - self.built_at) >= self.rebuild_interval

    def get_payload(self) -> Dict[str, Any]:
        with self.lock:
            return dict(self.payload)

    def refresh_if_stale(self, session) -> Dict[str, Any]:
        with self.lock:
            if self.needs_rebuild():
                built = build_live_resource_cache(session, self)
                self.tracks_by_id = built.pop('tracks_by_id', {})
                self.payload = built
                self.built_at = time.monotonic()
                try:
                    session.commit()
                except Exception:
                    session.rollback()
            return dict(self.payload)

    def force_refresh(self, session) -> Dict[str, Any]:
        with self.lock:
            built = build_live_resource_cache(session, self)
            self.tracks_by_id = built.pop('tracks_by_id', {})
            self.payload = built
            self.built_at = time.monotonic()
            try:
                session.commit()
            except Exception:
                session.rollback()
            return dict(self.payload)


_live_cache = LiveResourceCache()


def get_live_resource_cache() -> LiveResourceCache:
    return _live_cache


def _velocity(current: float, previous: float, elapsed: float) -> float:
    if elapsed <= 0:
        return 0.0
    return (float(current) - float(previous)) / elapsed


def _fetch_track_samples(session) -> Dict[int, TrackSample]:
    from blockchain_models import Track
    from routes.user.listening_stats import effective_track_listening_totals

    rows = session.query(
        Track.id,
        Track.listenings,
        Track.playtime,
        Track.track_followers_count,
        Track.boost_count,
        Track.comment_count,
        Track.mccc,
        Track.fuel,
        Track.gas,
    ).filter(
        Track.is_deleted.isnot(True),
    ).all()

    effective_listens = effective_track_listening_totals(
        [int(r.id) for r in rows],
        {int(r.id): int(r.listenings or 0) for r in rows},
    )

    samples: Dict[int, TrackSample] = {}
    for row in rows:
        tid = int(row.id)
        samples[tid] = TrackSample(
            track_id=tid,
            listenings=effective_listens.get(tid, int(row.listenings or 0)),
            playtime=float(row.playtime or 0),
            follows=int(row.track_followers_count or 0),
            boosts=int(row.boost_count or 0),
            comments=int(row.comment_count or 0),
            mccc=float(row.mccc or 0),
            fuel=float(row.fuel or 0),
            gas=float(row.gas or 0),
        )
    return samples


def _count_active_listeners(session) -> int:
    from blockchain_models import UserListening

    try:
        cutoff = datetime.utcnow() - timedelta(minutes=LISTENING_ACTIVITY_WINDOW_MINUTES)
        activity_at = _listening_activity_at()
        active = session.query(
            func.count(func.distinct(UserListening.user_id)),
        ).filter(
            or_(
                activity_at >= cutoff,
                UserListening.paused_pending_playtime > 0,
                UserListening.play_started_at >= cutoff,
            )
        ).scalar()
        return int(active or 0)
    except Exception:
        return 0


def _recent_events_for_track(session, track_id: int, limit: int = 6) -> List[str]:
    from blockchain_models import TInteraction, UserListening

    events: List[Tuple[datetime, str]] = []

    listens = session.query(UserListening).filter(
        UserListening.track_id == track_id,
    ).order_by(UserListening.timestamp.desc()).limit(limit).all()
    for row in listens:
        ts = row.timestamp or row.listened_at
        if ts:
            events.append((ts, f'+ Listener #{row.user_id} joined'))

    interactions = session.query(TInteraction).filter(
        TInteraction.track_id == track_id,
    ).order_by(TInteraction.timestamp.desc()).limit(limit).all()
    for row in interactions:
        ts = row.timestamp
        if not ts:
            continue
        itype = (row.interaction_type or '').lower()
        if itype == 'follow':
            events.append((ts, '+ Follow received'))
        elif itype == 'boost':
            events.append((ts, '+ Boost received'))
        elif itype == 'like':
            events.append((ts, '+ Like received'))
        elif itype == 'comment':
            events.append((ts, '+ Comment received'))

    events.sort(key=lambda x: x[0], reverse=True)
    return [msg for _, msg in events[:limit]]


def build_live_resource_cache(
    session,
    cache: LiveResourceCache,
) -> Dict[str, Any]:
    from blockchain_models import Track
    from musicchain.core.thermo_combo import enrich_entry_with_thermo_combo, thermo_rank_sort_key
    from musicchain.core.track_field_pressure_loader import batch_compute_tfps_for_tracks, compute_tfps_for_track
    from musicchain.core.track_hunter import update_hunter_positions_for_rankings

    previous_samples = cache.previous_samples
    now_mono = time.monotonic()
    elapsed = CACHE_REBUILD_INTERVAL_SEC
    if cache.last_sample_mono > 0:
        elapsed = max(0.5, min(30.0, now_mono - cache.last_sample_mono))
    cache.last_sample_mono = now_mono

    play_rates = _canonical_playtime_rates()
    ledger_by_track = _ledger_sec_rates_by_track(session)
    ledger_min_by_track = _ledger_min_accrual_by_track(session)
    ledger_lifetime_by_track = _ledger_lifetime_totals_by_track(session)
    session_counts = _active_session_counts(session)
    unique_listeners_by_track = _unique_listeners_by_track(session)

    current_samples = _fetch_track_samples(session)
    track_rows = session.query(Track).filter(Track.is_deleted.isnot(True)).all()
    track_meta = {int(t.id): t for t in track_rows}

    entries: List[Dict[str, Any]] = []

    for track_id, sample in current_samples.items():
        prev = previous_samples.get(track_id)
        if prev:
            listen_v = _velocity(sample.listenings, prev.listenings, elapsed)
            playtime_v = _velocity(sample.playtime, prev.playtime, elapsed)
            follow_v = _velocity(sample.follows, prev.follows, elapsed)
            boost_v = _velocity(sample.boosts, prev.boosts, elapsed)
            comment_v = _velocity(sample.comments, prev.comments, elapsed)
            delta_rates = {
                'mccc': _velocity(sample.mccc, prev.mccc, elapsed),
                'fuel': _velocity(sample.fuel, prev.fuel, elapsed),
                'gas': _velocity(sample.gas, prev.gas, elapsed),
            }
        else:
            listen_v = playtime_v = follow_v = boost_v = comment_v = 0.0
            delta_rates = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}

        weight = compute_track_weight(listen_v, playtime_v, follow_v, boost_v, comment_v)
        glow = get_glow_level(weight)
        track = track_meta.get(track_id)
        listenings = max(int(getattr(track, 'listenings', 0) or 0), int(sample.listenings or 0))
        unique_listeners = unique_listeners_by_track.get(track_id, 0)
        totals = _track_resource_totals(track, ledger_lifetime_by_track.get(track_id))

        active_on_track = session_counts.get(track_id, 0)
        micro_rates, rate_sources = _pick_sec_rate(
            track_id,
            delta_rates,
            ledger_by_track.get(track_id),
            active_on_track,
            play_rates,
            weight,
            cache.ema_sec_rates.get(track_id),
        )

        row: Dict[str, Any] = {
            'track_id': track_id,
            'title': (track.title if track else f'Track #{track_id}').upper(),
            'artistname': getattr(track, 'artistname', '') if track else '',
            'weight_score': round(weight, 4),
            'glow_level': glow,
            'glow_bar': glow_bar(glow),
            'state': weight_state_label(weight),
            'mccc_per_sec_micro': round_sec_rate(micro_rates['mccc'], 'mccc'),
            'fuel_per_sec_micro': round_sec_rate(micro_rates['fuel'], 'fuel'),
            'gas_per_sec_micro': round_sec_rate(micro_rates['gas'], 'gas'),
            'rate_source_mccc': rate_sources.get('mccc'),
            'rate_source_fuel': rate_sources.get('fuel'),
            'rate_source_gas': rate_sources.get('gas'),
            'active_sessions': active_on_track,
            'listen_velocity': round(listen_v, 6),
            'follow_velocity': round(follow_v, 6),
            'listenings': listenings,
            'listeners': unique_listeners,
            'likes': int(getattr(track, 'like_count', 0) or 0),
            'boosts': int(getattr(track, 'boost_count', 0) or 0),
            'follows': int(getattr(track, 'track_followers_count', 0) or 0),
            'mccc_total': totals['mccc'],
            'fuel_total': totals['fuel'],
            'gas_total': totals['gas'],
            'attraction': float(getattr(track, 'attraction_score', 0) or 0),
            'track_image_filename': getattr(track, 'track_image_filename', None) if track else None,
            'background_image_filename': getattr(track, 'background_image_filename', None) if track else None,
            'waveform_image_filename': getattr(track, 'waveform_image_filename', None) if track else None,
            'audio_filename': getattr(track, 'audio_filename', None) if track else None,
            'video_filename': getattr(track, 'video_filename', None) if track else None,
            'playback_mode': getattr(track, 'playback_mode', None) if track else None,
            'video_resolution': getattr(track, 'video_resolution', None) if track else None,
            'duration': resolve_track_audio_duration(track),
        }
        _apply_flow_fields(row, micro_rates, rate_sources, ledger_min_by_track.get(track_id))
        entries.append(row)

    # Thermo-combo: batch TFPS + boom + neural → dynamic rank (not track-id / weight-only)
    track_ids = [int(e['track_id']) for e in entries]
    tfps_by_track = batch_compute_tfps_for_tracks(session, track_ids)

    boom_by_track: Dict[int, Any] = {}
    try:
        from blockchain_models import TrackPressureState

        boom_by_track = {
            int(s.track_id): s
            for s in session.query(TrackPressureState).filter(
                TrackPressureState.track_id.in_(track_ids),
            ).all()
        }
    except Exception:
        pass

    neural_by_track: Dict[int, float] = {}
    try:
        from blockchain_models import NeuralTrackNode

        neural_by_track = {
            int(n.track_id): float(n.activation or 0)
            for n in session.query(NeuralTrackNode).filter(
                NeuralTrackNode.track_id.in_(track_ids),
            ).all()
        }
    except Exception:
        pass

    for entry in entries:
        tid = int(entry['track_id'])
        tfps = tfps_by_track.get(tid)
        tfps_dict = tfps.as_dict() if tfps else {}
        boom = boom_by_track.get(tid)
        enrich_entry_with_thermo_combo(
            entry,
            tfps_dict=tfps_dict,
            boom_pressure=float(boom.pressure or 0) if boom else 0.0,
            boom_glow=float(boom.glow_intensity or 0) if boom else 0.0,
            neural_activation=neural_by_track.get(tid, 0.0),
        )

    entries.sort(key=thermo_rank_sort_key)
    for rank, entry in enumerate(entries[:LIVE_313_LIMIT], start=1):
        entry['rank'] = rank

    top_313 = entries[:LIVE_313_LIMIT]
    top313_mccc_s = 0.0
    top313_fuel_s = 0.0
    top313_gas_s = 0.0
    top313_mccc_min = 0.0
    top313_fuel_min = 0.0
    top313_gas_min = 0.0
    top313_mccc_micro_s = 0.0
    top313_fuel_micro_s = 0.0
    top313_gas_micro_s = 0.0
    chain_leg_mccc_s = 0.0
    chain_leg_fuel_s = 0.0
    chain_leg_gas_s = 0.0
    chain_mccc_total = 0.0
    chain_fuel_total = 0.0
    chain_gas_total = 0.0

    for entry in top_313:
        rank = int(entry['rank'])
        micro = _finalize_track_flow(
            entry,
            rank,
            play_rates,
            ledger_min_by_track.get(int(entry['track_id'])),
        )
        tid = int(entry['track_id'])
        if int(entry.get('active_sessions') or 0) <= 0:
            cache.ema_sec_rates.pop(tid, None)
        else:
            cache.ema_sec_rates[tid] = micro
        top313_mccc_micro_s += float(entry.get('mccc_per_sec_micro') or 0)
        top313_fuel_micro_s += float(entry.get('fuel_per_sec_micro') or 0)
        top313_gas_micro_s += float(entry.get('gas_per_sec_micro') or 0)
        leg_micro = _chain_leg_micro(rank, int(entry.get('active_sessions') or 0))
        leg_display = _boost_terminal_rates(leg_micro, {'mccc': 'session', 'fuel': 'session', 'gas': 'session'})
        chain_leg_mccc_s += leg_display['mccc']
        chain_leg_fuel_s += leg_display['fuel']
        chain_leg_gas_s += leg_display['gas']
        chain_mccc_total += float(entry['mccc_total'] or 0)
        chain_fuel_total += float(entry['fuel_total'] or 0)
        chain_gas_total += float(entry['gas_total'] or 0)

    # Network rollups use summed micro rates (honest triad economics, not display floors).
    top313_mccc_s = top313_mccc_micro_s
    top313_fuel_s = top313_fuel_micro_s
    top313_gas_s = top313_gas_micro_s
    top313_mccc_min = top313_mccc_micro_s * 60.0
    top313_fuel_min = top313_fuel_micro_s * 60.0
    top313_gas_min = top313_gas_micro_s * 60.0
    rank_payload = [
        {
            'track_id': e['track_id'],
            'rank': e['rank'],
            'weight_score': e['weight_score'],
            'thermo_combo_score': e.get('thermo_combo_score', 0),
        }
        for e in top_313
    ]
    try:
        update_hunter_positions_for_rankings(session, rank_payload)
        session.flush()
    except Exception:
        session.rollback()

    try:
        from musicchain.core.matrix_chronicle import maybe_record_matrix_chronicle
        maybe_record_matrix_chronicle(session, top_313, built_at_iso=datetime.now(timezone.utc).isoformat())
    except Exception:
        pass

    try:
        from musicchain.core.boom_pressure_engine import enrich_track_list_with_boom_pressure
        enrich_track_list_with_boom_pressure(session, top_313)
    except Exception:
        pass

    # Network field rollup from top-10 TFPS sample
    heat_votes: Dict[str, int] = {}
    momentum_votes: Dict[str, int] = {}
    field_votes: Dict[str, int] = {}
    pressure_sum = 0.0
    tfps_sampled = 0

    for entry in top_313[:10]:
        try:
            tfps = compute_tfps_for_track(session, entry['track_id'])
            d = tfps.as_dict()
            heat = d.get('heat_state', 'emerging')
            heat_votes[heat] = heat_votes.get(heat, 0) + 1
            mom = momentum_label_from_delta(float(d.get('pressure_current', 0)) - float(d.get('pressure_resonance', 0)))
            momentum_votes[mom] = momentum_votes.get(mom, 0) + 1
            fs = d.get('field_state', 'balanced')
            field_votes[fs] = field_votes.get(fs, 0) + 1
            pressure_sum += float(d.get('pressure_final', 0) or 0)
            tfps_sampled += 1
        except Exception:
            continue

    def _winner(votes: Dict[str, int], default: str) -> str:
        if not votes:
            return default
        return max(votes.items(), key=lambda x: x[1])[0]

    network_heat = _winner(heat_votes, 'emerging').upper()
    network_momentum = _winner(momentum_votes, 'NEUTRAL')
    field_raw = _winner(field_votes, 'balanced')
    field_state = 'EXPANDING' if field_raw in ('activity_driven', 'balanced') else field_raw.upper().replace('_', ' ')

    previous_samples.clear()
    previous_samples.update(current_samples)

    tracks_by_id = {int(e['track_id']): e for e in entries}

    built_utc = datetime.now(timezone.utc).isoformat()
    return {
        'version': '1.0',
        'built_at': built_utc,
        'refresh_sec': UI_REFRESH_INTERVAL_SEC,
        'cache_rebuild_sec': CACHE_REBUILD_INTERVAL_SEC,
        'tracks': top_313,
        'tracks_by_id': tracks_by_id,
        'network': {
            'active_listeners': _count_active_listeners(session),
            'total_listenings': _network_listenings_total(session),
            'unique_listeners': _network_unique_listeners(session),
            'active_tracks': len(current_samples),
            'active_sessions': sum(session_counts.values()),
            # Chain-leg gross rates (chain role only — fuel/gas never negative)
            'chain_mccc_per_sec': round_sec_rate(chain_leg_mccc_s, 'mccc'),
            'chain_fuel_per_sec': round_sec_rate(chain_leg_fuel_s, 'fuel'),
            'chain_gas_per_sec': round_sec_rate(chain_leg_gas_s, 'gas'),
            'chain_mccc_per_min': round_min_rate(chain_leg_mccc_s * 60.0, 'mccc'),
            'chain_fuel_per_min': round_min_rate(chain_leg_fuel_s * 60.0, 'fuel'),
            'chain_gas_per_min': round_min_rate(chain_leg_gas_s * 60.0, 'gas'),
            'chain_mccc_per_hour': round_hour_rate(chain_leg_mccc_s * 3600.0, 'mccc'),
            'chain_fuel_per_hour': round_hour_rate(chain_leg_fuel_s * 3600.0, 'fuel'),
            'chain_gas_per_hour': round_hour_rate(chain_leg_gas_s * 3600.0, 'gas'),
            # Top-313 net rollups (listener + creator + chain signed economics)
            'top313_mccc_per_sec': round_sec_rate(top313_mccc_s, 'mccc'),
            'top313_fuel_per_sec': round_sec_rate(top313_fuel_s, 'fuel'),
            'top313_gas_per_sec': round_sec_rate(top313_gas_s, 'gas'),
            'top313_mccc_per_min': round_min_rate(top313_mccc_min, 'mccc'),
            'top313_fuel_per_min': round_min_rate(top313_fuel_min, 'fuel'),
            'top313_gas_per_min': round_min_rate(top313_gas_min, 'gas'),
            'top313_mccc_per_hour': round_hour_rate(top313_mccc_min * 60.0, 'mccc'),
            'top313_fuel_per_hour': round_hour_rate(top313_fuel_min * 60.0, 'fuel'),
            'top313_gas_per_hour': round_hour_rate(top313_gas_min * 60.0, 'gas'),
            'top313_mccc_per_sec_micro': round_sec_rate(top313_mccc_micro_s, 'mccc'),
            'top313_fuel_per_sec_micro': round_sec_rate(top313_fuel_micro_s, 'fuel'),
            'top313_gas_per_sec_micro': round_sec_rate(top313_gas_micro_s, 'gas'),
            'chain_mccc_total': round(chain_mccc_total, 8),
            'chain_fuel_total': round(chain_fuel_total, 8),
            'chain_gas_total': round(chain_gas_total, 8),
            'flow_boost': TERMINAL_FLOW_BOOST,
            'field_state': field_state,
            'momentum': network_momentum,
            'heat_state': network_heat,
            'avg_pressure': round(pressure_sum / tfps_sampled, 4) if tfps_sampled else 0.0,
        },
    }


def fetch_user_followed_track_ids(session, user_id: int) -> List[int]:
    """Distinct track IDs the user currently follows."""
    from blockchain_models import TrackFollower, TrackFollowing

    ids: Set[int] = set()
    follower_rows = session.query(TrackFollower.track_id).filter(
        (TrackFollower.user_id == user_id) | (TrackFollower.follower_id == user_id)
    ).all()
    for (tid,) in follower_rows:
        if tid:
            ids.add(int(tid))

    following_rows = session.query(TrackFollowing.track_id).filter_by(follower_id=user_id).all()
    for (tid,) in following_rows:
        if tid:
            ids.add(int(tid))

    return sorted(ids)


def build_user_followed_tracks_panel(
    session,
    user_id: int,
    cache_payload: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Live metrics + hunter stats for every track the user follows."""
    from blockchain_models import Track, TrackFollower, TrackHunterPosition

    cache_payload = cache_payload or {}
    track_ids = fetch_user_followed_track_ids(session, user_id)
    if not track_ids:
        return []

    cache_payload = cache_payload or {}
    tracks_by_id = cache_payload.get('tracks_by_id') or {}
    if not tracks_by_id:
        tracks_by_id = {int(t['track_id']): t for t in cache_payload.get('tracks', [])}

    hunters = {
        int(h.track_id): h
        for h in session.query(TrackHunterPosition).filter(
            TrackHunterPosition.user_id == user_id,
            TrackHunterPosition.track_id.in_(track_ids),
        ).all()
    }

    follow_rows = session.query(TrackFollower).filter(
        TrackFollower.track_id.in_(track_ids),
        (TrackFollower.user_id == user_id) | (TrackFollower.follower_id == user_id),
    ).all()
    followed_at: Dict[int, datetime] = {}
    for row in follow_rows:
        tid = int(row.track_id)
        ts = row.timestamp or row.last_track_follower
        if ts and (tid not in followed_at or ts > followed_at[tid]):
            followed_at[tid] = ts

    panel: List[Dict[str, Any]] = []
    for tid in track_ids:
        row = tracks_by_id.get(tid)
        track = session.get(Track, tid)
        if not track or getattr(track, 'is_deleted', False):
            continue

        if not row:
            row = {
                'track_id': tid,
                'title': (track.title or f'Track #{tid}').upper(),
                'artistname': track.artistname or '',
                'weight_score': 0.0,
                'glow_level': 1,
                'glow_bar': glow_bar(1),
                'state': 'QUIET',
                'mccc_per_sec': 0.0,
                'fuel_per_sec': 0.0,
                'gas_per_sec': 0.0,
                'mccc_per_min': 0.0,
                'fuel_per_min': 0.0,
                'gas_per_min': 0.0,
                'mccc_per_hour': 0.0,
                'fuel_per_hour': 0.0,
                'gas_per_hour': 0.0,
                'thermo_combo_score': 0.0,
                'rank': None,
            }

        hunter = hunters.get(tid)
        entered = int(hunter.entered_rank) if hunter else None
        best = int(hunter.best_rank_seen) if hunter and hunter.best_rank_seen else None
        current_rank = row.get('rank')
        rank_gain = None
        if entered and current_rank:
            rank_gain = entered - int(current_rank)

        ts = followed_at.get(tid)
        panel.append({
            **row,
            'rank_display': f'#{current_rank}' if current_rank else 'OUT',
            'hunter_entered_rank': entered,
            'hunter_best_rank': best,
            'hunter_rank_gain': rank_gain,
            'hunter_pending_mccc': float(hunter.reward_pending_mccc or 0) if hunter else 0.0,
            'followed_at': ts.isoformat() if ts else None,
        })

    panel.sort(key=lambda e: (e.get('rank') is None, e.get('rank') or 9999, -float(e.get('thermo_combo_score') or 0)))

    try:
        from musicchain.core.boom_pressure_engine import enrich_track_list_with_boom_pressure
        enrich_track_list_with_boom_pressure(session, panel)
    except Exception:
        pass

    return panel


def build_track_follow_panel(
    session,
    track_id: int,
    cache_payload: Optional[Dict] = None,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Detailed follow-mode panel for one track."""
    from blockchain_models import Track, TrackFollowResonance, TrackHunterPosition
    from musicchain.core.track_field_pressure_loader import compute_tfps_for_track

    cache_payload = cache_payload or {}
    cache = get_live_resource_cache()
    track_row = _resolve_cached_track_row(track_id, cache_payload, cache)

    track = session.get(Track, track_id)
    if not track:
        return {'error': 'Track not found'}

    ledger_lifetime = _ledger_lifetime_totals_for_track(session, track_id)
    totals = _track_resource_totals(track, ledger_lifetime)

    tfps = compute_tfps_for_track(session, track_id)
    fp = tfps.as_dict()
    thermo_score = track_row.get('thermo_combo_score') if track_row else None
    if thermo_score is None:
        try:
            from musicchain.core.thermo_combo import enrich_entry_with_thermo_combo

            probe: Dict[str, Any] = {
                'track_id': track_id,
                'weight_score': float((track_row or {}).get('weight_score') or 0),
            }
            enrich_entry_with_thermo_combo(probe, tfps_dict=fp)
            thermo_score = probe.get('thermo_combo_score')
        except Exception:
            thermo_score = None
    p_cur = float(fp.get('pressure_current', 0))
    p_res = float(fp.get('pressure_resonance', 0))
    p_fin = float(fp.get('pressure_final', 0))
    pressure_delta = p_cur - p_res
    if abs(pressure_delta) < 1e-8:
        pressure_delta = p_fin - p_res
    momentum = momentum_label_from_delta(pressure_delta)
    heat = fp.get('heat_state', 'emerging')
    forecast = tfps_forecast_labels(heat, momentum)

    resonance = session.query(TrackFollowResonance).filter_by(track_id=track_id).first()
    crystals = int(resonance.charges_available) if resonance else 0
    resonance_pts = int(resonance.resonance_points) if resonance else 0

    mccc_s = float(track_row.get('mccc_per_sec', 0) or 0) if track_row else 0.0
    fuel_s = float(track_row.get('fuel_per_sec', 0) or 0) if track_row else 0.0
    gas_s = float(track_row.get('gas_per_sec', 0) or 0) if track_row else 0.0
    mccc_micro = float(track_row.get('mccc_per_sec_micro', 0) or 0) if track_row else 0.0
    fuel_micro = float(track_row.get('fuel_per_sec_micro', 0) or 0) if track_row else 0.0
    gas_micro = float(track_row.get('gas_per_sec_micro', 0) or 0) if track_row else 0.0

    unique_listener_count = int(track_row.get('listeners', 0) or 0) if track_row else 0
    if not unique_listener_count:
        unique_map = _unique_listeners_by_track(session)
        unique_listener_count = unique_map.get(track_id, 0)

    from routes.user.listening_stats import effective_track_listening_totals

    resolved_listenings = effective_track_listening_totals(
        [int(track_id)],
        {int(track_id): int(track.listenings or 0)},
    ).get(int(track_id), int(track.listenings or 0))

    panel: Dict[str, Any] = {
        'track_id': track_id,
        'title': track.title.upper(),
        'artistname': track.artistname,
        'rank': track_row.get('rank') if track_row else None,
        'glow_bar': track_row.get('glow_bar', glow_bar(1)) if track_row else glow_bar(1),
        'state': track_row.get('state', 'QUIET') if track_row else 'QUIET',
        'listeners': unique_listener_count,
        'listenings': resolved_listenings,
        'likes': int(track.like_count or 0),
        'boosts': int(track.boost_count or 0),
        'follows': int(track.track_followers_count or 0),
        'mccc_total': totals['mccc'],
        'fuel_total': totals['fuel'],
        'gas_total': totals['gas'],
        'mccc_per_sec': track_row.get('mccc_per_sec', 0) if track_row else 0,
        'fuel_per_sec': track_row.get('fuel_per_sec', 0) if track_row else 0,
        'gas_per_sec': track_row.get('gas_per_sec', 0) if track_row else 0,
        'mccc_per_min': track_row.get('mccc_per_min') if track_row else round_min_rate(mccc_micro * 60.0, 'mccc'),
        'fuel_per_min': track_row.get('fuel_per_min') if track_row else round_min_rate(fuel_micro * 60.0, 'fuel'),
        'gas_per_min': track_row.get('gas_per_min') if track_row else round_min_rate(gas_micro * 60.0, 'gas'),
        'mccc_per_hour': hour_rate_from_row(track_row, 'mccc', mccc_micro),
        'fuel_per_hour': hour_rate_from_row(track_row, 'fuel', fuel_micro),
        'gas_per_hour': hour_rate_from_row(track_row, 'gas', gas_micro),
        'thermo_combo_score': thermo_score,
        'rate_source_mccc': track_row.get('rate_source_mccc') if track_row else None,
        'rate_source_fuel': track_row.get('rate_source_fuel') if track_row else None,
        'rate_source_gas': track_row.get('rate_source_gas') if track_row else None,
        'rate_source_mccc_min': track_row.get('rate_source_mccc_min') if track_row else None,
        'rate_source_fuel_min': track_row.get('rate_source_fuel_min') if track_row else None,
        'rate_source_gas_min': track_row.get('rate_source_gas_min') if track_row else None,
        'pressure': round(p_fin, 4),
        'pressure_current': round(p_cur, 6),
        'pressure_resonance': round(p_res, 6),
        'pressure_delta': round(pressure_delta, 8),
        'attraction': round(float(track.attraction_score or 0), 4),
        'momentum': momentum,
        'momentum_arrows': '▲▲▲' if momentum == 'BULLISH' else ('▼▼▼' if momentum == 'BEARISH' else '▬▬▬'),
        'heat_state': heat.upper(),
        'field_state': fp.get('field_state_label', ''),
        'resonance_crystals': crystals,
        'resonance_points': resonance_pts,
        'resonance_progress': resonance_pts % 103,
        'forecast': forecast,
        'last_events': _recent_events_for_track(session, track_id),
        'hunter_pending_mccc': 0.0,
        'track_image_filename': getattr(track, 'track_image_filename', None),
        'background_image_filename': getattr(track, 'background_image_filename', None),
        'waveform_image_filename': getattr(track, 'waveform_image_filename', None),
        'audio_filename': getattr(track, 'audio_filename', None),
        'video_filename': getattr(track, 'video_filename', None),
        'playback_mode': getattr(track, 'playback_mode', None),
        'video_resolution': getattr(track, 'video_resolution', None),
        'duration': resolve_track_audio_duration(track),
    }

    try:
        from musicchain.core.boom_pressure_engine import enrich_track_dict_with_boom_pressure
        enrich_track_dict_with_boom_pressure(session, panel)
    except Exception:
        pass

    if abs(float(panel.get('pressure_delta') or 0)) < 1e-6 and panel.get('boom_momentum'):
        panel['pressure_delta'] = round(float(panel['boom_momentum']), 8)
        panel['momentum'] = momentum_label_from_delta(panel['pressure_delta'])

    if user_id:
        hunter = session.query(TrackHunterPosition).filter_by(
            user_id=user_id,
            track_id=track_id,
        ).first()
        if hunter:
            panel['hunter_entered_rank'] = hunter.entered_rank
            panel['hunter_best_rank'] = hunter.best_rank_seen
            panel['hunter_pending_mccc'] = float(hunter.reward_pending_mccc or 0)

    return panel


def live_313_cache_refresh_job():
    """APScheduler hook — rebuild cache every 5 seconds."""
    try:
        from app import app
        from extensions import db

        with app.app_context():
            cache = get_live_resource_cache()
            cache.force_refresh(db.session)
    except Exception as exc:
        try:
            from flask import current_app
            current_app.logger.warning('Live-313 cache refresh failed: %s', exc)
        except Exception:
            pass
