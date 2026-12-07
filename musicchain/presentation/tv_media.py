"""Filesystem-backed TV media selection; metadata alone must not promise a video."""
from pathlib import Path


def _resolve_instance_path(instance_path):
    if instance_path:
        return instance_path
    try:
        from flask import current_app, has_app_context
        if has_app_context():
            return getattr(current_app, 'instance_path', None)
    except Exception:
        return None
    return None


def _rendered_track_video_exists(track_id, instance_path):
    if not track_id or not instance_path:
        return False
    try:
        tid = int(track_id)
    except (TypeError, ValueError):
        return False
    candidate = Path(instance_path) / 'i3_track_videos' / f'track_{tid}.mp4'
    try:
        return candidate.is_file() and candidate.stat().st_size > 0
    except OSError:
        return False


def describe_media(track, upload_folder, instance_path=None):
    root = Path(upload_folder).resolve()

    def existing(name):
        if not name:
            return None
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            return None
        return str(path.relative_to(root))

    video = existing(getattr(track, 'video_filename', None))
    has_rendered_video = False
    if not video:
        resolved_instance = _resolve_instance_path(instance_path)
        track_id = getattr(track, 'id', None) or getattr(track, 'track_id', None)
        has_rendered_video = _rendered_track_video_exists(track_id, resolved_instance)

    audio = existing(getattr(track, 'audio_filename', None))
    waveform = existing(getattr(track, 'waveform_image_filename', None))
    if waveform and Path(waveform).suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'):
        waveform = None

    has_video = bool(video or has_rendered_video)
    has_audio = bool(audio)
    return {
        'has_video': has_video,
        'has_audio': has_audio,
        'kind': 'video' if has_video else ('audio' if has_audio else 'unavailable'),
        'waveform_filename': waveform,
    }
