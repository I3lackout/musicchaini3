"""Server-side real FFT spectrogram extractor and cache for I3 TV hardware playback."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

BANDS = 40
FPS = 12
SAMPLE_RATE = 22050
FFT_SIZE = 2048
HOP_SIZE = SAMPLE_RATE // FPS
MAX_DURATION_SECONDS = 3600
FFMPEG_TIMEOUT_SECONDS = 45
CACHE_VERSION = 1


def _ffmpeg_binary() -> str | None:
    found = shutil.which('ffmpeg')
    if found:
        return found
    for candidate in ('/usr/bin/ffmpeg', '/usr/local/bin/ffmpeg'):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def resolve_track_media_path(track, upload_folder, instance_path=None) -> Path | None:
    """Resolve the safest readable audio or video file for spectrum extraction."""
    root = Path(upload_folder).resolve()

    def safe_upload(name):
        if not name:
            return None
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            return None
        return path

    audio_path = safe_upload(getattr(track, 'audio_filename', None))
    if audio_path is not None:
        return audio_path

    video_path = safe_upload(getattr(track, 'video_filename', None))
    if video_path is not None:
        return video_path

    track_id = getattr(track, 'id', None) or getattr(track, 'track_id', None)
    if track_id is not None and instance_path:
        try:
            tid = int(track_id)
        except (TypeError, ValueError):
            tid = None
        if tid is not None:
            rendered = Path(instance_path) / 'i3_track_videos' / f'track_{tid}.mp4'
            if rendered.is_file() and rendered.stat().st_size > 0:
                return rendered
    return None


def _band_bin_ranges(fft_size: int, sample_rate: int, bands: int) -> list[tuple[int, int]]:
    """Build logarithmically spaced FFT bin ranges covering musical frequencies."""
    import numpy as np

    nyquist = sample_rate * 0.5
    max_freq = min(10500.0, nyquist * 0.96)
    edges = np.geomspace(45.0, max_freq, bands + 1)
    freq_per_bin = sample_rate / float(fft_size)
    max_bin = (fft_size // 2) + 1
    ranges: list[tuple[int, int]] = []
    for idx in range(bands):
        lo = max(1, int(np.floor(edges[idx] / freq_per_bin)))
        hi = max(lo + 1, int(np.ceil(edges[idx + 1] / freq_per_bin)))
        lo = min(lo, max_bin - 2)
        hi = min(hi, max_bin - 1)
        if hi <= lo:
            hi = min(max_bin, lo + 1)
        ranges.append((lo, hi))
    return ranges


def extract_spectrum_payload(media_path: str | Path) -> dict | None:
    """Compute a 40-band musical FFT spectrogram from an audio or video file."""
    import numpy as np

    ffmpeg = _ffmpeg_binary()
    if not ffmpeg:
        return None
    source = Path(media_path)
    if not source.is_file():
        return None

    cmd = [
        ffmpeg,
        '-v', 'error',
        '-t', str(MAX_DURATION_SECONDS),
        '-i', str(source),
        '-vn',
        '-ac', '1',
        '-ar', str(SAMPLE_RATE),
        '-f', 'f32le',
        'pipe:1',
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=FFMPEG_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if proc.returncode != 0 or not proc.stdout:
        return None

    raw_bytes = len(proc.stdout) - (len(proc.stdout) % 4)
    if raw_bytes < 4:
        return None
    samples = np.frombuffer(proc.stdout[:raw_bytes], dtype=np.float32)
    sample_count = int(samples.shape[0])
    if sample_count == 0:
        return None

    duration = round(sample_count / float(SAMPLE_RATE), 3)
    if sample_count < FFT_SIZE:
        padded = np.zeros(FFT_SIZE, dtype=np.float32)
        padded[:sample_count] = samples
        starts = [0]
        signal = padded
    else:
        frame_limit = MAX_DURATION_SECONDS * FPS
        starts = list(range(0, sample_count - FFT_SIZE + 1, HOP_SIZE))[:frame_limit]
        if not starts:
            starts = [0]
        signal = samples

    window = np.hanning(FFT_SIZE).astype(np.float32)
    frames = np.stack([signal[s:s + FFT_SIZE] * window for s in starts], axis=0)
    spectra = np.abs(np.fft.rfft(frames, axis=1)) / (FFT_SIZE * 0.5)

    band_ranges = _band_bin_ranges(FFT_SIZE, SAMPLE_RATE, BANDS)
    band_energies = np.empty((spectra.shape[0], BANDS), dtype=np.float32)
    for b_idx, (lo, hi) in enumerate(band_ranges):
        slice_mag = spectra[:, lo:hi]
        band_energies[:, b_idx] = np.sqrt(np.mean(slice_mag * slice_mag, axis=1))

    compressed = np.log1p(band_energies * 24.0)
    peak = float(np.percentile(compressed, 99.5)) if compressed.size else 0.0
    if peak < 1e-4:
        normalized = np.zeros_like(compressed, dtype=np.uint8)
    else:
        # Weight mild perceptual slope across bass-to-air without inventing energy where silent.
        slope = np.linspace(0.92, 1.12, BANDS, dtype=np.float32)
        scaled = np.clip((compressed * slope) / peak, 0.0, 1.0)
        normalized = np.rint(scaled * 255.0).astype(np.uint8)

    frame_count = int(normalized.shape[0])
    return {
        'version': CACHE_VERSION,
        'bands': BANDS,
        'fps': FPS,
        'duration': duration,
        'frame_count': frame_count,
        'frames_b64': base64.b64encode(normalized.tobytes()).decode('ascii'),
    }


def _cache_path(cache_dir: str | Path, track_id: int) -> Path:
    return Path(cache_dir) / 'tv_spectrum_cache' / f'track_{int(track_id)}.v{CACHE_VERSION}.json'


def get_or_build_track_spectrum(
    track_id: int,
    media_path: str | Path,
    cache_dir: str | Path | None = None,
) -> dict | None:
    """Return cached FFT spectrum payload for track_id, computing atomically if missing/stale."""
    source = Path(media_path)
    try:
        stat = source.stat()
    except OSError:
        return None
    mtime_ns = int(getattr(stat, 'st_mtime_ns', int(stat.st_mtime * 1e9)))
    size = int(stat.st_size)

    cache_file = _cache_path(cache_dir, track_id) if cache_dir else None
    if cache_file is not None and cache_file.is_file():
        try:
            cached = json.loads(cache_file.read_text(encoding='utf-8'))
            if (
                cached.get('version') == CACHE_VERSION
                and cached.get('source_mtime_ns') == mtime_ns
                and cached.get('source_size') == size
                and isinstance(cached.get('frames_b64'), str)
            ):
                return {k: v for k, v in cached.items() if not k.startswith('source_')}
        except (OSError, ValueError, TypeError):
            pass

    payload = extract_spectrum_payload(source)
    if payload is None:
        return None

    if cache_file is not None:
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            disk_record = dict(payload, source_mtime_ns=mtime_ns, source_size=size)
            fd, tmp_name = tempfile.mkstemp(prefix='spec_', suffix='.tmp', dir=str(cache_file.parent))
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                    json.dump(disk_record, handle, separators=(',', ':'))
                os.replace(tmp_name, cache_file)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
        except OSError:
            pass

    return payload
