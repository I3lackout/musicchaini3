"""Load listen_triad events from event store + soul state accessors."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Mapping, Optional, Sequence

from extensions import db
from musicchain.core.listen_triad import (
    MEMORY_DAYS,
    FOUNDING_LISTENER_RANK_MAX,
)


def listener_is_founding(listener_id: int) -> bool:
    """Early cohort — boosts ritual score without hardcoding any track."""
    return int(listener_id) <= FOUNDING_LISTENER_RANK_MAX


def _parse_tx_data(raw) -> Dict[str, Any]:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}


def _events_from_triad_event_rows(
    track_id: int,
    *,
    days: int,
    limit: int,
) -> List[Dict[str, Any]]:
    from musicchain.models.triad_soul_store import ListenTriadEventRow

    since = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.session.query(ListenTriadEventRow)
        .filter(
            ListenTriadEventRow.track_id == int(track_id),
            ListenTriadEventRow.committed_at >= since,
        )
        .order_by(ListenTriadEventRow.committed_at.desc())
        .limit(limit)
        .all()
    )
    events: List[Dict[str, Any]] = []
    for row in rows:
        events.append({
            "event_id": row.event_id,
            "track_id": int(row.track_id),
            "listener_id": int(row.listener_id),
            "creator_id": int(row.creator_id),
            "seconds": float(row.seconds or 0),
            "stabilizer": float(row.stabilizer or 0),
            "listener_is_founding": bool(row.listener_is_founding),
            "payload": dict(row.payload or {}),
        })
    return events


def _events_from_chain_transactions(
    track_id: int,
    *,
    days: int,
    limit: int,
) -> List[Dict[str, Any]]:
    from blockchain_models import TransactionModel

    since = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.session.query(TransactionModel)
        .filter(
            TransactionModel.track_id == int(track_id),
            TransactionModel.tx_type == "listen_summary",
            TransactionModel.timestamp >= since,
        )
        .order_by(TransactionModel.timestamp.desc())
        .limit(limit)
        .all()
    )
    events: List[Dict[str, Any]] = []
    for row in rows:
        data = _parse_tx_data(row.data)
        if data.get("tx_family") != "listen_triad" and data.get("tx_type_alias") != "listen_triad":
            if not data.get("listener_id"):
                continue
            events.append({
                "event_id": data.get("event_id"),
                "track_id": int(track_id),
                "listener_id": int(data.get("listener_id")),
                "creator_id": int(data.get("creator_id") or 0),
                "seconds": float(data.get("delta_playtime") or 0),
                "stabilizer": 0.75,
                "listener_is_founding": listener_is_founding(int(data.get("listener_id"))),
                "payload": data,
            })
            continue
        events.append({
            "event_id": data.get("event_id"),
            "track_id": int(data.get("track_id") or track_id),
            "listener_id": int(data.get("listener_id") or 0),
            "creator_id": int(data.get("creator_id") or 0),
            "seconds": float(data.get("seconds") or data.get("delta_playtime") or 0),
            "stabilizer": float(data.get("stabilizer") or 0),
            "listener_is_founding": bool(data.get("listener_is_founding")),
            "payload": data,
        })
    return events


def fetch_network_triad_events_between(
    start: datetime,
    end: datetime,
    *,
    limit: int = 100000,
) -> List[Dict[str, Any]]:
    """Network-wide listen_triad rows in [start, end) for settlement / attention source."""
    try:
        from musicchain.models.triad_soul_store import ListenTriadEventRow

        rows = (
            db.session.query(ListenTriadEventRow)
            .filter(
                ListenTriadEventRow.committed_at >= start,
                ListenTriadEventRow.committed_at < end,
            )
            .order_by(ListenTriadEventRow.committed_at.desc())
            .limit(int(limit))
            .all()
        )
        return [
            {
                "event_id": row.event_id,
                "track_id": int(row.track_id),
                "listener_id": int(row.listener_id),
                "creator_id": int(row.creator_id),
                "seconds": float(row.seconds or 0),
                "stabilizer": float(row.stabilizer or 0),
                "listener_is_founding": bool(row.listener_is_founding),
            }
            for row in rows
        ]
    except Exception:
        return []


def fetch_listen_triad_events(
    track_id: int,
    *,
    days: int = MEMORY_DAYS,
    limit: int = 500,
) -> List[Dict[str, Any]]:
    """Event store first (listen_triad_events), chain txs as legacy fallback."""
    try:
        events = _events_from_triad_event_rows(track_id, days=days, limit=limit)
        if events:
            return events
    except Exception:
        pass
    return _events_from_chain_transactions(track_id, days=days, limit=limit)


def fetch_listen_triad_events_for_economy(
    track_id: int,
    *,
    limit: int = 10000,
) -> List[Dict[str, Any]]:
    """All listen_triad events for economy replay (no memory window cap)."""
    try:
        events = _events_from_triad_event_rows(
            track_id,
            days=36500,
            limit=limit,
        )
        if events:
            return events
    except Exception:
        pass
    return _events_from_chain_transactions(track_id, days=36500, limit=limit)


def fetch_triad_day_stats(
    session,
    track_ids: Sequence[int],
    day_labels: Sequence[str],
) -> Dict[tuple, Dict[str, float]]:
    """Per (track_id, day_label): triad commit counts + stabilizer sum for TFPS."""
    from blockchain_models import TransactionModel
    from sqlalchemy import cast
    from sqlalchemy.types import Date

    ids = [int(t) for t in track_ids if t]
    labels = {str(d) for d in day_labels}
    if not ids or not labels:
        return {}

    since_label = min(labels)
    rows = (
        session.query(TransactionModel)
        .filter(
            TransactionModel.track_id.in_(ids),
            TransactionModel.tx_type == "listen_summary",
            cast(TransactionModel.timestamp, Date) >= since_label,
        )
        .all()
    )

    stats: Dict[tuple, Dict[str, float]] = {}
    for row in rows:
        data = _parse_tx_data(row.data)
        day = str(row.timestamp.date()) if row.timestamp else ""
        if day not in labels:
            continue
        key = (int(row.track_id), day)
        bucket = stats.setdefault(key, {"commits": 0.0, "stabilizer_sum": 0.0})
        bucket["commits"] += 1.0
        stab = data.get("stabilizer")
        if stab is not None:
            bucket["stabilizer_sum"] += float(stab)
        elif data.get("listener_id"):
            bucket["stabilizer_sum"] += 0.75
    return stats


def fetch_latest_listen_triad_events_batch(
    track_ids: Sequence[int],
    *,
    days: int = MEMORY_DAYS,
    per_track_limit: int = 1,
) -> Dict[int, List[Dict[str, Any]]]:
    """Batch-load the newest listen_triad events per track without N+1 queries."""
    clean_ids = [int(tid) for tid in dict.fromkeys(track_ids) if tid]
    grouped: Dict[int, List[Dict[str, Any]]] = {tid: [] for tid in clean_ids}
    if not clean_ids or per_track_limit <= 0:
        return grouped

    since = datetime.utcnow() - timedelta(days=days)
    try:
        from musicchain.models.triad_soul_store import ListenTriadEventRow

        rows = (
            db.session.query(
                ListenTriadEventRow.event_id,
                ListenTriadEventRow.track_id,
                ListenTriadEventRow.listener_id,
                ListenTriadEventRow.creator_id,
                ListenTriadEventRow.seconds,
                ListenTriadEventRow.stabilizer,
                ListenTriadEventRow.listener_is_founding,
            )
            .filter(
                ListenTriadEventRow.track_id.in_(clean_ids),
                ListenTriadEventRow.committed_at >= since,
            )
            .order_by(ListenTriadEventRow.committed_at.desc())
            .all()
        )
        for row in rows:
            tid = int(row.track_id)
            bucket = grouped.get(tid)
            if bucket is not None and len(bucket) < per_track_limit:
                bucket.append({
                    "event_id": row.event_id,
                    "track_id": tid,
                    "listener_id": int(row.listener_id),
                    "creator_id": int(row.creator_id),
                    "seconds": float(row.seconds or 0),
                    "stabilizer": float(row.stabilizer or 0),
                    "listener_is_founding": bool(row.listener_is_founding),
                    "payload": {},
                })
    except Exception:
        pass

    missing_ids = [tid for tid, bucket in grouped.items() if not bucket]
    if missing_ids:
        try:
            from blockchain_models import TransactionModel

            legacy_rows = (
                db.session.query(TransactionModel.track_id, TransactionModel.data)
                .filter(
                    TransactionModel.track_id.in_(missing_ids),
                    TransactionModel.tx_type == "listen_summary",
                    TransactionModel.timestamp >= since,
                )
                .order_by(TransactionModel.timestamp.desc())
                .all()
            )
            for row in legacy_rows:
                tid = int(row.track_id or 0)
                bucket = grouped.get(tid)
                if bucket is None or len(bucket) >= per_track_limit:
                    continue
                data = _parse_tx_data(row.data)
                if data.get("tx_family") != "listen_triad" and data.get("tx_type_alias") != "listen_triad":
                    if not data.get("listener_id"):
                        continue
                    lid = int(data.get("listener_id"))
                    bucket.append({
                        "event_id": data.get("event_id"),
                        "track_id": tid,
                        "listener_id": lid,
                        "creator_id": int(data.get("creator_id") or 0),
                        "seconds": float(data.get("delta_playtime") or 0),
                        "stabilizer": 0.75,
                        "listener_is_founding": listener_is_founding(lid),
                        "payload": data,
                    })
                    continue
                bucket.append({
                    "event_id": data.get("event_id"),
                    "track_id": int(data.get("track_id") or tid),
                    "listener_id": int(data.get("listener_id") or 0),
                    "creator_id": int(data.get("creator_id") or 0),
                    "seconds": float(data.get("seconds") or data.get("delta_playtime") or 0),
                    "stabilizer": float(data.get("stabilizer") or 0),
                    "listener_is_founding": bool(data.get("listener_is_founding")),
                    "payload": data,
                })
        except Exception:
            pass
    return grouped


def resolve_listener_names(listener_ids: Sequence[int]) -> Dict[int, str]:
    """Batch-resolve User usernames for listener IDs in one query."""
    clean_ids = [int(lid) for lid in dict.fromkeys(listener_ids) if lid]
    if not clean_ids:
        return {}
    try:
        from blockchain_models import User

        rows = db.session.query(User.id, User.username).filter(User.id.in_(clean_ids)).all()
        return {int(uid): (uname or f"user{uid}") for uid, uname in rows}
    except Exception:
        return {}


def _recent_triad_messages(
    events: Sequence[Mapping[str, Any]],
    *,
    identity: Optional[Any] = None,
    track_title: str = "",
    listener_names: Optional[Mapping[int, str]] = None,
    limit: int = 12,
) -> List[Dict[str, Any]]:
    recent_messages: List[Dict[str, Any]] = []
    label = track_title or "this track"
    if identity is not None:
        label = getattr(identity, "display_title", lambda: label)() or label
    sliced = list(events[:limit])
    if not sliced:
        return recent_messages
    names_map = dict(listener_names or {})
    missing_lids = [int(ev["listener_id"]) for ev in sliced if ev.get("listener_id") and int(ev["listener_id"]) not in names_map]
    if missing_lids:
        names_map.update(resolve_listener_names(missing_lids))
    for ev in sliced:
        lid = ev.get("listener_id")
        lname = names_map.get(int(lid)) if lid else None
        lname = lname or f"user{lid}"
        recent_messages.append({
            "event_id": ev.get("event_id"),
            "activist": f"You listened to {label}",
            "creator": f"{lname} listened to {label}",
            "stabilizer": ev.get("stabilizer"),
            "listener_is_founding": ev.get("listener_is_founding"),
        })
    return recent_messages


def build_track_state(
    track_id: int,
    *,
    replay: bool = False,
    as_of: Optional[date] = None,
):
    from musicchain.core.track_state import TrackState

    soul = get_track_soul_state(int(track_id), replay=replay, as_of=as_of)
    return TrackState.from_track_soul_state(soul)


def batch_get_track_states(
    track_ids: Sequence[int],
    *,
    replay: bool = False,
    as_of: Optional[date] = None,
) -> Dict[int, Any]:
    from musicchain.core.track_state import TrackState

    out: Dict[int, TrackState] = {}
    for soul in batch_get_track_soul_states(track_ids, replay=replay, as_of=as_of).values():
        out[int(soul.track_id)] = TrackState.from_track_soul_state(soul)
    return out


def build_track_soul_payload(
    track_id: int,
    *,
    track_title: str = "",
    replay: bool = False,
) -> Dict[str, Any]:
    """View-layer soul payload — identity resolved via TrackRegistry."""
    from musicchain.identity.track_registry import get_track_identity
    from musicchain.presentation.track_view import legacy_soul_payload

    identity = get_track_identity(db.session, int(track_id))
    state = build_track_state(int(track_id), replay=replay)
    events = fetch_listen_triad_events(track_id)
    recent = _recent_triad_messages(events, identity=identity, track_title=track_title)
    return legacy_soul_payload(identity, state, recent_triads=recent)


def get_track_soul_state(
    track_id: int,
    *,
    replay: bool = False,
    as_of: Optional[date] = None,
):
    from routes.playtime.listen_commit_reducer import get_track_soul_state as _load

    return _load(db.session, int(track_id), replay=replay, as_of=as_of)


def batch_get_track_soul_states(
    track_ids: Sequence[int],
    *,
    replay: bool = False,
    as_of: Optional[date] = None,
) -> Dict[int, Any]:
    """One canonical TrackSoulState per track — batched snapshot read when available."""
    from routes.playtime.listen_commit_reducer import batch_load_or_reduce_track_soul_states

    return batch_load_or_reduce_track_soul_states(
        db.session,
        track_ids,
        replay=replay,
        as_of=as_of,
    )
