"""
Matrix Flow Terminal — micro-event stream + resource flow diagram.

Sits on top of Live-313 cache (velocity/weight unchanged). Polls recent ledger
events into a ring buffer; UI streams them at 1s while buffer refreshes ~2s.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, List, Optional, Set

from sqlalchemy import desc

from musicchain.core.live_resource_terminal import (
    LIVE_313_LIMIT,
    get_live_resource_cache,
    hour_rate_from_row,
)

MATRIX_EVENT_BUFFER_SIZE = 120
MATRIX_REFRESH_INTERVAL_SEC = 2.0
MATRIX_UI_REFRESH_SEC = 1.0
MATRIX_LOOKBACK_SEC = 180
BAR_WIDTH = 20

FLOW_LISTENER_SHARE = 0.35
FLOW_CREATOR_SHARE = 0.40
FLOW_CHAIN_SHARE = 0.25


def _bar(value: float, max_value: float, width: int = BAR_WIDTH) -> str:
    if max_value <= 0:
        return '░' * width
    filled = int(round((float(value) / float(max_value)) * width))
    filled = max(0, min(width, filled))
    return '█' * filled + '░' * (width - filled)


def _fmt_micro(value: float, signed: bool = True) -> str:
    v = float(value or 0)
    if signed:
        sign = '+' if v >= 0 else ''
        return f'{sign}{v:.10f}'.rstrip('0').rstrip('.') if abs(v) < 1 else f'{sign}{v:.6f}'
    return f'{v:.10f}'.rstrip('0').rstrip('.')


def _resource_stream_parts(mccc: float, fuel: float, gas: float) -> List[str]:
    """All non-zero resource deltas for micro-event stream (MCCC · FUEL · GAS)."""
    parts: List[str] = []
    for value, label in ((mccc, 'MCCC'), (fuel, 'FUEL'), (gas, 'GAS')):
        if abs(float(value or 0)) > 1e-15:
            parts.append(f'{_fmt_micro(value)} {label}')
    return parts


def _ledger_event_lines(
    mccc: float,
    fuel: float,
    gas: float,
    label: str,
    title: str,
    *,
    force_triple: bool = False,
) -> Dict[str, Any]:
    """
    Build matrix stream lines. Listening events always surface MCCC + FUEL + GAS
    when force_triple=True (shows zeros explicitly if ledger row is sparse).
    """
    parts = _resource_stream_parts(mccc, fuel, gas)
    if force_triple and len(parts) < 3:
        parts = [
            f'{_fmt_micro(mccc)} MCCC',
            f'{_fmt_micro(fuel)} FUEL',
            f'{_fmt_micro(gas)} GAS',
        ]
    matrix_lines = parts if parts else [_fmt_micro(mccc)]
    return {
        'matrix_line': ' · '.join(matrix_lines),
        'matrix_lines': matrix_lines,
        'line': f'{" · ".join(matrix_lines)} · {label} · {title}',
        'detail': label,
    }


def _event_key(source: str, row_id: int) -> str:
    return f'{source}:{row_id}'


@dataclass
class MatrixFlowCache:
    lock: threading.RLock = field(default_factory=threading.RLock)
    built_at: float = 0.0
    rebuild_interval: float = MATRIX_REFRESH_INTERVAL_SEC
    events: Deque[Dict[str, Any]] = field(default_factory=lambda: deque(maxlen=MATRIX_EVENT_BUFFER_SIZE))
    seen_keys: Set[str] = field(default_factory=set)
    last_poll_utc: Optional[datetime] = None
    global_flow: Dict[str, Any] = field(default_factory=dict)

    def needs_rebuild(self) -> bool:
        return (time.monotonic() - self.built_at) >= self.rebuild_interval

    def get_events(self, track_id: Optional[int] = None, limit: int = 80) -> List[Dict[str, Any]]:
        with self.lock:
            items = list(self.events)
        if track_id is not None:
            items = [e for e in items if e.get('track_id') == track_id or e.get('track_id') is None]
        return items[:limit]

    def refresh(self, session) -> None:
        with self.lock:
            new_events = _poll_micro_events(session, self.last_poll_utc, self.seen_keys)
            for ev in new_events:
                key = ev.get('key')
                if key and key not in self.seen_keys:
                    self.seen_keys.add(key)
                    self.events.appendleft(ev)
            if len(self.seen_keys) > MATRIX_EVENT_BUFFER_SIZE * 3:
                self.seen_keys = {e.get('key') for e in self.events if e.get('key')}
            self.last_poll_utc = datetime.utcnow()
            self.global_flow = _aggregate_flow_rates(self.events)
            self.built_at = time.monotonic()

    def refresh_if_stale(self, session) -> None:
        if self.needs_rebuild():
            self.refresh(session)


_matrix_cache = MatrixFlowCache()


def get_matrix_flow_cache() -> MatrixFlowCache:
    return _matrix_cache


def _poll_micro_events(
    session,
    since: Optional[datetime],
    seen_keys: Set[str],
) -> List[Dict[str, Any]]:
    from blockchain_models import MusicChainLog, PlayValidationModel, TInteraction, Track

    cutoff = datetime.utcnow() - timedelta(seconds=MATRIX_LOOKBACK_SEC)
    if since and since > cutoff:
        cutoff = since - timedelta(seconds=1)

    events: List[Dict[str, Any]] = []
    track_titles: Dict[int, str] = {}

    def title_for(tid: Optional[int]) -> str:
        if not tid:
            return 'CHAIN'
        if tid not in track_titles:
            t = session.get(Track, tid)
            track_titles[tid] = (t.title.upper() if t and t.title else f'TRACK #{tid}')
        return track_titles[tid]

    logs = session.query(MusicChainLog).filter(
        MusicChainLog.timestamp >= cutoff,
    ).order_by(desc(MusicChainLog.id)).limit(60).all()

    for row in logs:
        key = _event_key('mcl', row.id)
        if key in seen_keys:
            continue
        reason = (row.reason or '').lower()
        if 'listening' in reason or 'playtime' in reason:
            kind = 'listen_validated'
            label = 'playtime validated'
        elif 'tinteraction' in reason or 'interaction' in reason:
            kind = 'interaction'
            label = 'interaction resource'
        else:
            kind = 'ledger'
            label = row.reason or 'resource flow'

        mccc = float(row.mccc_delta or 0)
        fuel = float(row.fuel_delta or 0)
        gas = float(row.gas_delta or 0)
        tid = int(row.track_id) if row.track_id else None
        title = title_for(tid)

        is_listen = kind == 'listen_validated'
        formatted = _ledger_event_lines(
            mccc, fuel, gas, label, title, force_triple=is_listen,
        )

        events.append({
            'key': key,
            'id': key,
            'ts': (row.timestamp or datetime.utcnow()).isoformat(),
            'track_id': tid,
            'track_title': title,
            'kind': kind,
            'mccc': mccc,
            'fuel': fuel,
            'gas': gas,
            'matrix_line': formatted['matrix_line'],
            'matrix_lines': formatted['matrix_lines'],
            'line': formatted['line'],
            'detail': formatted['detail'],
        })

    interactions = session.query(TInteraction).filter(
        TInteraction.timestamp >= cutoff,
    ).order_by(desc(TInteraction.id)).limit(40).all()

    for row in interactions:
        key = _event_key('tia', row.id)
        if key in seen_keys:
            continue
        itype = (row.interaction_type or 'interaction').lower()
        tid = int(row.track_id)
        title = title_for(tid)
        events.append({
            'key': key,
            'id': key,
            'ts': (row.timestamp or datetime.utcnow()).isoformat(),
            'track_id': tid,
            'track_title': title,
            'kind': itype,
            'mccc': 0.0,
            'fuel': 0.0,
            'gas': 0.0,
            'matrix_line': f'+ {itype.upper()}',
            'line': f'+ {itype} · {title}',
            'detail': f'{itype} signal',
        })

    try:
        from blockchain_models import PlaySessionModel

        validations = session.query(PlayValidationModel).filter(
            PlayValidationModel.validated_at >= cutoff,
            PlayValidationModel.valid.is_(True),
        ).order_by(desc(PlayValidationModel.id)).limit(30).all()

        for row in validations:
            key = _event_key('pv', row.id)
            if key in seen_keys:
                continue
            tid = None
            if row.play_session_id:
                ps = session.get(PlaySessionModel, row.play_session_id)
                if ps:
                    tid = int(ps.track_id)
            title = title_for(tid)
            threshold = getattr(row, 'threshold', '') or 'validated'
            events.append({
                'key': key,
                'id': key,
                'ts': (row.validated_at or datetime.utcnow()).isoformat(),
                'track_id': tid,
                'track_title': title,
                'kind': 'validation',
                'mccc': 0.0,
                'fuel': 0.0,
                'gas': 0.0,
                'matrix_line': _fmt_micro(0.0000001),
                'line': f'+ {threshold} playtime validated · {title}',
                'detail': 'validator checkpoint',
            })
    except Exception:
        pass

    events.sort(key=lambda e: e.get('ts', ''), reverse=True)
    return events


def _aggregate_flow_rates(events: Deque[Dict[str, Any]]) -> Dict[str, float]:
    if not events:
        return {'mccc_per_sec': 0.0, 'fuel_per_sec': 0.0, 'gas_per_sec': 0.0}
    mccc = sum(float(e.get('mccc') or 0) for e in events)
    fuel = sum(float(e.get('fuel') or 0) for e in events)
    gas = sum(float(e.get('gas') or 0) for e in events)
    span = max(MATRIX_LOOKBACK_SEC, 30)
    return {
        'mccc_per_sec': mccc / span,
        'fuel_per_sec': fuel / span,
        'gas_per_sec': gas / span,
    }


def _resolve_flow_row(track_id: int, live313_row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge the top-313 row over the full cache row so non-ranked tracks keep thermo/rates."""
    try:
        row = dict(get_live_resource_cache().tracks_by_id.get(track_id) or {})
    except Exception:
        row = {}
    if live313_row:
        row.update(live313_row)
    return row


