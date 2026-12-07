"""
Playback-mode thermodynamic multipliers for playtime economics.

Three active legs (for tracks uploaded as audio+video, user picks via switcher):
  audio — baseline 1.0× on mccc / fuel / gas
  video — 720p baseline uplift × resolution tier
  both  — audio baseline + full video tier (sum formula)

Resolution multipliers (relative to 720p video baseline = 1.0×):
  480p → 0.85× | 720p → 1.0× | 1080p → 1.5× | 2k → 2.0× | 4k → 3.0×
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# 720p video vs audio-only baseline (audio = 1.0× on all resources)
VIDEO_BASELINE_MCCC_MULT = 1.25
VIDEO_BASELINE_FUEL_MULT = 1.35
VIDEO_BASELINE_GAS_MULT = 1.15

RESOLUTION_THERMO_MULT: Dict[str, float] = {
    "480p": 0.85,
    "720p": 1.0,
    "1080p": 1.5,
    "2k": 2.0,
    "4k": 3.0,
}


def classify_video_resolution(width: int, height: int) -> str:
    """Map pixel dimensions to a resolution tier label."""
    h = max(int(height or 0), int(width or 0))
    w = min(int(width or 0), int(height or 0))
    if h >= 2160 or (w >= 3840):
        return "4k"
    if h >= 1440 or w >= 2560:
        return "2k"
    if h >= 1080 or w >= 1920:
        return "1080p"
    if h >= 720 or w >= 1280:
        return "720p"
    return "480p"


def detect_video_resolution_from_file(video_path: str) -> str:
    """Read video dimensions and return resolution tier; defaults to 720p on failure."""
    try:
        from moviepy.editor import VideoFileClip

        clip = VideoFileClip(video_path)
        w, h = clip.size
        clip.close()
        return classify_video_resolution(int(w), int(h))
    except Exception as exc:
        logger.warning("Could not detect video resolution for %s: %s", video_path, exc)
        return "720p"


def resolve_track_playback_mode(track) -> str:
    """Effective playback mode, with legacy fallback from filenames and full rendered video."""
    explicit = getattr(track, "playback_mode", None)
    has_video = bool(getattr(track, "video_filename", None))
    has_audio = bool(getattr(track, "audio_filename", None))
    if not has_video and has_audio and explicit in (None, "", "audio", "both"):
        try:
            from routes.helpers.track_enrichment import resolve_full_track_video_path

            has_video = resolve_full_track_video_path(getattr(track, "id", None)) is not None
        except Exception:
            has_video = False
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


def resolve_active_playback(track, active_playback: Optional[str] = None) -> str:
    """Playback leg used for thermodynamics (audio, video, or both)."""
    mode = resolve_track_playback_mode(track)
    if mode == "both":
        if active_playback in ("audio", "video", "both"):
            return active_playback
        return "both"
    if mode == "video":
        return "video"
    return "audio"


def playback_resource_multipliers(
    track,
    active_playback: Optional[str] = None,
) -> Dict[str, float]:
    """Per-resource multipliers for one playtime commit."""
    leg = resolve_active_playback(track, active_playback)
    if leg == "audio":
        return {"mccc": 1.0, "fuel": 1.0, "gas": 1.0}

    resolution = (getattr(track, "video_resolution", None) or "720p").lower()
    res_mult = RESOLUTION_THERMO_MULT.get(resolution, 1.0)
    video_leg = {
        "mccc": VIDEO_BASELINE_MCCC_MULT * res_mult,
        "fuel": VIDEO_BASELINE_FUEL_MULT * res_mult,
        "gas": VIDEO_BASELINE_GAS_MULT * res_mult,
    }
    if leg == "both":
        # Unified both-mode: audio baseline (1.0×) + full video tier workload
        return {
            "mccc": 1.0 + video_leg["mccc"],
            "fuel": 1.0 + video_leg["fuel"],
            "gas": 1.0 + video_leg["gas"],
        }
    return video_leg


def scale_playtime_rewards(
    rewards: Dict[str, Any],
    track,
    active_playback: Optional[str] = None,
) -> Dict[str, Dict[str, float]]:
    """Apply playback-mode multipliers to listener/creator/chain reward legs."""
    mults = playback_resource_multipliers(track, active_playback)
    scaled: Dict[str, Dict[str, float]] = {}
    for role in ("listener", "creator", "chain"):
        leg = rewards[role]
        scaled[role] = {
            "mccc": float(leg["mccc"]) * mults["mccc"],
            "fuel": float(leg["fuel"]) * mults["fuel"],
            "gas": float(leg["gas"]) * mults["gas"],
        }
    return scaled
