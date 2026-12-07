"""Track list enrichment helpers (waveform URLs, video URLs, playback mode, comments, follow state)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import unquote

from flask import current_app, has_app_context, url_for

from blockchain_models import User, UserComments


def resolve_full_track_video_path(
    track_id: int | str | None,
    instance_path: str | Path | None = None,
) -> Path | None:
    """Return the path to a rendered full-length I3 Motion track video, if present."""
    if not track_id:
        return None
    try:
        tid = int(track_id)
    except (TypeError, ValueError):
        return None

    if instance_path:
        base_instance = Path(instance_path)
    elif has_app_context() and getattr(current_app, "instance_path", None):
        base_instance = Path(current_app.instance_path)
    else:
        return None

    candidate = base_instance / "i3_track_videos" / f"track_{tid}.mp4"
    try:
        info = candidate.stat()
    except FileNotFoundError:
        return None
    if not info.st_size:
        return None
    return candidate


def resolve_full_track_video_url(
    track_id: int | str | None,
    instance_path: str | Path | None = None,
) -> str | None:
    """Return the playable URL for a rendered full-length I3 Motion track video."""
    path = resolve_full_track_video_path(track_id, instance_path=instance_path)
    if path is None:
        return None
    try:
        tid = int(track_id)
        version = path.stat().st_mtime_ns
    except (TypeError, ValueError, FileNotFoundError):
        return None

    if has_app_context():
        views = current_app.view_functions or {}
        for endpoint in ("serve_track_video", "api.track_video", "track.serve_track_video"):
            if endpoint in views:
                return url_for(endpoint, track_id=tid, v=version)
    return f"/api/track_video/{tid}?v={version}"


def resolve_vault_reel_video_url(
    track_id: int | str | None,
    static_folder: str | Path | None = None,
) -> str | None:
    """Return the latest playable 9:16 Studio Vault Motion highlight reel URL for track_id."""
    if not track_id:
        return None
    try:
        tid = int(track_id)
    except (TypeError, ValueError):
        return None

    if static_folder:
        base_static = Path(static_folder)
    elif has_app_context() and current_app.static_folder:
        base_static = Path(current_app.static_folder)
    else:
        base_static = Path("static")

    vault = base_static / "vault"
    renders: list[tuple[int, str]] = []
    for path in vault.glob(f"track_{tid}_reel_9x16_*.mp4"):
        try:
            info = path.stat()
        except FileNotFoundError:
            continue
        if info.st_size:
            renders.append((info.st_mtime_ns, path.name))
    if not renders:
        return None
    version, filename = max(renders)
    return url_for("static", filename=f"vault/{filename}", v=version)


def resolve_track_video_url(
    track: Any,
    *,
    static_folder: str | Path | None = None,
    upload_folder: str | Path | None = None,
    instance_path: str | Path | None = None,
    check_upload_exists: bool = False,
    allow_reel_fallback: bool = False,
) -> str | None:
    """Resolve an uploaded video URL or the full-length I3 Motion track video.

    15-second Studio Vault highlight reels are only returned when ``allow_reel_fallback=True``
    so full-track library players never pair a 15-second promo clip with full-length audio.
    """
    video_filename = (
        track.get("video_filename")
        if isinstance(track, dict)
        else getattr(track, "video_filename", None)
    )
    if video_filename:
        decoded = unquote(str(video_filename))
        if check_upload_exists and upload_folder:
            if (Path(upload_folder) / decoded).is_file():
                return url_for("static", filename=f"uploads/{decoded}")
        else:
            return url_for("static", filename=f"uploads/{decoded}")

    track_id = track.get("id") if isinstance(track, dict) else getattr(track, "id", None)
    full_video_url = resolve_full_track_video_url(track_id, instance_path=instance_path)
    if full_video_url:
        return full_video_url

    if allow_reel_fallback:
        return resolve_vault_reel_video_url(track_id, static_folder=static_folder)
    return None


def resolve_library_playback_mode(track: Any, video_url: str | None = None) -> str:
    """Effective playback mode for library/track UI blocks ('audio', 'video', or 'both')."""
    if isinstance(track, dict):
        explicit = track.get("playback_mode")
        has_audio = bool(track.get("audio_filename"))
        has_video = bool(video_url or track.get("video_url") or track.get("video_filename"))
    else:
        explicit = getattr(track, "playback_mode", None)
        has_audio = bool(getattr(track, "audio_filename", None))
        has_video = bool(
            video_url or getattr(track, "video_url", None) or getattr(track, "video_filename", None)
        )

    # An audio upload with a full-length rendered or uploaded video supports Audio, Video, and Both.
    if has_audio and has_video and explicit in (None, "", "audio", "both"):
        return "both"
    if explicit == "both" and not has_video and has_audio:
        return "audio"
    if explicit in ("audio", "video", "both"):
        return explicit
    if has_video and has_audio:
        return "both"
    if has_video:
        return "video"
    return "audio"


def apply_track_media_urls(
    track: Any,
    *,
    static_folder: str | Path | None = None,
    instance_path: str | Path | None = None,
    allow_reel_fallback: bool = False,
) -> tuple[str | None, str]:
    """Attach resolved video_url and effective playback mode onto a serialized track dict/object."""
    existing_video_url = (
        track.get("video_url") if isinstance(track, dict) else getattr(track, "video_url", None)
    )
    video_url = existing_video_url or resolve_track_video_url(
        track,
        static_folder=static_folder,
        instance_path=instance_path,
        allow_reel_fallback=allow_reel_fallback,
    )
    pb_mode = resolve_library_playback_mode(track, video_url=video_url)

    if isinstance(track, dict):
        if video_url:
            track["video_url"] = video_url
        track["effective_playback_mode"] = pb_mode
        track["playback_mode"] = pb_mode
    else:
        if video_url:
            track.video_url = video_url
        track.effective_playback_mode = pb_mode
    return video_url, pb_mode


def enrich_track_data(tracks_data, followed_users):
    enriched_data = []

    for track in tracks_data:
        if isinstance(track, dict):
            original_waveform_url = track.get("waveform_image_filename")
            genre = track.get("genre")

            if original_waveform_url:
                decoded_waveform_filename = unquote(original_waveform_url)
                track["waveform_image_url"] = url_for(
                    "static", filename="uploads/" + decoded_waveform_filename
                )

            apply_track_media_urls(track)

            track_comments = UserComments.query.filter_by(track_id=track.get("id")).all()
            comments = [
                {
                    "user": User.query.get(comment.user_id).username
                    if comment.user_id
                    else "Unknown",
                    "text": comment.text,
                    "timestamp": comment.timestamp,
                }
                for comment in track_comments
            ]

            enriched_data.append(
                {
                    **track,
                    "is_followed": track.get("user_id") in followed_users,
                    "comments": comments,
                    "genre": genre,
                }
            )

        elif hasattr(track, "waveform_image_filename"):
            original_waveform_url = track.waveform_image_filename
            genre = getattr(track, "genre", None)

            if original_waveform_url:
                decoded_waveform_filename = unquote(original_waveform_url)
                track.waveform_image_url = url_for(
                    "static", filename="uploads/" + decoded_waveform_filename
                )

            video_url, pb_mode = apply_track_media_urls(track)

            track_comments = UserComments.query.filter_by(track_id=track.id).all()
            comments = [
                {
                    "user": User.query.get(comment.user_id).username
                    if comment.user_id
                    else "Unknown",
                    "text": comment.text,
                    "timestamp": comment.timestamp,
                }
                for comment in track_comments
            ]

            enriched_data.append(
                {
                    **track.__dict__,
                    "is_followed": track.user_id in followed_users,
                    "comments": comments,
                    "waveform_image_url": track.waveform_image_url
                    if original_waveform_url
                    else None,
                    "video_url": video_url,
                    "effective_playback_mode": pb_mode,
                    "playback_mode": pb_mode,
                    "genre": genre,
                }
            )

    return enriched_data