def _thermo_fallback(session, track_id: int, row: Dict[str, Any]) -> None:
    """Fill missing thermo-combo fields from a live TFPS computation."""
    if row.get('thermo_combo_score') is not None and row.get('thermo_combo_components') is not None:
        return
    if session is None:
        return
    try:
        from musicchain.core.thermo_combo import enrich_entry_with_thermo_combo
        from musicchain.core.track_field_pressure_loader import compute_tfps_for_track

        probe: Dict[str, Any] = {
            'track_id': track_id,
            'weight_score': float(row.get('weight_score') or 0),
        }
        enrich_entry_with_thermo_combo(
            probe,
            tfps_dict=compute_tfps_for_track(session, track_id).as_dict(),
        )
        if row.get('thermo_combo_score') is None:
            row['thermo_combo_score'] = probe.get('thermo_combo_score')
        if row.get('thermo_combo_components') is None:
            row['thermo_combo_components'] = probe.get('thermo_combo_components')
    except Exception:
        return


def _sec_rate(row: Dict[str, Any], token: str) -> float:
    """Coalesce /s from per_sec, per_min or raw micro-per-sec; 0 when absent."""
    for key, factor in (
        (f'{token}_per_sec', 1.0),
        (f'{token}_per_min', 1.0 / 60.0),
        (f'{token}_per_sec_micro', 1.0),
        (f'{token}_per_hour', 1.0 / 3600.0),
    ):
        value = row.get(key)
        if value is not None:
            try:
                return float(value) * factor
            except (TypeError, ValueError):
                continue
    return 0.0


