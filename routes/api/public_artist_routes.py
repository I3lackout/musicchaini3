"""Public, read-only artist API blueprint for external artist websites (e.g. i3lackout.com).

Exposes only explicitly allowlisted creators and strictly public, non-sensitive
profile, release, and live-session metadata without requiring cookies or tokens.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any
from urllib.parse import quote, quote_plus, urlparse

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy import func, or_

from blockchain_models import LiveSession, Track, User
from extensions import csrf, db

public_artist_bp = Blueprint("public_artist", __name__, url_prefix="/api/public")

_SLUG_RE = re.compile(r"^[a-z0-9_-]{1,64}$")
_UNPUBLISHED_STATUSES = frozenset({"draft", "private", "unpublished", "hidden", "deleted"})
_UNPUBLISHED_VISIBILITIES = frozenset({"private", "draft", "unlisted"})
_DEFAULT_ALLOWLIST = ("i3lackout",)
_DEFAULT_CORS_ORIGINS = (
    "https://i3lackout.com",
    "https://www.i3lackout.com",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)
_DEFAULT_PUBLIC_BASE_URL = "https://musicchaini3.com"
_DEFAULT_CACHE_TTL_SECONDS = 60

_RESPONSE_CACHE: dict[tuple[str, int, str], tuple[float, dict[str, Any]]] = {}


def clear_public_artist_cache() -> None:
    """Clear the in-process response cache (useful for tests or manual invalidation)."""
    _RESPONSE_CACHE.clear()


def _config_value(key: str, default: Any = None) -> Any:
    try:
        if key in current_app.config:
            return current_app.config[key]
    except RuntimeError:
        pass
    return os.environ.get(key, default)


def _parse_allowlist() -> set[str]:
    raw = _config_value("PUBLIC_ARTIST_ALLOWLIST")
    if raw is None:
        return set(_DEFAULT_ALLOWLIST)
    if isinstance(raw, (list, tuple, set, frozenset)):
        items = {str(item).strip().lower() for item in raw if str(item).strip()}
        return items
    text = str(raw).strip()
    if not text:
        return set()
    return {part.strip().lower() for part in text.split(",") if part.strip()}


def _parse_username_map() -> dict[str, str]:
    raw = _config_value("PUBLIC_ARTIST_USERNAME_MAP")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return {
            str(k).strip().lower(): str(v).strip()
            for k, v in raw.items()
            if str(k).strip() and str(v).strip()
        }
    text = str(raw).strip()
    if text.startswith("{"):
        try:
            loaded = json.loads(text)
            if isinstance(loaded, dict):
                return {
                    str(k).strip().lower(): str(v).strip()
                    for k, v in loaded.items()
                    if str(k).strip() and str(v).strip()
                }
        except ValueError:
            return {}
    mapping: dict[str, str] = {}
    for pair in text.split(","):
        if "=" in pair:
            key, val = pair.split("=", 1)
            if key.strip() and val.strip():
                mapping[key.strip().lower()] = val.strip()
    return mapping


def _parse_cors_origins() -> set[str]:
    raw = _config_value("PUBLIC_ARTIST_CORS_ORIGINS")
    if raw is None:
        return set(_DEFAULT_CORS_ORIGINS)
    if isinstance(raw, (list, tuple, set, frozenset)):
        return {str(item).strip() for item in raw if str(item).strip()}
    text = str(raw).strip()
    if not text:
        return set()
    return {part.strip() for part in text.split(",") if part.strip()}


def _public_base_url() -> str:
    raw = str(_config_value("PUBLIC_SITE_BASE_URL", _DEFAULT_PUBLIC_BASE_URL) or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    return _DEFAULT_PUBLIC_BASE_URL


def _cache_ttl_seconds() -> int:
    raw = _config_value("PUBLIC_ARTIST_CACHE_TTL_SECONDS", _DEFAULT_CACHE_TTL_SECONDS)
    try:
        ttl = int(raw)
        return max(0, min(ttl, 3600))
    except (TypeError, ValueError):
        return _DEFAULT_CACHE_TTL_SECONDS


def _safe_http_url(raw_url: str | None) -> str | None:
    if not raw_url or not isinstance(raw_url, str):
        return None
    trimmed = raw_url.strip()
    if not trimmed:
        return None
    parsed = urlparse(trimmed)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return trimmed
    return None


def _build_safe_upload_url(filename: str | None, base_url: str) -> str | None:
    if not filename or not isinstance(filename, str):
        return None
    cleaned = filename.strip().lstrip("/")
    if not cleaned or ".." in cleaned.split("/"):
        return None
    if cleaned.startswith(("http://", "https://")):
        return _safe_http_url(cleaned)
    if cleaned.startswith("static/"):
        return f"{base_url}/{quote(cleaned, safe='/')}"
    return f"{base_url}/static/uploads/{quote(cleaned, safe='/')}"


def _is_track_public(track: Track) -> bool:
    if bool(getattr(track, "is_deleted", False)):
        return False
    if getattr(track, "is_private", False) is True:
        return False
    if getattr(track, "is_published", True) is False:
        return False

    status = str(getattr(track, "status", "") or "").strip().lower()
    if status in _UNPUBLISHED_STATUSES:
        return False

    progression = getattr(track, "progression_json", None)
    if isinstance(progression, dict):
        if progression.get("is_public") is False or progression.get("published") is False:
            return False
        raw_visibility = progression.get("visibility")
        if isinstance(raw_visibility, dict):
            if raw_visibility.get("is_published") is False or raw_visibility.get("is_private") is True:
                return False
        else:
            visibility = str(raw_visibility or "").strip().lower()
            if visibility in _UNPUBLISHED_VISIBILITIES:
                return False

    return True


def _resolve_release_type(track: Track) -> str:
    classification = getattr(track, "classification", None)
    if isinstance(classification, dict):
        badges = classification.get("version_badges") or []
        if isinstance(badges, list) and "Remix" in badges:
            return "Remix"

    track_type = str(getattr(track, "track_type", "") or "").strip().lower()
    if track_type == "song":
        return "Single"
    if track_type == "mix":
        return "Release"
    return "Release"


def _serialize_release(track: Track, base_url: str) -> dict[str, Any]:
    title = str(track.title or track.trackname or "").strip()
    uploaded_at = getattr(track, "uploaded_at", None)
    release_date = uploaded_at.date().isoformat() if uploaded_at else None

    bpm_raw = getattr(track, "bpm", None)
    bpm = int(bpm_raw) if isinstance(bpm_raw, int) and 0 < bpm_raw <= 300 else None
    genre = str(track.genre).strip() if getattr(track, "genre", None) else None

    encoded_title = quote_plus(title) if title else "track"

    return {
        "id": f"track-{track.id}",
        "title": title,
        "releaseType": _resolve_release_type(track),
        "releaseDate": release_date,
        "coverUrl": _build_safe_upload_url(getattr(track, "track_image_filename", None), base_url),
        "platformUrl": f"{base_url}/track/{track.id}/{encoded_title}",
        "bpm": bpm,
        "genre": genre or None,
    }


def _serialize_creator_profile(user: User, slug: str, base_url: str) -> dict[str, Any]:
    display_name = str(user.username or slug).strip()
    bio = str(user.biography).strip() if getattr(user, "biography", None) else None
    profile_url = _safe_http_url(getattr(user, "website", None)) or base_url

    return {
        "handle": slug,
        "displayName": display_name,
        "profileUrl": profile_url,
        "avatarUrl": _build_safe_upload_url(getattr(user, "profile_picture_path", None), base_url),
        "bio": bio or None,
    }


def _serialize_live_status(sessions: list[LiveSession], base_url: str) -> dict[str, Any]:
    is_live = any(bool(getattr(session, "is_live", False)) for session in sessions)
    events: list[dict[str, Any]] = []

    for session in sessions:
        title = str(getattr(session, "title", "") or "").strip()
        if not title:
            continue
        start_time = getattr(session, "start_time", None)
        date_label = start_time.strftime("%Y-%m-%d %H:%M UTC") if start_time else "Geplant"
        events.append(
            {
                "id": f"session-{session.id}",
                "title": title,
                "dateLabel": date_label,
                "venueOrStream": "musicchaini3 Live",
                "eventUrl": f"{base_url}/live_session/{session.id}/view",
            }
        )

    if is_live:
        status_label = "Live-Session aktiv auf musicchaini3."
    elif events:
        status_label = f"{len(events)} öffentliche Session(s) angekündigt."
    else:
        status_label = "Aktuell keine Live-Sessions oder Termine angekündigt."

    return {
        "isLive": is_live,
        "statusLabel": status_label,
        "events": events,
    }


@public_artist_bp.after_request
def _apply_public_headers(response: Response) -> Response:
    origin = request.headers.get("Origin")
    if origin and origin in _parse_cors_origins():
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Accept, Content-Type"
        # Explicitly never send credentials on public unauthenticated API responses.
        response.headers.pop("Access-Control-Allow-Credentials", None)

    if response.status_code == 200 and "Cache-Control" not in response.headers:
        response.headers["Cache-Control"] = "public, max-age=30, must-revalidate"
    elif response.status_code >= 400:
        response.headers["Cache-Control"] = "no-store"

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


@public_artist_bp.route("/artists/<string:raw_slug>", methods=["GET", "OPTIONS"])
@csrf.exempt
def get_public_artist(raw_slug: str):
    """Return explicitly allowlisted public artist profile, releases, and live status."""
    if request.method == "OPTIONS":
        return ("", 204)

    slug = raw_slug.strip().lower()
    if not _SLUG_RE.match(slug):
        return jsonify({"error": "Invalid artist identifier"}), 400

    allowlist = _parse_allowlist()
    if slug not in allowlist:
        return jsonify({"error": "Artist not found"}), 404

    limit_raw = request.args.get("limit", default=24, type=int)
    limit = max(1, min(limit_raw if limit_raw is not None else 24, 50))
    base_url = _public_base_url()

    ttl = _cache_ttl_seconds()
    cache_key = (slug, limit, base_url)
    now = time.monotonic()
    if ttl > 0:
        cached = _RESPONSE_CACHE.get(cache_key)
        if cached and cached[0] > now:
            return jsonify(cached[1]), 200
        if cached:
            _RESPONSE_CACHE.pop(cache_key, None)

    username_map = _parse_username_map()
    target_username = username_map.get(slug, slug)

    user = (
        db.session.query(User)
        .filter(func.lower(User.username) == target_username.lower())
        .filter(User.is_active.is_(True))
        .filter(or_(User.is_deleted.is_(False), User.is_deleted.is_(None)))
        .first()
    )
    if user is None:
        return jsonify({"error": "Artist not found"}), 404

    raw_tracks = (
        db.session.query(Track)
        .filter(or_(Track.artist_id == user.id, Track.user_id == user.id))
        .filter(or_(Track.is_deleted.is_(False), Track.is_deleted.is_(None)))
        .order_by(Track.uploaded_at.desc(), Track.id.desc())
        .limit(limit * 2)
        .all()
    )
    public_tracks = [track for track in raw_tracks if _is_track_public(track)][:limit]

    public_sessions = (
        db.session.query(LiveSession)
        .filter(or_(LiveSession.host_id == user.id, LiveSession.user_id == user.id))
        .filter(LiveSession.session_type == "public")
        .filter(LiveSession.is_active.is_(True))
        .filter(LiveSession.ended_at.is_(None))
        .order_by(LiveSession.start_time.desc(), LiveSession.id.desc())
        .limit(10)
        .all()
    )

    payload = {
        "creatorProfile": _serialize_creator_profile(user, slug, base_url),
        "releases": [_serialize_release(track, base_url) for track in public_tracks],
        "liveStatus": _serialize_live_status(public_sessions, base_url),
    }

    if ttl > 0:
        _RESPONSE_CACHE[cache_key] = (now + ttl, payload)

    return jsonify(payload), 200
