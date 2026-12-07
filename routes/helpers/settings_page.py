"""Shared settings hub render — used by settings_bp and remaining routes."""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple

from flask import current_app, render_template, session
from flask_login import current_user

from blockchain_models import Track

logger = logging.getLogger(__name__)


def get_user_settings_track(user, track_id: Optional[int] = None) -> Tuple[Optional[Track], List[Track]]:
    """Return active track for settings nav and all user tracks (newest first)."""
    try:
        from routes.helpers.settings_track_helpers import get_user_settings_track as _impl

        return _impl(user, track_id)
    except Exception:
        pass

    if user is None or not getattr(user, "is_authenticated", False):
        return None, []

    query = Track.query.filter_by(user_id=user.id)
    if hasattr(Track, "is_deleted"):
        query = query.filter(Track.is_deleted.is_(False))

    order_col = Track.timestamp if hasattr(Track, "timestamp") else Track.uploaded_at
    all_user_tracks = query.order_by(order_col.desc()).all()

    if track_id:
        track = Track.query.get(track_id)
        if (
            track
            and track.user_id == user.id
            and (not getattr(track, "is_deleted", False))
        ):
            return track, all_user_tracks

    return (all_user_tracks[0] if all_user_tracks else None), all_user_tracks


def render_settings_page(track_id: Optional[int] = None):
    """Render settings.html with defensive error handling."""
    user = current_user if current_user.is_authenticated else None
    user_status = session.get("user_status")

    try:
        track, all_user_tracks = get_user_settings_track(user, track_id)
        return render_template(
            "settings.html",
            title="MusicChain — Settings",
            user=user,
            user_status=user_status,
            track=track,
            all_user_tracks=all_user_tracks,
            track_id=track_id,
        )
    except Exception as exc:
        logger.exception("Settings page render failed: %s", exc)
        try:
            return (
                render_template(
                    "error.html",
                    title="Settings",
                    error="Could not load settings. Please refresh or try again in a moment.",
                ),
                500,
            )
        except Exception:
            current_app.logger.exception("Settings error page also failed")
            return "Settings unavailable", 500
