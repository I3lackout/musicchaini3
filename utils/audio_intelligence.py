"""
Audio Intelligence Module for MusicChain-iThree (I3 Audio Engine)
Provides fast, lightweight, CPU-efficient audio analysis:
- BPM / Tempo detection
- Energy calculation (0-100)
- Spectral brightness & Mood classification
- Automatic track metadata enrichment for K-DJ and AI-DJ (DJ-I3LACKOUT)
"""

import os
import logging
from typing import Dict, Any, Optional
import numpy as np

logger = logging.getLogger(__name__)

# Try to import audio libraries gracefully
try:
    import librosa
    AUDIO_ANALYSIS_AVAILABLE = True
except ImportError:
    AUDIO_ANALYSIS_AVAILABLE = False
    logger.warning("librosa not installed. Audio intelligence running in degraded mode.")


def classify_mood(bpm: Optional[int], energy: int, spectral_centroid: float) -> str:
    """Classify track mood based on BPM, Energy and Spectral Brightness."""
    effective_bpm = bpm or 120

    if energy >= 75 and effective_bpm >= 126:
        return "Hype / Club"
    elif energy >= 60 and effective_bpm >= 120:
        return "Drive / Peak Time"
    elif energy >= 45 and effective_bpm >= 115:
        return "Energetic Groove"
    elif energy >= 30 and spectral_centroid > 2200:
        return "Bright / Uplifting"
    elif energy < 35 and effective_bpm <= 110:
        return "Chill / Deep"
    elif spectral_centroid < 1400:
        return "Dark / Atmospheric"
    else:
        return "Melodic Flow"


def analyze_audio_file(file_path: str, max_duration: float = 25.0) -> Dict[str, Any]:
    """
    Lightweight audio analysis run on CPU in ~2 seconds.
    Extracts BPM, Energy (0-100), and Mood Tag.
    """
    if not AUDIO_ANALYSIS_AVAILABLE:
        return {"error": "librosa unavailable", "bpm": None, "energy": None, "mood_tag": None}

    if not os.path.isfile(file_path):
        return {"error": f"File not found: {file_path}", "bpm": None, "energy": None, "mood_tag": None}

    try:
        # Load a focused 25s snippet (offset by 10s to skip silence/intros)
        y, sr = librosa.load(file_path, sr=16000, duration=max_duration, offset=10.0)

        # Fallback if track is shorter than 10 seconds
        if len(y) == 0:
            y, sr = librosa.load(file_path, sr=16000, duration=max_duration, offset=0.0)

        if len(y) == 0:
            return {"error": "Audio file contains no playable samples", "bpm": None, "energy": None, "mood_tag": None}

        # 1. BPM / Tempo detection
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        tempo = librosa.feature.tempo(onset_envelope=onset_env, sr=sr)
        raw_bpm = float(tempo[0] if isinstance(tempo, (list, np.ndarray)) else tempo)
        bpm = int(round(raw_bpm))
        # Keep BPM within realistic dance/music range (60-200)
        if bpm > 0:
            while bpm < 65:
                bpm *= 2
            while bpm > 195:
                bpm //= 2
        else:
            bpm = 120

        # 2. RMS Energy (scaled 0 to 100)
        rms = float(np.mean(librosa.feature.rms(y=y)))
        energy = int(min(100, max(0, rms * 400)))

        # 3. Spectral Centroid (Timbre brightness)
        centroid = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))

        # 4. Mood Tag Classification
        mood_tag = classify_mood(bpm, energy, centroid)

        return {
            "bpm": bpm,
            "energy": energy,
            "mood_tag": mood_tag,
            "spectral_centroid": round(centroid, 1),
            "rms": round(rms, 4),
            "error": None
        }

    except Exception as e:
        logger.exception("Error analyzing audio file %s: %s", file_path, e)
        return {"error": str(e), "bpm": None, "energy": None, "mood_tag": None}


def analyze_track_model(
    track,
    upload_folder: Optional[str] = None,
    commit: bool = True,
    overwrite_mood: bool = False,
) -> Dict[str, Any]:
    """Analyze a Track model instance and persist BPM, Energy, and Mood to the DB."""
    from extensions import db

    # Resolve file path (audio first, then video fallback for video-only uploads)
    file_path = None
    for attr in ("audio_filename", "video_filename"):
        filename = getattr(track, attr, None)
        if not filename:
            continue
        if upload_folder:
            candidate = os.path.join(upload_folder, filename)
            if os.path.isfile(candidate):
                file_path = candidate
                break

        static_candidate = os.path.join("static", "uploads", filename)
        if os.path.isfile(static_candidate):
            file_path = static_candidate
            break

    if not file_path and getattr(track, 'file_path', None) and os.path.isfile(track.file_path):
        file_path = track.file_path

    if not file_path:
        return {"error": f"Audio file for track {getattr(track, 'id', 'unknown')} could not be found."}

    results = analyze_audio_file(file_path)

    if not results.get("error"):
        track.bpm = results["bpm"]
        track.energy = results["energy"]
        if overwrite_mood or not getattr(track, "mood_tag", None):
            track.mood_tag = results["mood_tag"]
        if commit:
            try:
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                logger.error("Failed to commit track audio intelligence: %s", e)

    return results
