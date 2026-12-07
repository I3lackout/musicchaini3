"""Library Discovery V1 & Thermal Filter engine.

Provides four discovery lanes ("rising", "hot", "new_creators", "hidden_gems")
and a thermal state filter ("hot", "rising", "neutral", "cold", "frozen")
for /library, with fair visibility and diversity for smaller creators.
"""

from __future__ import annotations

import logging
import math
from collections import Counter, defaultdict
from datetime import date, datetime
from typing import Any

from musicchain.core.track_field_pressure import thermal_badge_fields
from musicchain.core.track_field_pressure_loader import (
    batch_compute_tfps_for_tracks,
    latest_track_activity_dates,
    resolve_as_of_date,
    resolve_track_thermal_state,
)

logger = logging.getLogger(__name__)

DISCOVERY_LANES: tuple[dict[str, str], ...] = (
    {"key": "", "icon": "🏛️", "label": "All Tracks", "i18n": "library.discovery.all"},
    {"key": "rising", "icon": "📈", "label": "Rising Tracks", "i18n": "library.discovery.rising"},
    {"key": "hot", "icon": "🔥", "label": "Hot Right Now", "i18n": "library.discovery.hot"},
    {"key": "new_creators", "icon": "🌱", "label": "New Creators", "i18n": "library.discovery.new_creators"},
    {"key": "hidden_gems", "icon": "💎", "label": "Hidden Gems", "i18n": "library.discovery.hidden_gems"},
)

THERMAL_FILTER_OPTIONS: tuple[dict[str, str], ...] = (
    {"key": "", "label": "🌡️ All Thermal States"},
    {"key": "hot", "label": "🔥 Hot / Emerging (+2..+3)"},
    {"key": "rising", "label": "📈 Rising (+1)"},
    {"key": "neutral", "label": "⚖️ Balanced (0)"},
    {"key": "cold", "label": "❄️ Cold (-1..-2)"},
    {"key": "frozen", "label": "🧊 Frozen (-3)"},
)

VALID_DISCOVERY_KEYS = {"", "rising", "hot", "new_creators", "hidden_gems"}
VALID_THERMAL_FILTERS = {"", "hot", "rising", "neutral", "cold", "frozen"}


