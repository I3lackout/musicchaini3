"""Shared helpers for host downloads of ended live session recordings."""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

DOWNLOAD_WINDOW = timedelta(days=3)


def _naive_utc(value):
    if value is None:
        return None
    if getattr(value, "tzinfo", None) is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def download_availability(session_obj, now=None):
    """Return availability state for a session recording."""
    ended_at = _naive_utc(getattr(session_obj, "ended_at", None))
    if getattr(session_obj, "is_active", False) or ended_at is None:
        return {"available": False, "reason": "active", "expires_at": None}

    current = _naive_utc(now) or datetime.utcnow()
    expires_at = ended_at + DOWNLOAD_WINDOW
    if current > expires_at:
        return {"available": False, "reason": "expired", "expires_at": expires_at}
    return {"available": True, "reason": None, "expires_at": expires_at}


def recording_path(session_obj, media_folder):
    """Resolve a session recording inside the media folder, or None."""
    filename = getattr(session_obj, "media_filename", None)
    if not filename or not media_folder:
        return None
    filename = str(filename)
    if os.path.basename(filename) != filename or filename in (".", ".."):
        return None
    try:
        base = Path(media_folder).resolve()
        path = (base / filename).resolve()
        path.relative_to(base)
    except (OSError, ValueError):
        return None
    return path if path.is_file() else None


def download_filename(session_obj):
    """Build a safe attachment name for a session recording."""
    title = str(getattr(session_obj, "title", None) or "live-session")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", title).strip("._") or "live-session"
    ext = os.path.splitext(str(getattr(session_obj, "media_filename", "") or ""))[1]
    if ext.lower() not in (".mp4", ".webm", ".mov", ".mkv", ".avi", ".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac", ".opus"):
        ext = ".webm"
    return f"{slug}-{getattr(session_obj, 'id', 'session')}{ext}"


def can_download(session_obj, user_id, now=None, media_folder=None):
    """Host-only availability check including the 72-hour download window."""
    if session_obj is None or user_id is None:
        return False
    if getattr(session_obj, "host_id", None) != user_id:
        return False
    if not download_availability(session_obj, now=now)["available"]:
        return False
    if media_folder is not None and recording_path(session_obj, media_folder) is None:
        return False
    return True


def download_info(session_obj, user_id, url, now=None, media_folder=None):
    """Template-facing download state for a single live session."""
    availability = download_availability(session_obj, now=now)
    available = bool(
        session_obj is not None
        and user_id is not None
        and getattr(session_obj, "host_id", None) == user_id
        and availability["available"]
        and (media_folder is None or recording_path(session_obj, media_folder) is not None)
    )
    return {
        "available": available,
        "url": url if available else None,
        "expires_at": availability["expires_at"] if available else None,
        "reason": "not_host" if user_id is None or getattr(session_obj, "host_id", None) != user_id else availability["reason"],
    }
