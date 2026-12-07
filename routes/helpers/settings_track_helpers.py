"""Helpers for settings / track-edit navigation context."""

from __future__ import annotations

from typing import List, Optional, Tuple

from blockchain_models import Track


def get_user_settings_track(user, track_id: Optional[int] = None) -> Tuple[Optional[Track], List[Track]]:
    """Return the active track for settings nav and all of the user's tracks (newest first)."""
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