def normalize_discovery_mode(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    return val if val in VALID_DISCOVERY_KEYS else ""


def normalize_thermal_filter(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    return val if val in VALID_THERMAL_FILTERS else ""


def _get_field(track: Any, key: str, default: Any = None) -> Any:
    if isinstance(track, dict):
        return track.get(key, default)
    return getattr(track, key, default)


def _to_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _compute_track_features(
    track: Any,
    *,
    reading: Any = None,
    last_activity: date | None = None,
    creator_track_count: int = 1,
    as_of: date,
) -> dict[str, Any]:
    track_id = int(_get_field(track, "id", 0) or 0)
    user_id = _get_field(track, "user_id")
    uploaded_at = _get_field(track, "uploaded_at")
    uploaded_date = _to_date(uploaded_at)
    age_days = max(0, (as_of - uploaded_date).days) if uploaded_date else 30

    likes = int(_get_field(track, "like_count", 0) or 0)
    boosts = int(_get_field(track, "boost_count", 0) or 0)
    comments = int(_get_field(track, "comment_count", 0) or 0)
    downloads = int(_get_field(track, "downloads_count", 0) or 0)
    follows = int(_get_field(track, "track_followers_count", 0) or 0)
    listenings = int(_get_field(track, "listenings", 0) or 0)
    playtime = max(0.0, float(_get_field(track, "playtime", 0.0) or 0.0))

    raw_interactions = likes + boosts + comments + downloads + follows
    weighted_interactions = likes + boosts * 2 + comments * 2 + downloads * 3 + follows * 2

    p_final = float(getattr(reading, "pressure_final", 0.0) or 0.0) if reading else 0.0
    p_current = float(getattr(reading, "pressure_current", 0.0) or 0.0) if reading else 0.0
    # Positive momentum when today's current pressure exceeds trailing blended pressure.
    momentum = p_current - p_final

    explicit_state = str(_get_field(track, "thermal_state", "") or "").strip().lower()
    if explicit_state in {"hot", "rising", "neutral", "cold", "frozen"} and p_final == 0.0:
        thermal_state = explicit_state
    else:
        thermal_state = resolve_track_thermal_state(
            reading,
            last_activity_date=last_activity,
            uploaded_at=uploaded_at,
            as_of=as_of,
        )
        # Fallback when TFPS block history is empty but Track counters show active engagement
        if thermal_state == "cold" and p_final == 0.0 and (raw_interactions > 0 or listenings > 0 or playtime > 0):
            if raw_interactions >= 8 or listenings >= 20 or playtime >= 1800:
                thermal_state = "hot"
            elif raw_interactions >= 2 or listenings >= 4 or playtime >= 180:
                thermal_state = "rising"
            else:
                thermal_state = "neutral"

    recency_bonus = max(0.0, (30.0 - min(float(age_days), 30.0)) / 30.0) * 15.0
    small_creator_factor = 1.0 / math.sqrt(max(1, creator_track_count))

    hot_score = (
        (100.0 if thermal_state == "hot" else 55.0 if thermal_state == "rising" else 15.0 if thermal_state == "neutral" else 0.0)
        + p_final * 45.0
        + weighted_interactions * 2.5
        + min(playtime / 60.0, 120.0)
        + listenings * 0.6
    )

    rising_score = (
        (95.0 if thermal_state == "rising" else 65.0 if thermal_state == "hot" else 10.0 if thermal_state == "neutral" else 0.0)
        + max(0.0, momentum) * 60.0
        + p_final * 30.0
        + (weighted_interactions * small_creator_factor) * 3.5
        + recency_bonus
    )

    # Hidden Gems: high resonance per listen + small creator bonus + moderate total listen count
    resonance_density = (weighted_interactions * 3.0 + min(playtime / 90.0, 30.0) + p_final * 20.0) / (
        1.0 + listenings * 0.35
    )
    hidden_gem_score = (
        resonance_density * (1.0 + 0.75 * small_creator_factor)
        + (15.0 if 0 < raw_interactions <= 25 else 0.0)
        + (10.0 if creator_track_count <= 3 else 0.0)
    )

    new_creator_score = (
        (120.0 / max(1, creator_track_count))
        + recency_bonus * 3.5
        + weighted_interactions * 0.8
        + p_final * 20.0
    )

    return {
        "track": track,
        "track_id": track_id,
        "user_id": user_id,
        "uploaded_at": uploaded_at,
        "age_days": age_days,
        "creator_track_count": creator_track_count,
        "thermal_state": thermal_state,
        "p_final": p_final,
        "p_current": p_current,
        "momentum": momentum,
        "raw_interactions": raw_interactions,
        "weighted_interactions": weighted_interactions,
        "listenings": listenings,
        "playtime": playtime,
        "hot_score": hot_score,
        "rising_score": rising_score,
        "hidden_gem_score": hidden_gem_score,
        "new_creator_score": new_creator_score,
    }


def _apply_creator_diversity_round_robin(
    items: list[dict[str, Any]],
    score_key: str,
) -> list[dict[str, Any]]:
    """Order tracks by score while penalizing repeat appearances by the same creator so small creators share top slots."""
    sorted_initial = sorted(
        items,
        key=lambda item: (float(item.get(score_key, 0.0)), int(item.get("track_id", 0))),
        reverse=True,
    )
    seen_per_creator: dict[Any, int] = defaultdict(int)
    diversified = []
    for item in sorted_initial:
        creator_key = item.get("user_id") or _get_field(item["track"], "artistname") or item["track_id"]
        occurrence = seen_per_creator[creator_key]
        seen_per_creator[creator_key] += 1
        # Each additional track from the same creator gets a rank penalty so other creators surface first
        adjusted_score = float(item.get(score_key, 0.0)) / (1.0 + occurrence * 0.85)
        diversified.append((adjusted_score, item))
    diversified.sort(key=lambda pair: (pair[0], int(pair[1].get("track_id", 0))), reverse=True)
    return [pair[1] for pair in diversified]


def discovery_badge_for_track(
    feature: dict[str, Any],
    discovery_mode: str,
) -> dict[str, str] | None:
    mode = normalize_discovery_mode(discovery_mode)
    if mode == "rising":
        return {
            "key": "rising",
            "icon": "📈",
            "label": "Rising Track",
            "detail": f"Thermal {feature['thermal_state'].title()} · Momentum",
        }
    if mode == "hot":
        return {
            "key": "hot",
            "icon": "🔥",
            "label": "Hot Right Now",
            "detail": f"{feature['raw_interactions']} interactions · {feature['listenings']} listens",
        }
    if mode == "new_creators":
        count = int(feature.get("creator_track_count", 1) or 1)
        suffix = "1st Track" if count == 1 else f"{count} Tracks"
        return {
            "key": "new_creators",
            "icon": "🌱",
            "label": "New Creator",
            "detail": f"Emerging catalog · {suffix}",
        }
    if mode == "hidden_gems":
        return {
            "key": "hidden_gems",
            "icon": "💎",
            "label": "Hidden Gem",
            "detail": "High resonance · Fair creator spotlight",
        }
    return None


def filter_and_rank_library_tracks(
    session: Any,
    tracks: list[Any],
    *,
    discovery: str | None = "",
    thermal_filter: str | None = "",
    as_of: date | None = None,
) -> tuple[list[Any], dict[int, dict[str, Any]]]:
    """Filter and rank candidate Track objects for /library discovery & thermal views.

    Returns (ordered_tracks, discovery_meta_by_track_id).
    """
    mode = normalize_discovery_mode(discovery)
    thermal_key = normalize_thermal_filter(thermal_filter)
    if not tracks:
        return [], {}

    effective_as_of = as_of or resolve_as_of_date()
    track_ids = [int(_get_field(t, "id", 0) or 0) for t in tracks if _get_field(t, "id") is not None]

    readings = {}
    latest_activity = {}
    if session is not None and track_ids:
        try:
            readings = batch_compute_tfps_for_tracks(session, track_ids, as_of=effective_as_of)
            latest_activity = latest_track_activity_dates(session, track_ids)
        except Exception:
            logger.debug("Discovery TFPS lookup skipped or unavailable", exc_info=True)

    creator_counts: Counter = Counter()
    for t in tracks:
        uid = _get_field(t, "user_id") or _get_field(t, "artistname") or _get_field(t, "id")
        creator_counts[uid] += 1

    features: list[dict[str, Any]] = []
    for t in tracks:
        tid = int(_get_field(t, "id", 0) or 0)
        uid = _get_field(t, "user_id") or _get_field(t, "artistname") or tid
        feat = _compute_track_features(
            t,
            reading=readings.get(tid),
            last_activity=latest_activity.get(tid),
            creator_track_count=creator_counts[uid],
            as_of=effective_as_of,
        )
        features.append(feat)

    # 1. Apply explicit thermal state filter if requested
    if thermal_key:
        features = [f for f in features if f["thermal_state"] == thermal_key]

    # 2. Apply discovery lane filter & ranking
    if mode == "hot":
        active = [
            f
            for f in features
            if f["thermal_state"] in ("hot", "rising")
            or f["p_final"] > 0
            or f["raw_interactions"] > 0
            or f["listenings"] > 0
            or f["playtime"] > 0
        ]
        pool = active if active else features
        ranked = sorted(
            pool,
            key=lambda f: (f["hot_score"], f["track_id"]),
            reverse=True,
        )
    elif mode == "rising":
        rising_pool = [
            f
            for f in features
            if f["thermal_state"] in ("rising", "hot")
            or f["momentum"] > 0
            or f["raw_interactions"] > 0
            or f["playtime"] > 0
        ]
        pool = rising_pool if rising_pool else features
        ranked = _apply_creator_diversity_round_robin(pool, "rising_score")
    elif mode == "new_creators":
        small_catalog = [f for f in features if f["creator_track_count"] <= 3]
        if not small_catalog and features:
            min_count = min(f["creator_track_count"] for f in features)
            small_catalog = [f for f in features if f["creator_track_count"] <= min_count + 1]
        pool = small_catalog if small_catalog else features
        ranked = _apply_creator_diversity_round_robin(pool, "new_creator_score")
    elif mode == "hidden_gems":
        if len(features) > 3:
            sorted_listens = sorted(f["listenings"] for f in features)
            cutoff_idx = max(1, int(len(sorted_listens) * 0.75))
            listen_cap = sorted_listens[min(cutoff_idx, len(sorted_listens) - 1)]
            gem_candidates = [
                f
                for f in features
                if f["listenings"] <= max(listen_cap, 15)
                and (f["raw_interactions"] > 0 or f["playtime"] > 0 or f["p_final"] > 0)
            ]
        else:
            gem_candidates = [
                f for f in features if f["raw_interactions"] > 0 or f["playtime"] > 0 or f["p_final"] > 0
            ]
        pool = gem_candidates if gem_candidates else features
        ranked = _apply_creator_diversity_round_robin(pool, "hidden_gem_score")
    else:
        ranked = features

    meta_by_track: dict[int, dict[str, Any]] = {}
    ordered_tracks: list[Any] = []
    for f in ranked:
        tid = f["track_id"]
        badge = discovery_badge_for_track(f, mode)
        t_fields = thermal_badge_fields(f["thermal_state"])
        meta_by_track[tid] = {
            **t_fields,
            "discovery_badge": badge,
            "creator_track_count": f["creator_track_count"],
        }
        ordered_tracks.append(f["track"])

    return ordered_tracks, meta_by_track
