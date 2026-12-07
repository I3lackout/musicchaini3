"""
I3 Motion Engine — Automatic Audio & Video Clipping MVP
Features:
- Deterministic peak energy & drop detection using librosa RMS
- Fast FFmpeg audio snippet cutting (15s / 30s) with 0.5s fade-in/fade-out
- Fast 9:16 vertical video reel generation with track artwork & metadata for Reels/Shorts/TikTok
- Studio Vault storage integration (stores generated clips in static/vault)
"""

import os
import shutil
import subprocess
import threading
import logging
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Dict, Any, Optional, Tuple
import numpy as np

from video_utils import _subprocess_priority_kwargs

logger = logging.getLogger(__name__)
_CLIP_RENDER_SEMAPHORE = threading.BoundedSemaphore(1)


def _resolve_ffmpeg() -> str:
    """Locate ffmpeg even when the service environment has a stripped PATH."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for candidate in ("/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/snap/bin/ffmpeg"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return "ffmpeg"


FFMPEG_BIN = _resolve_ffmpeg()

VAULT_DIR = os.path.join("static", "vault")
os.makedirs(VAULT_DIR, exist_ok=True)


def detect_highlight_segment(audio_file_path: str, clip_duration: float = 15.0) -> Tuple[float, float]:
    """
    Find the start timestamp of the 15s/30s segment with highest average energy.
    Returns (start_seconds, duration_seconds).
    """
    import librosa
    try:
        # Load audio at sr=16000 for fast processing
        y, sr = librosa.load(audio_file_path, sr=16000)
        total_duration = len(y) / sr

        if total_duration <= clip_duration:
            return 0.0, float(total_duration)

        hop_length = 512
        rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
        window_frames = int(clip_duration * sr / hop_length)

        if len(rms) > window_frames:
            # 1D convolution to find highest energy window
            window_sum = np.convolve(rms, np.ones(window_frames), mode='valid')
            peak_frame = int(np.argmax(window_sum))
            start_sec = max(0.0, float(peak_frame * hop_length / sr))
        else:
            start_sec = 0.0

        # Don't start too close to the end
        if start_sec + clip_duration > total_duration:
            start_sec = max(0.0, total_duration - clip_duration)

        return round(start_sec, 2), clip_duration
    except Exception as e:
        logger.exception("Error detecting highlight segment: %s", e)
        return 0.0, min(15.0, clip_duration)


def generate_audio_clip(audio_file_path: str, output_path: str, start_time: float, duration: float = 15.0) -> bool:
    """Cut an audio snippet with 0.5s fade-in and 0.5s fade-out using FFmpeg."""
    try:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = out.with_name(f".{out.stem}.tmp{out.suffix}")
        fade_out_start = max(0.1, duration - 0.5)
        cmd = [
            FFMPEG_BIN, '-y',
            '-ss', str(start_time),
            '-t', str(duration),
            '-i', audio_file_path,
            '-af', f'afade=t=in:ss=0:d=0.5,afade=t=out:st={fade_out_start}:d=0.5',
            '-b:a', '192k',
            str(tmp_path)
        ]
        with _CLIP_RENDER_SEMAPHORE:
            res = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=120,
                **_subprocess_priority_kwargs(),
            )
        if res.returncode == 0 and tmp_path.is_file():
            os.replace(tmp_path, out)
            return True
        tmp_path.unlink(missing_ok=True)
        return False
    except Exception as e:
        logger.exception("Error generating audio clip: %s", e)
        return False


def _resolve_audio_path(track, upload_folder: Optional[str] = None) -> Optional[str]:
    name = getattr(track, "audio_filename", None)
    if name:
        candidates = []
        if upload_folder:
            candidates.append(os.path.join(upload_folder, name))
        candidates.append(os.path.join("static", "uploads", name))
        for path in candidates:
            if os.path.isfile(path):
                return path
    file_path = getattr(track, "file_path", None)
    if file_path and os.path.isfile(file_path):
        return file_path
    return None


def _resolve_artwork(track, upload_folder: Optional[str] = None) -> str:
    name = getattr(track, "track_image_filename", None)
    if name:
        candidates = []
        if upload_folder:
            candidates.append(os.path.join(upload_folder, name))
        candidates.append(os.path.join("static", "uploads", name))
        for path in candidates:
            if os.path.isfile(path):
                return path
    canvas_cover = os.path.join(VAULT_DIR, "canvas", f"track_{getattr(track, 'id', '')}_release.png")
    if os.path.isfile(canvas_cover):
        return canvas_cover
    theater = os.path.join("static", "img", "theater.png")
    if os.path.isfile(theater):
        return theater
    return os.path.join("static", "img", "default_image.png")


MOTION_STYLES = {
    "auto": "Auto",
    "spectrum": "Spectrum",
    "wave": "Wave Sweep",
    "scope": "Luminous Scope",
}


def resolve_motion_style(track, style="auto", analysis=None):
    if style in ("spectrum", "wave", "scope"):
        return style
    analysis = analysis or {}
    mood = str(analysis.get("mood_tag") or getattr(track, "mood_tag", None) or "").lower()
    genre = str(getattr(track, "genre", None) or "").lower()
    try:
        bpm = float(analysis.get("bpm") or getattr(track, "bpm", None) or 0)
    except (TypeError, ValueError):
        bpm = 0
    if any(tag in mood for tag in ("chill", "deep", "melodic", "ambient")):
        return "wave"
    if bpm >= 150 or any(tag in mood + " " + genre for tag in ("peak", "club", "techno", "drum & bass", "jump up")):
        return "spectrum"
    return "scope"


def _motion_plate(artwork, track, mood, bpm, staging):
    from PIL import Image, ImageDraw, ImageFilter, ImageOps
    from utils.i3_canvas import _font, _palette

    primary, shadow, accent = _palette(mood)
    with Image.open(artwork) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        cover = ImageOps.fit(image, (540, 540), method=Image.Resampling.LANCZOS)
        background = ImageOps.fit(image, (720, 1280)).filter(ImageFilter.GaussianBlur(52))

    plate = Image.blend(background, Image.new("RGB", background.size, shadow), 0.79)
    draw = ImageDraw.Draw(plate, "RGBA")
    for x in range(30, 720, 44):
        draw.line((x, 96, x, 1184), fill=(*accent, 25))
    for y in range(96, 1184, 44):
        draw.line((30, y, 690, y), fill=(*accent, 25))
    draw.rounded_rectangle((36, 87, 684, 1186), radius=22, outline=(*accent, 110), width=2)
    draw.rectangle((83, 207, 637, 761), fill=(*shadow, 240), outline=(*accent, 220), width=3)
    draw.rectangle((63, 790, 657, 1148), fill=(*shadow, 245))
    draw.rectangle((86, 801, 132, 805), fill=(*accent, 255))
    draw.line((86, 1038, 634, 1038), fill=(*accent, 90), width=2)

    def label(text, y, size, fill, bold=False):
        text = " ".join(str(text).split())[:100]
        font = _font(size, bold)
        while draw.textlength(text, font=font) > 548:
            text = text[:-2].rstrip("…") + "…"
        draw.text((86, y), text, font=font, fill=fill)

    label("I3 MOTION", 112, 23, accent, True)
    label(getattr(track, "title", None) or "Untitled", 817, 49, (255, 255, 255), True)
    label(getattr(track, "artistname", None) or "Unknown artist", 879, 26, (225, 228, 240))
    label("   /   ".join(part for part in (mood, f"{bpm:g} BPM" if bpm else "") if part),
          925, 19, accent)
    plate.save(staging / "plate.png")
    cover.save(staging / "cover.png")
    return "|".join("0x%02x%02x%02x" % color for color in (accent, primary))


def _render_motion_video(audio, artwork, track, output, analysis=None, duration=None, style="auto"):
    """Compose an animated cover, live spectrum, and waveform into a vertical MP4."""
    analysis = analysis or {}
    try:
        bpm = float(analysis.get("bpm") or getattr(track, "bpm", None) or 0)
    except (TypeError, ValueError):
        bpm = 0
    if not math.isfinite(bpm) or not 30 <= bpm <= 300:
        bpm = 0

    mood = str(analysis.get("mood_tag") or getattr(track, "mood_tag", None) or "")
    style = resolve_motion_style(track, style, analysis)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as directory:
        staging = Path(directory)
        palette = _motion_plate(artwork, track, mood, bpm, staging)
        # Keep the cover fixed. Only the audio-driven layer moves inside its frame.
        art_effects = {
            "spectrum": (
                f"showfreqs=s=540x260:rate=24:mode=bar:ascale=cbrt:fscale=log:"
                f"win_size=1024:colors={palette},format=rgba,colorkey=black:0.03:0.06",
                494,
            ),
            "wave": (
                f"showwaves=s=540x420:rate=24:mode=p2p:scale=sqrt:colors={palette},"
                "format=rgba,colorkey=black:0.03:0.06",
                274,
            ),
            "scope": (
                "aformat=channel_layouts=stereo,haas,avectorscope=s=540x540:rate=24:"
                "mode=lissajous_xy:zoom=2:draw=line:scale=sqrt:rc=80:gc=230:bc=255:"
                "rf=10:gf=12:bf=14,format=rgba,colorkey=black:0.03:0.06",
                214,
            ),
        }
        effect, effect_y = art_effects[style]
        filters = (
            "[0:v][1:v]overlay=90:214[plate];"
            f"[plate]drawbox=x=90:y=214:w=540:h=540:color=black@0.36:t=fill[art];"
            "[2:a]asplit=3[art_audio][specaudio][waveaudio];"
            f"[art_audio]{effect}[art_motion];"
            f"[art][art_motion]overlay=90:{effect_y}:eof_action=pass[composite];"
            f"[specaudio]showfreqs=s=548x66:rate=24:mode=bar:ascale=sqrt:fscale=log:"
            f"win_size=1024:colors={palette},format=rgba,colorkey=black:0.02:0.04[spec];"
            f"[waveaudio]showwaves=s=548x65:rate=24:mode=cline:colors={palette},"
            "format=rgba,colorkey=black:0.02:0.04[wave];"
            "[composite][spec]overlay=86:972:eof_action=pass[meter];"
            "[meter][wave]overlay=86:1048:eof_action=pass,format=yuv420p[video]"
        )
        command = [
            FFMPEG_BIN, "-nostdin", "-v", "error", "-filter_complex_threads", "1",
            "-loop", "1", "-framerate", "24", "-i", str(staging / "plate.png"),
            "-loop", "1", "-framerate", "24", "-i", str(staging / "cover.png"), "-i", audio,
            "-filter_complex", filters, "-map", "[video]", "-map", "2:a:0",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-threads", "2",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        ]
        if duration is not None:
            command += ["-t", str(duration)]
        candidate = staging / output.name
        with _CLIP_RENDER_SEMAPHORE:
            subprocess.run(
                [*command, "-shortest", str(candidate)],
                check=True,
                capture_output=True,
                timeout=3600 if duration is None else 120,
                **_subprocess_priority_kwargs(),
            )
        os.replace(candidate, output)


def render_track_video(track, analysis, output_dir, upload_folder=None, style="auto"):
    """Render a full-length vertical visualizer using the original soundtrack."""
    audio_path = _resolve_audio_path(track, upload_folder)
    if not audio_path:
        raise FileNotFoundError("Original track audio is missing.")

    filename = f"track_{int(track.id)}.mp4"
    _render_motion_video(
        audio_path, _resolve_artwork(track, upload_folder), track,
        Path(output_dir) / filename, analysis=analysis, style=style,
    )
    return filename


def create_track_clip_package(
    track,
    duration: float = 15.0,
    generate_video: bool = True,
    upload_folder: Optional[str] = None,
    style: str = "auto",
) -> Dict[str, Any]:
    """
    Full pipeline:
    1. Locate source audio & artwork
    2. Detect energy peak / drop
    3. Generate audio clip in Studio Vault
    4. Generate 9:16 vertical reel in Studio Vault
    5. Return file paths and vault info
    """
    track_id = getattr(track, 'id', 'unknown')
    audio_file = _resolve_audio_path(track, upload_folder=upload_folder)

    if not audio_file:
        return {"error": f"Audio file for track {track_id} not found on server."}

    # Detect highlight
    start_sec, clip_dur = detect_highlight_segment(audio_file, clip_duration=duration)

    # Output paths in Studio Vault
    audio_clip_name = f"track_{track_id}_clip_{int(clip_dur)}s.mp3"
    audio_clip_path = os.path.join(VAULT_DIR, audio_clip_name)

    ok_audio = generate_audio_clip(audio_file, audio_clip_path, start_sec, clip_dur)
    if not ok_audio:
        return {"error": "Failed to cut audio highlight clip."}

    video_clip_name = None
    video_clip_url = None
    video_size = 0

    if generate_video:
        image_src = _resolve_artwork(track, upload_folder=upload_folder)
        style = resolve_motion_style(track, style)

        video_clip_name = f"track_{track_id}_reel_9x16_{int(clip_dur)}s_{style}.mp4"
        video_clip_path = os.path.join(VAULT_DIR, video_clip_name)

        try:
            _render_motion_video(audio_clip_path, image_src, track, video_clip_path, duration=clip_dur, style=style)
        except (OSError, subprocess.SubprocessError):
            logger.exception("I3 Motion reel rendering failed for track %s", track_id)
            return {"error": "Failed to render the highlight video."}
        else:
            video_clip_url = f"/static/vault/{video_clip_name}?v={os.stat(video_clip_path).st_mtime_ns}"
            video_size = os.path.getsize(video_clip_path)

    audio_size = os.path.getsize(audio_clip_path) if os.path.isfile(audio_clip_path) else 0

    return {
        "success": True,
        "track_id": track_id,
        "title": getattr(track, 'title', 'Untitled'),
        "artistname": getattr(track, 'artistname', 'Unknown Artist'),
        "start_time": start_sec,
        "duration": clip_dur,
        "audio_clip_url": f"/static/vault/{audio_clip_name}",
        "video_clip_url": video_clip_url,
        "audio_size_bytes": audio_size,
        "video_size_bytes": video_size,
        "total_vault_bytes": audio_size + video_size,
        "vault_location": VAULT_DIR
    }
