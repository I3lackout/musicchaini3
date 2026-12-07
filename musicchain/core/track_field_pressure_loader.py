"""
Load deterministic per-day event vectors for Track Field Pressure (TFPS).

Uses explicit day_labels only — no datetime.now() inside calculations.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Sequence

from sqlalchemy import cast, func
from sqlalchemy.types import Date

from musicchain.core.track_field_pressure import (
    MEMORY_DAYS,
    TrackDayEvents,
    TrackFieldPressureState,
    apply_field_pressure_to_metrics,
    compute_track_field_pressure_state,
    thermal_state_from_heat_state,
)

FROZEN_AFTER_DAYS = 103


def deterministic_day_labels(as_of: date, num_days: int = MEMORY_DAYS) -> List[str]:
    """Build oldest→newest ISO day labels for a rolling lookback ending at as_of inclusive."""
    if num_days < 1:
        return []
    start = as_of - timedelta(days=num_days - 1)
    return [(start + timedelta(days=i)).isoformat() for i in range(num_days)]


def get_13_day_bucket(as_of: date) -> tuple[date, date, int]:
    """
    Anchored 13-day bucket containing as_of (matches playlist/LIA window math).

    Returns (bucket_start, bucket_end_exclusive, window_number).
    """
    anchor = date(2025, 1, 1)
    epoch_days = (as_of - anchor).days
    window_number = epoch_days // MEMORY_DAYS
    bucket_start = anchor + timedelta(days=window_number * MEMORY_DAYS)
    bucket_end_exclusive = bucket_start + timedelta(days=MEMORY_DAYS)
    return bucket_start, bucket_end_exclusive, window_number


def resolve_as_of_date(as_of: Optional[date] = None) -> date:
    """Evaluation day for TFPS — explicit replay date or UTC today."""
    if as_of is not None:
        return as_of
    return date.today()


def _coerce_date(value) -> Optional[date]:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def latest_track_activity_dates(session, track_ids: Sequence[int]) -> Dict[int, date]:
    """Latest listen or interaction date per track, using one query per source."""
    from blockchain_models import TInteraction, UserListening

    ids = [int(t) for t in track_ids if t]
    latest: Dict[int, date] = {}
    if not ids:
        return latest

    for model in (UserListening, TInteraction):
        rows = (
            session.query(model.track_id, func.max(model.timestamp))
            .filter(model.track_id.in_(ids))
            .group_by(model.track_id)
            .all()
        )
        for track_id, timestamp in rows:
            activity_date = _coerce_date(timestamp)
            if activity_date is None:
                continue
            key = int(track_id)
            current = latest.get(key)
            if current is None or activity_date > current:
                latest[key] = activity_date
    return latest


def resolve_track_thermal_state(
    state: Optional[TrackFieldPressureState],
    *,
    last_activity_date: Optional[date] = None,
    uploaded_at: Optional[date] = None,
    as_of: Optional[date] = None,
) -> str:
    """Public thermal state: frozen after 103 quiet days, otherwise TFPS band."""
    heat_state = state.as_dict().get("heat_state") if state is not None else "dormant"
    thermal_state = thermal_state_from_heat_state(str(heat_state or "dormant"))
    if thermal_state != "cold":
        return thermal_state

    reference = _coerce_date(last_activity_date) or _coerce_date(uploaded_at)
    evaluation_day = resolve_as_of_date(as_of)
    if reference and (evaluation_day - reference).days >= FROZEN_AFTER_DAYS:
        return "frozen"
    return thermal_state


def compute_tfps_for_track(
    session,
    track_id: int,
    window_end: Optional[date] = None,
    *,
    as_of: Optional[date] = None,
) -> TrackFieldPressureState:
    """
    Compute TFPS for track at as_of (alias: window_end for API backward compatibility).

    Rolling 13-day lookback ending at as_of — day_label equals as_of, never future bucket end.
    """
    eval_day = resolve_as_of_date(as_of or window_end)
    labels = deterministic_day_labels(eval_day)
    events = fetch_track_day_events(session, track_id, labels)
    return compute_track_field_pressure_state(
        track_id=track_id,
        day_events=events,
        day_index=len(events) - 1 if events else 0,
    )


def tfps_to_response(state: TrackFieldPressureState, as_of: date) -> dict:
    """Full API payload including bucket alignment metadata."""
    payload = state.as_dict()
    bucket_start, bucket_end_excl, bucket_num = get_13_day_bucket(as_of)
    payload["as_of"] = as_of.isoformat()
    payload["window_start"] = bucket_start.isoformat()
    payload["bucket_end_exclusive"] = bucket_end_excl.isoformat()
    payload["bucket_number"] = bucket_num
    payload["lookback_days"] = MEMORY_DAYS
    return payload


def _interaction_counts_by_track_day(
    session,
    track_ids: Sequence[int],
    day_labels: Sequence[str],
    interaction_type: str,
) -> Dict[tuple, int]:
    from blockchain_models import TInteraction

    if not track_ids or not day_labels:
        return {}
    return {
        (int(row.track_id), str(row.d)): int(row.c or 0)
        for row in session.query(
            TInteraction.track_id,
            cast(TInteraction.timestamp, Date).label("d"),
            func.count(TInteraction.id).label("c"),
        )
        .filter(
            TInteraction.track_id.in_(list(track_ids)),
            TInteraction.interaction_type == interaction_type,
        )
        .filter(cast(TInteraction.timestamp, Date).in_(list(day_labels)))
        .group_by(TInteraction.track_id, "d")
        .all()
    }


def fetch_multi_track_day_events(
    session,
    track_ids: Sequence[int],
    day_labels: Sequence[str],
) -> Dict[int, List[TrackDayEvents]]:
    """Batch per-day event vectors for many tracks (sorted oldest→newest per track)."""
    from blockchain_models import UserListening

    ids = [int(t) for t in track_ids if t]
    labels = list(day_labels)
    if not ids or not labels:
        return {}

    listen_day = cast(func.coalesce(UserListening.listened_at, UserListening.timestamp), Date)
    plays_by = {
        (int(row.track_id), str(row.d)): int(row.c or 0)
        for row in session.query(
            UserListening.track_id,
            listen_day.label("d"),
            func.count(UserListening.id).label("c"),
        )
        .filter(UserListening.track_id.in_(ids))
        .filter(listen_day.in_(labels))
        .group_by(UserListening.track_id, "d")
        .all()
    }
    likes_by = _interaction_counts_by_track_day(session, ids, labels, "like")
    boosts_by = _interaction_counts_by_track_day(session, ids, labels, "boost")
    follows_by = _interaction_counts_by_track_day(session, ids, labels, "follow")
    downloads_by = _interaction_counts_by_track_day(session, ids, labels, "download")
    comments_by = _interaction_counts_by_track_day(session, ids, labels, "comment")

    from routes.helpers.triad_helpers import fetch_triad_day_stats

    triad_by = fetch_triad_day_stats(session, ids, labels)

    out: Dict[int, List[TrackDayEvents]] = {}
    for tid in ids:
        series: List[TrackDayEvents] = []
        for label in sorted(labels):
            key = (tid, label)
            triad = triad_by.get(key, {})
            series.append(
                TrackDayEvents(
                    day_label=label,
                    plays=plays_by.get(key, 0),
                    likes=likes_by.get(key, 0),
                    boosts=boosts_by.get(key, 0),
                    comments=comments_by.get(key, 0),
                    follows=follows_by.get(key, 0),
                    downloads=downloads_by.get(key, 0),
                    triad_commits=int(triad.get("commits", 0)),
                    triad_stabilizer_sum=float(triad.get("stabilizer_sum", 0)),
                )
            )
        out[tid] = series
    return out


def batch_compute_tfps_for_tracks(
    session,
    track_ids: Sequence[int],
    *,
    as_of: Optional[date] = None,
) -> Dict[int, TrackFieldPressureState]:
    """Batch TFPS for many tracks — one grouped query set instead of N×single-track loads."""
    eval_day = resolve_as_of_date(as_of)
    labels = deterministic_day_labels(eval_day)
    events_by_track = fetch_multi_track_day_events(session, track_ids, labels)
    day_index = len(labels) - 1 if labels else 0
    return {
        int(tid): compute_track_field_pressure_state(
            track_id=int(tid),
            day_events=events_by_track.get(int(tid), []),
            day_index=day_index,
        )
        for tid in track_ids
        if tid
    }


def fetch_track_day_events(
    session,
    track_id: int,
    day_labels: Sequence[str],
) -> List[TrackDayEvents]:
    """Load per-day event counts for one track (sorted by day_label ascending)."""
    from blockchain_models import TInteraction, UserListening

    if not day_labels:
        return []

    labels = list(day_labels)
    listen_day = cast(func.coalesce(UserListening.listened_at, UserListening.timestamp), Date)
    plays_by_day = {
        str(row.d): int(row.c or 0)
        for row in session.query(
            listen_day.label("d"),
            func.count(UserListening.id).label("c"),
        )
        .filter(UserListening.track_id == track_id)
        .filter(listen_day.in_(labels))
        .group_by("d")
        .all()
    }

    def _counts_for(interaction_type: str) -> dict:
        return {
            str(row.d): int(row.c or 0)
            for row in session.query(
                cast(TInteraction.timestamp, Date).label("d"),
                func.count(TInteraction.id).label("c"),
            )
            .filter(
                TInteraction.track_id == track_id,
                TInteraction.interaction_type == interaction_type,
            )
            .filter(cast(TInteraction.timestamp, Date).in_(labels))
            .group_by("d")
            .all()
        }

    likes_by_day = _counts_for("like")
    boosts_by_day = _counts_for("boost")
    follows_by_day = _counts_for("follow")
    downloads_by_day = _counts_for("download")
    comments_by_day = _counts_for("comment")

    from routes.helpers.triad_helpers import fetch_triad_day_stats

    triad_by = fetch_triad_day_stats(session, [track_id], labels)

    series: List[TrackDayEvents] = []
    for label in sorted(labels):
        triad = triad_by.get((int(track_id), label), {})
        series.append(
            TrackDayEvents(
                day_label=label,
                plays=plays_by_day.get(label, 0),
                likes=likes_by_day.get(label, 0),
                boosts=boosts_by_day.get(label, 0),
                comments=comments_by_day.get(label, 0),
                follows=follows_by_day.get(label, 0),
                downloads=downloads_by_day.get(label, 0),
                triad_commits=int(triad.get("commits", 0)),
                triad_stabilizer_sum=float(triad.get("stabilizer_sum", 0)),
            )
        )
    return series


def apply_field_pressure_to_metrics_with_meta(
    metrics: dict,
    tfps: TrackFieldPressureState,
    as_of: date,
) -> dict:
    """Apply TFPS transform; field_pressure includes bucket metadata."""
    result = apply_field_pressure_to_metrics(metrics, tfps)
    result["field_pressure"] = tfps_to_response(tfps, as_of)
    return result


def enrich_track_metrics_with_field_pressure(
    session,
    track_id: int,
    metrics: dict,
    window_end: Optional[date] = None,
) -> dict:
    """Apply TFPS resource transform to a _collect_metrics-style dict."""
    eval_day = resolve_as_of_date(window_end)
    tfps = compute_tfps_for_track(session, track_id, as_of=eval_day)
    return apply_field_pressure_to_metrics_with_meta(metrics, tfps, eval_day)


def enrich_progression_with_field_pressure(
    session,
    track_id: int,
    progression: dict,
    window_end: Optional[date] = None,
) -> dict:
    """Apply TFPS to compute_progression_json-style flat progression dict."""
    eval_day = resolve_as_of_date(window_end)
    tfps = compute_tfps_for_track(session, track_id, as_of=eval_day)
    base = {
        "roles": {
            "combined": {
                "mccc": float(progression.get("mccc", 0) or 0),
                "fuel": float(progression.get("fuel", 0) or 0),
                "gas": float(progression.get("gas", 0) or 0),
            }
        },
        "totals": {
            "mccc": float(progression.get("mccc", 0) or 0),
            "fuel": float(progression.get("fuel", 0) or 0),
            "gas": float(progression.get("gas", 0) or 0),
        },
        "roi": float(progression.get("roi", 0) or 0),
    }
    pressured = apply_field_pressure_to_metrics_with_meta(base, tfps, eval_day)
    out = dict(progression)
    out["mccc"] = pressured["totals"]["mccc"]
    out["fuel"] = pressured["totals"]["fuel"]
    out["gas"] = pressured["totals"]["gas"]
    out["roi"] = pressured["roi"]
    out["field_pressure"] = pressured["field_pressure"]
    out["base_mccc"] = float(progression.get("mccc", 0) or 0)
    out["base_fuel"] = float(progression.get("fuel", 0) or 0)
    out["base_gas"] = float(progression.get("gas", 0) or 0)
    return out


def batch_enrich_progressions_with_field_pressure(
    session,
    progressions_by_track_id: Dict[int, dict],
    window_end: Optional[date] = None,
) -> Dict[int, dict]:
    """Apply TFPS to a dictionary of {track_id: progression_dict} in batch without N+1 lazy queries."""
    if not progressions_by_track_id:
        return {}

    eval_day = resolve_as_of_date(window_end)
    track_ids = [int(tid) for tid in progressions_by_track_id.keys() if tid]
    tfps_by_track = batch_compute_tfps_for_tracks(session, track_ids, as_of=eval_day)

    out = {}
    for tid, progression in progressions_by_track_id.items():
        tfps = tfps_by_track.get(tid)
        if not tfps:
            out[tid] = dict(progression)
            continue
        base = {
            "roles": {
                "combined": {
                    "mccc": float(progression.get("mccc", 0) or 0),
                    "fuel": float(progression.get("fuel", 0) or 0),
                    "gas": float(progression.get("gas", 0) or 0),
                }
            },
            "totals": {
                "mccc": float(progression.get("mccc", 0) or 0),
                "fuel": float(progression.get("fuel", 0) or 0),
                "gas": float(progression.get("gas", 0) or 0),
            },
            "roi": float(progression.get("roi", 0) or 0),
        }
        pressured = apply_field_pressure_to_metrics_with_meta(base, tfps, eval_day)
        p = dict(progression)
        p["mccc"] = pressured["totals"]["mccc"]
        p["fuel"] = pressured["totals"]["fuel"]
        p["gas"] = pressured["totals"]["gas"]
        p["roi"] = pressured["roi"]
        p["field_pressure"] = pressured["field_pressure"]
        p["base_mccc"] = float(progression.get("mccc", 0) or 0)
        p["base_fuel"] = float(progression.get("fuel", 0) or 0)
        p["base_gas"] = float(progression.get("gas", 0) or 0)
        out[tid] = p
    return out


def batch_enrich_track_metrics_with_field_pressure(
    session,
    metrics_by_track_id: Dict[int, dict],
    window_end: Optional[date] = None,
) -> Dict[int, dict]:
    """Apply TFPS to a dictionary of {track_id: metrics_dict} in batch without N+1 lazy queries."""
    if not metrics_by_track_id:
        return {}

    eval_day = resolve_as_of_date(window_end)
    track_ids = [int(tid) for tid in metrics_by_track_id.keys() if tid]
    tfps_by_track = batch_compute_tfps_for_tracks(session, track_ids, as_of=eval_day)

    out = {}
    for tid, metrics in metrics_by_track_id.items():
        tfps = tfps_by_track.get(tid)
        if not tfps:
            out[tid] = dict(metrics)
            continue
        out[tid] = apply_field_pressure_to_metrics_with_meta(metrics, tfps, eval_day)
    return out
