"""Playtime, interaction counts, and track snapshots for continuity vault."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

_INTERACTION_KEYS = (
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
)

_PLAYTIME_USER_FIELDS = (
    "user_total_given_listenings",
    "user_total_given_playtime",
    "user_total_received_listenings",
    "user_total_received_playtime",
)

_TRACK_EXPORT_FIELDS = (
    "legacy_track_id",
    "artistname",
    "trackname",
    "title",
    "audio_filename",
    "track_image_filename",
    "waveform_image_filename",
    "background_image_filename",
    "video_filename",
    "playback_mode",
    "video_resolution",
    "genre",
    "bpm",
    "energy",
    "mood_tag",
    "description",
    "length",
    "duration",
    "track_type",
    "type",
    "file_hash",
    "listenings",
    "like_count",
    "boost_count",
    "track_followers_count",
    "comment_count",
    "downloads_count",
    "total_given_playtime",
    "total_received_playtime",
    "total_given_listenings",
    "total_received_listenings",
    "uploaded_at",
)


def capture_interaction_snapshot(user) -> dict[str, int]:
    """Compact per-interaction counts for vault + post-reset overlay."""
    try:
        from routes.user.analytics_context import build_user_analytics_context

        ctx = build_user_analytics_context(user, apply_continuity_overlay=False)
        return {key: int(ctx.get(key) or 0) for key in _INTERACTION_KEYS}
    except Exception as exc:
        logger.warning(
            "interaction snapshot failed for user %s: %s",
            getattr(user, "id", "?"),
            exc,
        )
        return {key: 0 for key in _INTERACTION_KEYS}


def _track_row_snapshot(track) -> dict[str, Any]:
    uploaded_at = getattr(track, "uploaded_at", None)
    return {
        "legacy_track_id": int(track.id),
        "artistname": (getattr(track, "artistname", "") or "").strip() or "Unknown",
        "trackname": (getattr(track, "trackname", "") or "").strip() or "Untitled",
        "title": (getattr(track, "title", "") or "").strip() or "Untitled",
        "audio_filename": (getattr(track, "audio_filename", "") or "").strip(),
        "track_image_filename": (getattr(track, "track_image_filename", "") or "").strip() or "default_track.png",
        "waveform_image_filename": getattr(track, "waveform_image_filename", None),
        "background_image_filename": getattr(track, "background_image_filename", None),
        "video_filename": getattr(track, "video_filename", None),
        "playback_mode": getattr(track, "playback_mode", None) or "audio",
        "video_resolution": getattr(track, "video_resolution", None),
        "genre": getattr(track, "genre", None),
        "bpm": getattr(track, "bpm", None),
        "energy": getattr(track, "energy", None),
        "mood_tag": getattr(track, "mood_tag", None),
        "description": getattr(track, "description", None),
        "length": float(getattr(track, "length", 0) or 0) or None,
        "duration": float(getattr(track, "duration", 0) or 0) or None,
        "track_type": getattr(track, "track_type", None) or getattr(track, "type", None) or "song",
        "type": getattr(track, "type", None) or getattr(track, "track_type", None) or "song",
        "file_hash": getattr(track, "file_hash", None),
        "listenings": int(getattr(track, "listenings", 0) or 0),
        "like_count": int(getattr(track, "like_count", 0) or 0),
        "boost_count": int(getattr(track, "boost_count", 0) or 0),
        "track_followers_count": int(getattr(track, "track_followers_count", 0) or 0),
        "comment_count": int(getattr(track, "comment_count", 0) or 0),
        "downloads_count": int(getattr(track, "downloads_count", 0) or 0),
        "total_given_playtime": float(getattr(track, "total_given_playtime", 0) or 0),
        "total_received_playtime": float(getattr(track, "total_received_playtime", 0) or 0),
        "total_given_listenings": int(getattr(track, "total_given_listenings", 0) or 0),
        "total_received_listenings": int(getattr(track, "total_received_listenings", 0) or 0),
        "uploaded_at": uploaded_at.isoformat() if uploaded_at else None,
    }


def capture_tracks_snapshot(session, user_id: int) -> list[dict[str, Any]]:
    """All non-deleted tracks owned by a preserved member."""
    try:
        from blockchain_models import Track

        tracks = (
            session.query(Track)
            .filter(Track.user_id == int(user_id), Track.is_deleted.is_(False))
            .order_by(Track.id)
            .all()
        )
        rows = []
        for track in tracks:
            audio = (getattr(track, "audio_filename", "") or "").strip()
            if not audio:
                continue
            rows.append(_track_row_snapshot(track))
        return rows
    except Exception as exc:
        logger.warning("tracks snapshot failed for user %s: %s", user_id, exc)
        return []


def apply_playtime_to_user(user, playtime: dict[str, Any]) -> None:
    if not playtime:
        return
    mapping = {
        "user_total_given_listenings": "total_given_listenings",
        "user_total_given_playtime": "total_given_playtime",
        "user_total_received_listenings": "total_received_listenings",
        "user_total_received_playtime": "total_received_playtime",
    }
    for user_field, snap_key in mapping.items():
        if snap_key in playtime:
            value = playtime[snap_key]
            if "playtime" in user_field:
                setattr(user, user_field, float(value or 0))
            else:
                setattr(user, user_field, int(value or 0))


def apply_interaction_overlay(ctx: dict[str, Any], interaction: dict[str, Any]) -> None:
    """Fill wiped interaction counts from vault snapshot."""
    for key in _INTERACTION_KEYS:
        snap_val = interaction.get(key)
        if snap_val is None:
            continue
        live_val = ctx.get(key)
        if (live_val is None or live_val == 0) and int(snap_val or 0) > 0:
            ctx[key] = int(snap_val)


def restore_user_tracks(session, user, tracks: list[dict[str, Any]]) -> dict[str, int]:
    """Re-create track rows for a restored member (media files stay on disk)."""
    from blockchain_models import Track

    if not tracks:
        return {"restored": 0, "skipped": 0}

    uid = int(user.id)
    existing_audio = {
        (getattr(t, "audio_filename", "") or "").strip()
        for t in session.query(Track.audio_filename)
        .filter(Track.user_id == uid, Track.is_deleted.is_(False))
        .all()
        if getattr(t, "audio_filename", None)
    }

    restored = 0
    skipped = 0
    for row in tracks:
        audio = (row.get("audio_filename") or "").strip()
        if not audio or audio in existing_audio:
            skipped += 1
            continue

        title = (row.get("title") or row.get("trackname") or "Untitled").strip()
        track = Track(
            user_id=uid,
            artist_id=uid,
            artistname=(row.get("artistname") or getattr(user, "username", "") or "Artist").strip(),
            trackname=(row.get("trackname") or title).strip(),
            title=title,
            audio_filename=audio,
            track_image_filename=(row.get("track_image_filename") or "default_track.png").strip(),
            waveform_image_filename=row.get("waveform_image_filename"),
            background_image_filename=row.get("background_image_filename"),
            video_filename=row.get("video_filename"),
            playback_mode=row.get("playback_mode") or "audio",
            video_resolution=row.get("video_resolution"),
            genre=row.get("genre"),
            bpm=row.get("bpm"),
            energy=row.get("energy"),
            mood_tag=row.get("mood_tag"),
            description=row.get("description"),
            length=row.get("length"),
            duration=row.get("duration"),
            track_type=row.get("track_type") or row.get("type") or "song",
            type=row.get("type") or row.get("track_type") or "song",
            file_hash=row.get("file_hash"),
            listenings=int(row.get("listenings") or 0),
            like_count=int(row.get("like_count") or 0),
            boost_count=int(row.get("boost_count") or 0),
            track_followers_count=int(row.get("track_followers_count") or 0),
            comment_count=int(row.get("comment_count") or 0),
            downloads_count=int(row.get("downloads_count") or 0),
            total_given_playtime=float(row.get("total_given_playtime") or 0),
            total_received_playtime=float(row.get("total_received_playtime") or 0),
            total_given_listenings=int(row.get("total_given_listenings") or 0),
            total_received_listenings=int(row.get("total_received_listenings") or 0),
            is_deleted=False,
        )
        uploaded_at = row.get("uploaded_at")
        if uploaded_at:
            try:
                track.uploaded_at = datetime.fromisoformat(str(uploaded_at))
            except Exception:
                pass

        session.add(track)
        existing_audio.add(audio)
        restored += 1

    if restored:
        user.total_uploads = int(getattr(user, "total_uploads", 0) or 0) + restored

    return {"restored": restored, "skipped": skipped}