def build_track_flow_panel(
    track_id: int,
    live313_row: Optional[Dict[str, Any]] = None,
    session=None,
) -> Dict[str, Any]:
    from blockchain_models import Track

    track = session.get(Track, track_id) if session else None
    if not track:
        return {'error': 'Track not found', 'track_id': track_id}

    row = _resolve_flow_row(track_id, live313_row)
    _thermo_fallback(session, track_id, row)

    mccc = float(getattr(track, 'mccc', 0) or 0)
    fuel = float(getattr(track, 'fuel', 0) or 0)
    gas = float(getattr(track, 'gas', 0) or 0)
    peak = max(abs(mccc), abs(fuel), abs(gas), 0.0001)

    def rate_row(token):
        if live313_row and any(
            key in live313_row
            for key in (
                f'{token}_per_hour',
                f'{token}_per_min',
                f'{token}_per_sec',
                f'{token}_per_sec_micro',
            )
        ):
            return live313_row
        return row

    mccc_row, fuel_row, gas_row = rate_row('mccc'), rate_row('fuel'), rate_row('gas')
    mccc_s = _sec_rate(mccc_row, 'mccc')
    fuel_s = _sec_rate(fuel_row, 'fuel')
    gas_s = _sec_rate(gas_row, 'gas')

    def allocated(value, share):
        return round(float(value) * share, 8)

    return {
        'track_id': track_id,
        'rank': row.get('rank'),
        'thermo_combo_score': row.get('thermo_combo_score'),
        'thermo_combo_components': row.get('thermo_combo_components'),
        'title': track.title.upper(),
        'artistname': track.artistname,
        'glow_bar': row.get('glow_bar', ''),
        'state': row.get('state', ''),
        'mccc_per_hour': hour_rate_from_row(mccc_row, 'mccc', mccc_s),
        'fuel_per_hour': hour_rate_from_row(fuel_row, 'fuel', fuel_s),
        'gas_per_hour': hour_rate_from_row(gas_row, 'gas', gas_s),
        'bars': {
            'mccc': {'value': mccc, 'bar': _bar(abs(mccc), peak), 'label': 'MCCC'},
            'fuel': {'value': fuel, 'bar': _bar(abs(fuel), peak), 'label': 'FUEL'},
            'gas': {'value': gas, 'bar': _bar(abs(gas), peak), 'label': 'GAS'},
        },
        'flow_rate_basis': {
            'kind': 'allocation_estimate',
            'shares': {
                'listener_to_track': FLOW_LISTENER_SHARE,
                'track_to_creator': FLOW_CREATOR_SHARE,
                'track_to_chain': FLOW_CHAIN_SHARE,
            },
            'share_sum': FLOW_LISTENER_SHARE + FLOW_CREATOR_SHARE + FLOW_CHAIN_SHARE,
            'note': 'Illustrative split of the displayed live rate; not a ledger transfer breakdown.',
        },
        'flow_rates': {
            'listener_to_track': {
                'mccc_s': allocated(mccc_s, FLOW_LISTENER_SHARE),
                'fuel_s': allocated(fuel_s, FLOW_LISTENER_SHARE),
                'gas_s': allocated(gas_s, FLOW_LISTENER_SHARE),
            },
            'track_to_creator': {
                'mccc_s': allocated(mccc_s, FLOW_CREATOR_SHARE),
                'fuel_s': allocated(fuel_s, FLOW_CREATOR_SHARE),
                'gas_s': allocated(gas_s, FLOW_CREATOR_SHARE),
            },
            'track_to_chain': {
                'mccc_s': allocated(mccc_s, FLOW_CHAIN_SHARE),
                'fuel_s': allocated(fuel_s, FLOW_CHAIN_SHARE),
                'gas_s': allocated(gas_s, FLOW_CHAIN_SHARE),
            },
        },
        'diagram': (
            'LISTENERS ──► TRACK ──► CREATOR\n'
            '                 │\n'
            '                 ▼\n'
            '              CHAIN'
        ),
    }


