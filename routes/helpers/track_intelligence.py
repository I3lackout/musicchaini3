"""Read-only Track Intelligence V1 snapshot builder.

Aggregates a track's thermal lifecycle state (-3..+3), listening duration,
community interactions, and economic metrics (McCC, FUEL, GAS) into a single
deterministic data structure that powers the Track Intelligence V1 card and
serves as the future data foundation for Track Universe V0.1.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Sequence
from urllib.parse import quote_plus

ALL_TRACKS_FEED_PER_PAGE = 103

FEED_ALL_SORT_OPTIONS: tuple[dict[str, str], ...] = (
    {"key": "newest", "label": "🆕 Newest"},
    {"key": "mccc", "label": "💎 McCC earned"},
    {"key": "listening", "label": "🎧 Listening"},
    {"key": "interactions", "label": "⚡ Interactions"},
)

_MCCC_PER_SEC_TOTAL = 0.0000003521316 + 0.00000000361 + 0.00000000301


def _field(obj: Any, *names: str, default: Any = None) -> Any:
    """Read the first present non-None field across a dict, nested track, or ORM object."""
    if obj is None:
        return default
    nested = obj.get("track") if isinstance(obj, dict) else getattr(obj, "track", None)
    for name in names:
        if isinstance(obj, dict):
            val = obj.get(name)
        else:
            val = getattr(obj, name, None)
        if val is not None:
            return val
    if nested is not None and nested is not obj:
        for name in names:
            val = nested.get(name) if isinstance(nested, dict) else getattr(nested, name, None)
            if val is not None:
                return val
    return default


def thermal_lifecycle_segments(level: int) -> list[dict[str, Any]]:
    """Map thermal level (-3..+3) onto the 5-segment Track Lifecycle bar."""
    lvl = max(-3, min(3, int(level or 0)))
    return [
        {"key": "cold", "label": "Cold", "active": lvl <= -2, "tone": "cold"},
        {"key": "cooling", "label": "Cooling", "active": lvl <= -1, "tone": "cooling"},
        {"key": "neutral", "label": "Neutral", "active": lvl == 0, "tone": "neutral"},
        {"key": "rising", "label": "Rising", "active": lvl >= 1, "tone": "rising"},
        {"key": "hot", "label": "Hot", "active": lvl >= 2, "tone": "hot"},
    ]

THERMAL_SCALE_STEPS: tuple[tuple[int, str, str, str, str, str], ...] = (
    (-3, "🧊", "Frozen", "Deep-Silence", "Zero-Pulse", "•"),
    (-2, "❄️", "Cold", "Sub-Bass-Drag", "Decelerating", "↘"),
    (-1, "📉", "Cooling Down", "Downstream", "Down-Drift", "↘"),
    (0, "⚖️", "Balanced", "Harmonic", "Steady-Flow", "→"),
    (1, "📈", "Rising", "Upbeat-Pressure", "Up-Drift", "↗"),
    (2, "🌡️", "Uplifting", "High-Resonance", "Accelerating", "↗"),
    (3, "🔥", "Emerging", "Sonic Boom", "Peak-Velocity", "↗"),
)

_STEP_BY_LEVEL = {step[0]: step for step in THERMAL_SCALE_STEPS}


def pressure_to_thermal_level(pressure: float) -> int:
    p = float(pressure or 0.0)
    if p >= 0.75:
        return 3
    if p >= 0.55:
        return 2
    if p >= 0.35:
        return 1
    if p >= 0.15:
        return 0
    if p >= 0.05:
        return -1
    return -2


def format_listening_hours(seconds: float) -> str:
    sec = max(0.0, float(seconds or 0.0))
    hours = sec / 3600.0
    if hours >= 0.1 or sec == 0.0:
        return f"{hours:.1f} h"
    minutes = sec / 60.0
    if minutes >= 1.0:
        return f"{minutes:.1f} m"
    return f"{sec:.0f} s"


def build_track_intelligence_v1(
    track: Any,
    *,
    thermal_status: Any = None,
    tfps_entry: dict[str, Any] | None = None,
    thermal_state_override: str | None = None,
) -> dict[str, Any]:
    """Build a read-only Track Intelligence V1 summary for a track ORM model or card dict."""
    level = 0
    pressure = 0.0
    velocity = 0.0
    raw_state = str(
        thermal_state_override or _field(track, "thermal_state", default="") or ""
    ).lower()

    if thermal_status is not None and hasattr(thermal_status, "level"):
        level = int(getattr(thermal_status, "level", 0) or 0)
        pressure = float(getattr(thermal_status, "pressure", 0.0) or 0.0)
        velocity = float(getattr(thermal_status, "velocity", 0.0) or 0.0)
    elif tfps_entry:
        p_final = float(tfps_entry.get("pressure_final", 0.0) or 0.0)
        p_current = float(tfps_entry.get("pressure_current", 0.0) or 0.0)
        if raw_state == "frozen":
            level = -3
        else:
            level = pressure_to_thermal_level(p_final)
        pressure = p_final
        velocity = p_final - p_current
    else:
        state_map = {"frozen": -3, "cold": -2, "cooling": -1, "neutral": 0, "rising": 1, "hot": 3}
        level = state_map.get(raw_state, 0)

    level = max(-3, min(3, int(level)))
    _, icon, name, pressure_name, velocity_name, direction = _STEP_BY_LEVEL[level]
    level_signed = f"{level:+d}" if level != 0 else "0"

    playtime_seconds = max(0.0, float(_field(track, "playtime", default=0.0) or 0.0))
    listening_hours = round(playtime_seconds / 3600.0, 2)
    listenings_count = int(
        _field(track, "total_received_listenings", "listenings", default=0) or 0
    )

    likes = int(_field(track, "like_count", default=0) or 0)
    boosts = int(_field(track, "boost_count", default=0) or 0)
    comments = int(_field(track, "comment_count", default=0) or 0)
    downloads = int(_field(track, "downloads_count", "download_count", default=0) or 0)
    follows = int(_field(track, "track_followers_count", "follow_count", default=0) or 0)
    interactions_total = likes + boosts + comments + downloads + follows

    raw_mccc = _field(track, "total_mccc", "mccc", "stored_mccc", default=None)
    mccc_earned = float(raw_mccc or 0.0)
    if mccc_earned <= 0.0 and (playtime_seconds > 0.0 or interactions_total > 0):
        mccc_earned = round(
            playtime_seconds * _MCCC_PER_SEC_TOTAL
            + (likes + boosts + comments) * 0.000466
            + follows * 0.025
            + downloads * 0.231,
            10,
        )

    fuel_flow = float(_field(track, "fuel", default=0.0) or 0.0)
    gas_flow = float(
        _field(track, "available_owner_gas", "owner_gas_balance", "gas_balance", "gas", default=0.0)
        or 0.0
    )

    return {
        "track_id": _field(track, "id", "track_id"),
        "title": _field(track, "title", "trackname", default="Untitled") or "Untitled",
        "creator": _field(track, "artistname", "original_artist", default="Unknown") or "Unknown",
        "thermal_level": level,
        "thermal_level_signed": level_signed,
        "thermal_icon": icon,
        "thermal_name": name,
        "thermal_badge": f"{icon} {level_signed} {name}",
        "thermal_pressure_name": pressure_name,
        "thermal_velocity_name": velocity_name,
        "thermal_direction": direction,
        "pressure": pressure,
        "velocity": velocity,
        "lifecycle_segments": thermal_lifecycle_segments(level),
        "mccc_earned": mccc_earned,
        "mccc_earned_fmt": f"{mccc_earned:.4f}",
        "fuel_flow": fuel_flow,
        "gas_flow": gas_flow,
        "listening_seconds": playtime_seconds,
        "listening_hours": listening_hours,
        "listening_display": format_listening_hours(playtime_seconds),
        "listenings_count": listenings_count,
        "interactions_total": interactions_total,
        "interactions_breakdown": {
            "likes": likes,
            "boosts": boosts,
            "comments": comments,
            "downloads": downloads,
            "follows": follows,
        },
    }


def attach_track_intelligence_to_items(
    session: Any,
    items: Sequence[dict[str, Any]] | dict[str, Sequence[dict[str, Any]]],
) -> Any:
    """Attach Track Intelligence V1 (incl. TFPS thermal state) onto feed or spotlight dicts."""
    if isinstance(items, dict):
        item_list = [entry for group in items.values() for entry in (group or [])]
    else:
        item_list = list(items or [])
    if not item_list:
        return items

    track_ids: list[int] = []
    for item in item_list:
        tid = _field(item, "id", "track_id")
        if tid is not None:
            try:
                track_ids.append(int(tid))
            except (TypeError, ValueError):
                pass

    readings: dict[int, Any] = {}
    latest_activity: dict[int, Any] = {}
    as_of = None
    if session is not None and track_ids:
        try:
            from musicchain.core.track_field_pressure_loader import (
                batch_compute_tfps_for_tracks,
                latest_track_activity_dates,
                resolve_as_of_date,
                resolve_track_thermal_state,
            )

            as_of = resolve_as_of_date()
            readings = batch_compute_tfps_for_tracks(session, track_ids, as_of=as_of)
            latest_activity = latest_track_activity_dates(session, track_ids)
        except Exception:
            readings = {}
            latest_activity = {}
            resolve_track_thermal_state = None
    else:
        resolve_track_thermal_state = None

    for item in item_list:
        tid = _field(item, "id", "track_id")
        tid_int = int(tid) if tid is not None else None
        reading = readings.get(tid_int) if tid_int is not None else None
        tfps_dict = reading.as_dict() if reading is not None and hasattr(reading, "as_dict") else None
        thermal_state_override = None
        if resolve_track_thermal_state is not None and tid_int is not None:
            try:
                thermal_state_override = resolve_track_thermal_state(
                    reading,
                    last_activity_date=latest_activity.get(tid_int),
                    uploaded_at=_field(item, "uploaded_at"),
                    as_of=as_of,
                )
            except Exception:
                thermal_state_override = None
        item["intel"] = build_track_intelligence_v1(
            item,
            tfps_entry=tfps_dict,
            thermal_state_override=thermal_state_override,
        )
        if thermal_state_override and not item.get("thermal_state"):
            item["thermal_state"] = thermal_state_override
    return items


def build_all_tracks_feed_page(
    session: Any,
    *,
    page: int = 1,
    per_page: int = ALL_TRACKS_FEED_PER_PAGE,
    discovery: str = "",
    thermal: str = "",
    sort: str = "newest",
    genre: str = "",
    q: str = "",
) -> dict[str, Any]:
    """Build one paginated page (1x3 hero + 3x3 grids, 103/page) for /feed/all."""
    from sqlalchemy import func, or_
    from blockchain_models import Track, User, UserListening
    from routes.helpers.library_discovery import (
        DISCOVERY_LANES,
        THERMAL_FILTER_OPTIONS,
        filter_and_rank_library_tracks,
        normalize_discovery_mode,
        normalize_thermal_filter,
    )

    discovery_mode = normalize_discovery_mode(discovery)
    thermal_mode = normalize_thermal_filter(thermal)
    valid_sorts = {opt["key"] for opt in FEED_ALL_SORT_OPTIONS}
    sort_mode = (sort or "newest").strip().lower()
    if sort_mode not in valid_sorts:
        sort_mode = "newest"
    genre_filter = (genre or "").strip()
    search_q = (q or "").strip().lower()
    safe_per_page = max(1, int(per_page or ALL_TRACKS_FEED_PER_PAGE))

    rows = (
        session.query(Track, User)
        .join(User, Track.user_id == User.id)
        .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))
        .filter(or_(User.is_deleted == False, User.is_deleted.is_(None)))
        .all()
    )

    try:
        from routes.user.listening_stats import track_listening_stats_map

        listen_stats_map = track_listening_stats_map(
            [int(t.id) for t, _ in rows],
            {int(t.id): int(getattr(t, "listenings", 0) or 0) for t, _ in rows},
        )
        listen_counts_map = {
            tid: int(st.get("total_listenings", 0) or 0)
            for tid, st in listen_stats_map.items()
        }
    except Exception:
        listen_counts_map = {}

    genre_set: set[str] = set()
    items: list[dict[str, Any]] = []
    for track, owner in rows:
        raw_genre = (getattr(track, "genre", None) or "").strip()
        if raw_genre:
            genre_set.add(raw_genre)
        if genre_filter and raw_genre.lower() != genre_filter.lower():
            continue

        title = getattr(track, "title", None) or getattr(track, "trackname", None) or "Untitled"
        artist = getattr(track, "artistname", None) or getattr(owner, "username", None) or "Unknown Artist"
        username = getattr(owner, "username", None) or "creator"
        if search_q:
            haystack = " ".join((
                str(title),
                str(getattr(track, "trackname", "") or ""),
                str(artist),
                str(username),
                raw_genre,
            )).lower()
            if search_q not in haystack:
                continue

        playtime = max(0.0, float(getattr(track, "playtime", 0.0) or 0.0))
        likes = int(getattr(track, "like_count", 0) or 0)
        boosts = int(getattr(track, "boost_count", 0) or 0)
        comments = int(getattr(track, "comment_count", 0) or 0)
        downloads = int(getattr(track, "downloads_count", 0) or 0)
        follows = int(getattr(track, "track_followers_count", 0) or 0)
        interactions_total = likes + boosts + comments + downloads + follows
        listenings = max(
            int(getattr(track, "listenings", 0) or 0),
            listen_counts_map.get(track.id, 0),
        )
        total_mccc = round(
            playtime * _MCCC_PER_SEC_TOTAL
            + (likes + boosts + comments) * 0.000466
            + follows * 0.025
            + downloads * 0.231,
            10,
        )
        items.append({
            "id": track.id,
            "user_id": getattr(track, "user_id", None),
            "title": title,
            "trackname": getattr(track, "trackname", None) or title,
            "artistname": artist,
            "username": username,
            "encoded_title": quote_plus(title),
            "genre": raw_genre,
            "uploaded_at": getattr(track, "uploaded_at", None),
            "audio_filename": getattr(track, "audio_filename", None),
            "track_image_filename": getattr(track, "track_image_filename", None),
            "listenings": listenings,
            "playtime": playtime,
            "like_count": likes,
            "boost_count": boosts,
            "comment_count": comments,
            "downloads_count": downloads,
            "track_followers_count": follows,
            "interactions_total": interactions_total,
            "total_mccc": total_mccc,
            "owner_gas_balance": float(getattr(owner, "gas_balance", 0.0) or 0.0),
        })

    if discovery_mode or thermal_mode:
        ordered_items, meta_by_track = filter_and_rank_library_tracks(
            session,
            items,
            discovery=discovery_mode,
            thermal_filter=thermal_mode,
        )
    else:
        _, meta_by_track = filter_and_rank_library_tracks(
            session,
            items,
            discovery="",
            thermal_filter="",
        )
        ordered_items = list(items)

    if not discovery_mode:
        if sort_mode == "mccc":
            ordered_items.sort(key=lambda it: (float(it.get("total_mccc") or 0.0), int(it["id"])), reverse=True)
        elif sort_mode == "listening":
            ordered_items.sort(key=lambda it: (float(it.get("playtime") or 0.0), int(it["id"])), reverse=True)
        elif sort_mode == "interactions":
            ordered_items.sort(key=lambda it: (int(it.get("interactions_total") or 0), int(it["id"])), reverse=True)
        else:
            ordered_items.sort(
                key=lambda it: (
                    it.get("uploaded_at") or datetime.min,
                    int(it["id"]),
                ),
                reverse=True,
            )

    total_tracks = len(ordered_items)
    total_pages = max(1, math.ceil(total_tracks / safe_per_page))
    current_page = max(1, min(int(page or 1), total_pages))
    start = (current_page - 1) * safe_per_page
    page_items = ordered_items[start : start + safe_per_page]

    attach_track_intelligence_to_items(session, page_items)
    for idx, item in enumerate(page_items):
        item["feed_rank"] = start + idx + 1
        meta = meta_by_track.get(item["id"])
        if meta:
            item["discovery_badge"] = meta.get("discovery_badge")
            if not item.get("thermal_state") and meta.get("thermal_state"):
                item["thermal_state"] = meta["thermal_state"]

    hero_track = page_items[0] if page_items else None
    grid_tracks = page_items[1:] if len(page_items) > 1 else []
    grid_batches = [grid_tracks[i : i + 9] for i in range(0, len(grid_tracks), 9)]

    return {
        "tracks": page_items,
        "hero_track": hero_track,
        "grid_tracks": grid_tracks,
        "grid_batches": grid_batches,
        "page": current_page,
        "per_page": safe_per_page,
        "total_tracks": total_tracks,
        "total_pages": total_pages,
        "discovery": discovery_mode,
        "thermal": thermal_mode,
        "sort": sort_mode,
        "genre": genre_filter,
        "q": (q or "").strip(),
        "genres": sorted(genre_set, key=lambda g: g.lower()),
        "discovery_lanes": DISCOVERY_LANES,
        "thermal_options": THERMAL_FILTER_OPTIONS,
        "sort_options": FEED_ALL_SORT_OPTIONS,
    }
