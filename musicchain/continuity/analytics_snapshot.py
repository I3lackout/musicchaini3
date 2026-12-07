"""Capture analytics-facing metrics before MySQL wipe (history tables do not survive reset)."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_ANALYTICS_KEYS = (
    "like_count",
    "likening_count",
    "boost_count",
    "boosting_count",
    "track_follow_count",
    "track_following_count",
    "download_count",
    "downloading_count",
    "comment_count",
    "commenting_count",
    "received_data_pia",
    "given_data_pia",
    "interaction_stats",
    "total_received",
    "total_given",
    "total_overall",
    "total_mccc",
    "total_fuel",
    "total_gas",
    "total_like_mccc",
    "total_like_fuel",
    "total_like_gas",
    "total_boost_mccc",
    "total_boost_fuel",
    "total_boost_gas",
    "total_follow_mccc",
    "total_follow_fuel",
    "total_follow_gas",
    "total_download_mccc",
    "total_download_fuel",
    "total_download_gas",
    "total_comment_mccc",
    "total_comment_fuel",
    "total_comment_gas",
    "total_total_mccc",
    "total_total_fuel",
    "total_total_gas",
    "sia_stats",
    "sia_total_viewer",
    "sia_total_host",
    "sia_total_overall",
    "aia_chart_stats",
    "aia_creator_campaigns",
    "aia_viewer_campaigns",
    "aia_total_creator",
    "aia_total_viewer",
    "aia_total_overall",
    "total_received_listenings",
    "total_received_playtime",
    "total_given_listenings",
    "total_given_playtime",
    "listening_rewards",
)

_PLAYTIME_KEYS = (
    "total_received_listenings",
    "total_received_playtime",
    "total_given_listenings",
    "total_given_playtime",
)


def capture_analytics_aggregates(user) -> dict[str, Any]:
    """Build analytics aggregates from live DB (call before truncate)."""
    try:
        from routes.user.analytics_context import build_user_analytics_context

        ctx = build_user_analytics_context(user, apply_continuity_overlay=False)
        return {key: ctx[key] for key in _ANALYTICS_KEYS if key in ctx}
    except Exception as exc:
        logger.warning("analytics aggregate capture failed for user %s: %s", getattr(user, "id", "?"), exc)
        return {}


def _is_empty_value(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, (int, float)):
        return value == 0
    if isinstance(value, dict):
        return len(value) == 0
    if isinstance(value, (list, tuple)):
        return len(value) == 0
    return False


def apply_analytics_overlay(user, ctx: dict[str, Any]) -> None:
    """Fill wiped analytics metrics from continuity vault when live DB is empty."""
    try:
        from musicchain.continuity.store import ContinuityStore, normalize_email
    except Exception:
        return

    store = ContinuityStore()
    active = store.active_reset()
    if not active:
        return

    email = normalize_email(getattr(user, "email", "") or "")
    row = store.snapshot_for_email(email, reset_id=active.reset_id)
    if not row:
        return

    agg = (row.get("payload") or {}).get("analytics_aggregates") or {}
    if not agg:
        return

    for key in _ANALYTICS_KEYS:
        snap_val = agg.get(key)
        if snap_val is None:
            continue
        live_val = ctx.get(key)
        if _is_empty_value(live_val) and not _is_empty_value(snap_val):
            ctx[key] = snap_val

    playtime = (row.get("payload") or {}).get("playtime_snapshot") or {}
    for key in _PLAYTIME_KEYS:
        snap_val = playtime.get(key)
        if snap_val is None:
            continue
        live_val = ctx.get(key)
        if _is_empty_value(live_val) and not _is_empty_value(snap_val):
            ctx[key] = snap_val

    interaction = (row.get("payload") or {}).get("interaction_snapshot") or {}
    if interaction:
        from musicchain.continuity.snapshots import apply_interaction_overlay

        apply_interaction_overlay(ctx, interaction)