def build_matrix_payload(
    session,
    track_id: Optional[int] = None,
    live313_payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    cache = get_matrix_flow_cache()
    cache.refresh_if_stale(session)

    live313_payload = live313_payload or {}
    tracks = live313_payload.get('tracks') or []
    live_row = None
    if track_id:
        live_row = next((t for t in tracks if t.get('track_id') == track_id), None)
        if live_row is None:
            try:
                live_row = get_live_resource_cache().tracks_by_id.get(track_id)
            except Exception:
                live_row = None

    if track_id is None and tracks:
        track_id = tracks[0].get('track_id')
        live_row = tracks[0]

    flow_panel = build_track_flow_panel(track_id, live_row, session) if track_id else {}
    events = cache.get_events(track_id=track_id, limit=80)
    if not events:
        events = cache.get_events(track_id=None, limit=80)

    neural = {}
    try:
        from musicchain.core.neural_economy_layer import build_track_neural_profile, build_network_snapshot
        if track_id:
            neural['track'] = build_track_neural_profile(session, track_id)
        neural['network'] = build_network_snapshot(session, limit=12)
    except Exception:
        neural = {}

    return {
        'version': '2.1',
        'built_at': datetime.now(timezone.utc).isoformat(),
        'refresh_sec': MATRIX_UI_REFRESH_SEC,
        'cache_rebuild_sec': MATRIX_REFRESH_INTERVAL_SEC,
        'track_id': track_id,
        'flow': flow_panel,
        'events': events,
        'global_flow': cache.global_flow,
        'network': live313_payload.get('network') or {},
        'tracks': tracks[:LIVE_313_LIMIT] if tracks else [],
        'neural_economy': neural,
        'track_picker': [
            {'track_id': t['track_id'], 'rank': t['rank'], 'title': t['title']}
            for t in tracks[:20]
        ],
    }


def matrix_flow_cache_refresh_job():
    try:
        from app import app
        from extensions import db

        with app.app_context():
            get_matrix_flow_cache().refresh(db.session)
    except Exception as exc:
        try:
            from flask import current_app
            current_app.logger.warning('Matrix flow cache refresh failed: %s', exc)
        except Exception:
            pass
