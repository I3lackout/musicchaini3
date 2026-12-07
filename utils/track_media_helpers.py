"""Helpers for fast track editing, video encoding offload, and import deduplication."""

from __future__ import annotations

import hashlib
import logging
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy.orm import load_only

logger = logging.getLogger(__name__)

_TRACKING_QUERY_PARAMS = {
    "fbclid",
    "feature",
    "gclid",
    "igraph",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
    "s",
    "si",
}

_VIDEO_ENCODE_SEMAPHORE = threading.BoundedSemaphore(1)
_EDIT_VIDEO_JOBS_LOCK = threading.Lock()
_EDIT_VIDEO_JOBS: dict[str, dict[str, Any]] = {}
_EDIT_VIDEO_JOB_TTL_SECONDS = 3600.0


def normalize_media_url(url: str) -> str:
    """Return a canonical representation of an external media URL for deduplication."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if not parsed.scheme or not parsed.netloc:
        return raw.rstrip("/")

    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]

    # Collapse youtu.be/<id> into youtube.com/watch?v=<id> for canonical matching.
    path = parsed.path or "/"
    query_items = parse_qsl(parsed.query, keep_blank_values=False)
    if netloc == "youtu.be" and path.strip("/"):
        video_id = path.strip("/").split("/")[0]
        netloc = "youtube.com"
        path = "/watch"
        query_items = [("v", video_id), *[(k, v) for k, v in query_items if k != "v"]]
    elif netloc.endswith("youtube.com") and path == "/shorts/" + path[8:]:
        short_id = path[8:].strip("/")
        if short_id:
            path = "/watch"
            query_items = [("v", short_id)]

    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    filtered_query = sorted(
        (k, v)
        for k, v in query_items
        if not (k.lower().startswith("utm_") or k.lower() in _TRACKING_QUERY_PARAMS)
    )
    return urlunparse((scheme, netloc, path, "", urlencode(filtered_query), ""))


def compute_file_sha256(file_path: str | Path) -> str:
    """Compute SHA-256 hex digest of a media file in 64KB chunks."""
    digest = hashlib.sha256()
    with Path(file_path).open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def attach_external_import_metadata(
    track: Any,
    media_url: str,
    canonical_url: str,
    *,
    file_hash: str | None = None,
    provider: str | None = None,
) -> None:
    """Persist canonical external URL and file hash onto Track without overwriting classification."""
    if file_hash:
        track.file_hash = file_hash
    data = dict(track.progression_json) if isinstance(track.progression_json, dict) else {}
    ext_meta = {
        "source_url": canonical_url,
        "original_url": (media_url or "").strip(),
    }
    if provider:
        ext_meta["provider"] = str(provider)[:64]
    data["external_import"] = ext_meta
    track.progression_json = data


def find_duplicate_external_import(session: Any, track_model: Any, user_id: int, media_url: str):
    """Find an active Track previously imported from the same canonical media URL by this user."""
    canonical = normalize_media_url(media_url)
    raw = (media_url or "").strip()
    if not canonical and not raw:
        return None
    candidates = (
        session.query(track_model)
        .options(
            load_only(
                track_model.id,
                track_model.title,
                track_model.trackname,
                track_model.progression_json,
                track_model.file_hash,
            )
        )
        .filter(
            track_model.user_id == user_id,
            track_model.is_deleted.is_(False),
        )
        .all()
    )
    for row in candidates:
        pdata = row.progression_json if isinstance(row.progression_json, dict) else {}
        ext = pdata.get("external_import")
        if not isinstance(ext, dict):
            continue
        stored_canonical = (ext.get("source_url") or "").strip()
        stored_raw = (ext.get("original_url") or "").strip()
        if (canonical and stored_canonical == canonical) or (raw and stored_raw == raw):
            return row
    return None


def find_duplicate_audio_hash(session: Any, track_model: Any, user_id: int, file_hash: str):
    """Find an active Track with the same audio file SHA-256 hash uploaded by this user."""
    if not file_hash:
        return None
    return (
        session.query(track_model)
        .options(load_only(track_model.id, track_model.title, track_model.trackname, track_model.file_hash))
        .filter(
            track_model.user_id == user_id,
            track_model.is_deleted.is_(False),
            track_model.file_hash == file_hash,
        )
        .first()
    )


def invalidate_track_blockchain_caches() -> None:
    """Clear in-process caches referencing track titles, registries, and TrackBlock pages."""
    try:
        from musicchain.identity.track_registry import get_track_registry

        get_track_registry().clear()
    except Exception as exc:
        logger.debug("TrackRegistry clear skipped: %s", exc)

    try:
        from routes.trackblockchain import blockchain_ui_helpers as buh

        buh._REFRESH_TRACK_BLOCKCHAIN_CACHE.clear()
        buh._FULL_CHART_CACHE.clear()
        buh._FULL_STATS_ECONOMICS_CACHE.clear()
    except Exception as exc:
        logger.debug("blockchain_ui_helpers cache clear skipped: %s", exc)

    try:
        from routes.trackblockchain import trackblockchain as tb_mod

        tb_mod._PAGE_SOUL_CACHE.clear()
    except Exception as exc:
        logger.debug("trackblockchain cache clear skipped: %s", exc)


def sync_track_metadata_across_chain(
    session: Any,
    track_block_model: Any,
    artist_model: Any,
    track: Any,
    *,
    artistname: str,
    trackname: str,
    title_form: str,
    genre: str,
) -> None:
    """Keep Artist, TrackBlock metadata, and in-process caches synchronized on track edit."""
    clean_artist = (artistname or "").strip()[:100]
    clean_title = (title_form or trackname or "").strip()[:100]
    clean_genre = (genre or "").strip()[:50]

    if artist_model is not None and clean_artist:
        artist_row = session.query(artist_model).filter_by(name=clean_artist).first()
        if artist_row is None:
            artist_row = artist_model(name=clean_artist)
            session.add(artist_row)
            session.flush()
        track.artist_id = artist_row.id

    if track_block_model is not None and getattr(track, "id", None) is not None:
        blocks = session.query(track_block_model).filter_by(track_id=track.id).all()
        for blk in blocks:
            blk.title = clean_title[:255]
            blk.artistname = clean_artist[:255]
            if clean_genre:
                blk.genre = clean_genre


def _prune_edit_video_jobs(now_ts: float) -> None:
    expired = [
        jid
        for jid, info in _EDIT_VIDEO_JOBS.items()
        if now_ts - float(info.get("updated_at") or now_ts) > _EDIT_VIDEO_JOB_TTL_SECONDS
    ]
    for jid in expired:
        _EDIT_VIDEO_JOBS.pop(jid, None)


def get_edit_track_video_job(job_id: str, user_id: int) -> dict[str, Any] | None:
    """Return status dict for an asynchronous edit_track video encoding job."""
    if not job_id:
        return None
    with _EDIT_VIDEO_JOBS_LOCK:
        _prune_edit_video_jobs(time.monotonic())
        info = _EDIT_VIDEO_JOBS.get(job_id)
        if not info or info.get("user_id") != user_id:
            return None
        return {
            "job_id": job_id,
            "track_id": info.get("track_id"),
            "status": info.get("status"),
            "video_filename": info.get("video_filename"),
            "error": info.get("error"),
        }


def submit_edit_track_video_job(
    *,
    app_obj: Any,
    track_model: Any,
    db_obj: Any,
    track_id: int,
    user_id: int,
    temp_dir: Path,
    source_path: Path,
    output_filename: str,
    save_dir: str,
) -> str:
    """Encode an uploaded edit_track video asynchronously and update Track when ready."""
    from video_utils import encode_track_video

    job_id = uuid.uuid4().hex
    now_ts = time.monotonic()
    with _EDIT_VIDEO_JOBS_LOCK:
        _prune_edit_video_jobs(now_ts)
        _EDIT_VIDEO_JOBS[job_id] = {
            "job_id": job_id,
            "track_id": track_id,
            "user_id": user_id,
            "status": "processing",
            "video_filename": None,
            "error": None,
            "updated_at": now_ts,
        }

    def _worker() -> None:
        output_path = Path(save_dir) / output_filename
        try:
            with _VIDEO_ENCODE_SEMAPHORE:
                encode_track_video(source_path, output_path)
            with app_obj.app_context():
                trk = db_obj.session.get(track_model, track_id)
                if trk is None or getattr(trk, "user_id", None) != user_id or getattr(trk, "is_deleted", False):
                    output_path.unlink(missing_ok=True)
                    raise RuntimeError("Track is no longer available for video update.")
                trk.video_filename = output_filename
                trk.audio_filename = trk.audio_filename or ""
                if hasattr(trk, "playback_mode") and trk.audio_filename:
                    trk.playback_mode = "both"
                if getattr(trk, "waveform_image_filename", None) in (None, "", "default_waveform.png"):
                    wf_ok, wf_filename, _ = generate_waveform_png_for_track(trk, save_dir)
                    if wf_ok and wf_filename:
                        trk.waveform_image_filename = wf_filename
                db_obj.session.commit()
            invalidate_track_blockchain_caches()
            with _EDIT_VIDEO_JOBS_LOCK:
                if job_id in _EDIT_VIDEO_JOBS:
                    _EDIT_VIDEO_JOBS[job_id].update(
                        {
                            "status": "ready",
                            "video_filename": output_filename,
                            "updated_at": time.monotonic(),
                        }
                    )
        except Exception as exc:
            logger.exception("Async edit_track video encode failed for track %s", track_id)
            output_path.unlink(missing_ok=True)
            with _EDIT_VIDEO_JOBS_LOCK:
                if job_id in _EDIT_VIDEO_JOBS:
                    _EDIT_VIDEO_JOBS[job_id].update(
                        {
                            "status": "failed",
                            "error": str(exc) or "Video encoding failed.",
                            "updated_at": time.monotonic(),
                        }
                    )
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    worker = threading.Thread(
        target=_worker,
        name=f"edit-video-{track_id}",
        daemon=True,
    )
    worker.start()
    return job_id


def extract_audio_from_video_file(
    video_path: str | Path,
    output_audio_path: str | Path,
    *,
    bitrate: str = "192k",
) -> bool:
    """Extract the audio stream from a video file into an audio file (.wav or .mp3)."""
    import shutil
    import subprocess

    src = Path(video_path)
    dst = Path(output_audio_path)
    if not src.is_file():
        return False

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        cmd = [ffmpeg_bin, "-y", "-i", str(src), "-vn"]
        if dst.suffix.lower() == ".mp3":
            cmd.extend(["-acodec", "libmp3lame", "-b:a", bitrate])
        else:
            cmd.extend(["-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2"])
        cmd.append(str(dst))
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode == 0 and dst.is_file() and dst.stat().st_size > 0:
            return True

    try:
        from moviepy import VideoFileClip

        clip = VideoFileClip(str(src))
        try:
            if clip.audio is None:
                return False
            clip.audio.write_audiofile(str(dst), logger=None)
        finally:
            clip.close()
        return dst.is_file() and dst.stat().st_size > 0
    except Exception:
        logger.exception("Failed to extract audio from video %s", src)
        return False


def render_waveform_png(audio_path: str | Path, output_png_path: str | Path) -> bool:
    """Render a waveform PNG from an audio file using librosa/matplotlib with ffmpeg fallback."""
    import shutil
    import subprocess

    src = Path(audio_path)
    dst = Path(output_png_path)
    if not src.is_file():
        return False

    try:
        import librosa
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        from scipy.ndimage import uniform_filter1d

        y, sr = librosa.load(str(src), sr=None)
        if y.size == 0 or sr <= 0:
            raise ValueError("Empty audio buffer")
        peak = float(np.max(np.abs(y)))
        if peak > 0:
            y = y / peak
        times = np.linspace(0, len(y) / sr, len(y))
        y_smoothed = uniform_filter1d(y, size=5)

        fig = plt.figure(figsize=(10, 4), facecolor="black")
        try:
            ax = fig.gca()
            ax.set_facecolor("black")
            ax.plot(times, y_smoothed, color="#FF0000")
            ax.axis("off")
            fig.savefig(str(dst), bbox_inches="tight", facecolor="black", pad_inches=0)
        finally:
            plt.close(fig)
        if dst.is_file() and dst.stat().st_size > 0:
            return True
    except Exception as exc:
        logger.warning("Librosa waveform render failed for %s: %s", src, exc)

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(src),
            "-filter_complex",
            "showwavespic=s=1000x400:colors=#FF0000",
            "-frames:v",
            "1",
            str(dst),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode == 0 and dst.is_file() and dst.stat().st_size > 0:
            return True
    return False


def generate_waveform_png_for_track(track: Any, upload_folder: str | Path) -> tuple[bool, str | None, str | None]:
    """Generate a fresh waveform PNG for a track (audio, video, or both) in upload_folder."""
    import uuid
    from urllib.parse import unquote

    folder = Path(upload_folder)
    audio_name = unquote((getattr(track, "audio_filename", None) or "").strip())
    video_name = unquote((getattr(track, "video_filename", None) or "").strip())

    temp_wav: Path | None = None
    try:
        source_path: Path | None = None
        if audio_name and (folder / audio_name).is_file():
            source_path = folder / audio_name
        elif video_name and (folder / video_name).is_file():
            temp_wav = folder / f"{uuid.uuid4().hex}_wf_tmp.wav"
            if not extract_audio_from_video_file(folder / video_name, temp_wav):
                return False, None, "Could not extract audio from the video file."
            source_path = temp_wav

        if source_path is None:
            return False, None, "No audio or video source file found on disk."

        out_filename = f"{uuid.uuid4().hex}_waveform.png"
        out_path = folder / out_filename
        if not render_waveform_png(source_path, out_path):
            out_path.unlink(missing_ok=True)
            return False, None, "Waveform rendering failed."
        return True, out_filename, None
    finally:
        if temp_wav is not None:
            temp_wav.unlink(missing_ok=True)
