"""
Upload promo pack — I3 Audio, I3 Canvas, and I3 Motion as one persistent background job.

Jobs are persisted in the ``i3_promo_jobs`` database table so interrupted or
queued jobs survive process restarts and are automatically recovered by the
managed worker loop. A small JSON file in Studio Vault is kept in sync as a
fast read cache.
"""

from __future__ import annotations

import json
import fcntl
import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import inspect as sa_inspect

from extensions import db

logger = logging.getLogger(__name__)
_PROMO_WORKER_SEMAPHORE = threading.BoundedSemaphore(1)
_WORKER_LOCK = threading.Lock()
_WORKER_THREAD: Optional[threading.Thread] = None
_WORKER_WAKE_EVENT = threading.Event()
_TABLE_READY = False
_TABLE_LOCK = threading.Lock()

JOBS_DIR = os.path.join("static", "vault", "jobs")
os.makedirs(JOBS_DIR, exist_ok=True)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class PromoJob(db.Model):
    """Persistent studio promo-pipeline job queue entry."""

    __tablename__ = "i3_promo_jobs"

    id = db.Column(db.Integer, primary_key=True)
    track_id = db.Column(db.Integer, nullable=False, index=True)
    user_id = db.Column(db.Integer, nullable=True, index=True)
    status = db.Column(db.String(24), nullable=False, default="queued", index=True)
    step = db.Column(db.String(32), nullable=False, default="upload")
    style = db.Column(db.String(32), nullable=False, default="auto")
    upload_folder = db.Column(db.String(512), nullable=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    max_attempts = db.Column(db.Integer, nullable=False, default=3)
    last_error = db.Column(db.Text, nullable=True)
    result_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)
    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)
    next_retry_at = db.Column(db.DateTime, nullable=True, index=True)

    def to_status_dict(self) -> Dict[str, Any]:
        base: Dict[str, Any] = dict(self.result_json) if isinstance(self.result_json, dict) else {}
        base.update(
            {
                "job_id": int(self.id),
                "track_id": int(self.track_id),
                "user_id": int(self.user_id) if self.user_id is not None else None,
                "status": self.status,
                "step": self.step,
                "style": self.style,
                "attempts": int(self.attempts or 0),
                "max_attempts": int(self.max_attempts or 3),
                "last_error": self.last_error,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "updated_at": self.updated_at.isoformat() if self.updated_at else None,
                "started_at": self.started_at.isoformat() if self.started_at else None,
                "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            }
        )
        return base


def _ensure_promo_jobs_table() -> None:
    global _TABLE_READY
    if _TABLE_READY:
        return
    with _TABLE_LOCK:
        if _TABLE_READY:
            return
        if not sa_inspect(db.engine).has_table(PromoJob.__tablename__):
            PromoJob.__table__.create(bind=db.engine, checkfirst=True)
        _TABLE_READY = True


def reset_promo_table_cache() -> None:
    """Reset table-existence cache (used in tests with fresh in-memory DBs)."""
    global _TABLE_READY
    with _TABLE_LOCK:
        _TABLE_READY = False


def promo_enabled_from_values(values) -> bool:
    """Last submitted i3_promo wins. Missing field means the pack runs."""
    if values is None:
        return True
    if isinstance(values, (list, tuple)):
        if not values:
            return True
        flag = values[-1]
    else:
        flag = values
    return str(flag).strip().lower() in {"1", "on", "true", "yes"}


def job_path(track_id: int) -> str:
    return os.path.join(JOBS_DIR, f"track_{int(track_id)}.json")


def _read_status_file(track_id: int) -> Optional[Dict[str, Any]]:
    path = job_path(track_id)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            return data
    except Exception as exc:
        logger.warning("Could not read promo status for track %s: %s", track_id, exc)
    return {"track_id": int(track_id), "status": "unknown"}


def read_promo_status(track_id: int) -> Dict[str, Any]:
    """Read latest promo job status from DB (if available) and Studio Vault cache."""
    file_data = _read_status_file(track_id)
    try:
        from flask import has_app_context

        if has_app_context():
            _ensure_promo_jobs_table()
            job = (
                PromoJob.query.filter_by(track_id=int(track_id))
                .order_by(PromoJob.id.desc())
                .first()
            )
            if job is not None:
                merged = dict(file_data) if isinstance(file_data, dict) else {}
                merged.update(job.to_status_dict())
                return merged
    except Exception as exc:
        logger.debug("DB promo status fallback to file for track %s: %s", track_id, exc)

    if file_data is not None:
        return file_data
    return {"track_id": int(track_id), "status": "none"}


def list_promo_jobs(
    *,
    user_id: Optional[int] = None,
    track_ids: Optional[List[int]] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Return persisted PromoJob records ordered newest-first."""
    _ensure_promo_jobs_table()
    q = PromoJob.query
    if user_id is not None:
        q = q.filter(PromoJob.user_id == int(user_id))
    if track_ids is not None:
        if not track_ids:
            return []
        q = q.filter(PromoJob.track_id.in_([int(tid) for tid in track_ids]))
    rows = q.order_by(PromoJob.id.desc()).limit(max(1, min(int(limit), 200))).all()
    return [row.to_status_dict() for row in rows]


def _write_status(track_id: int, payload: Dict[str, Any]) -> None:
    payload["track_id"] = int(track_id)
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    path = job_path(track_id)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    os.replace(tmp, path)


def _acquire_job(track_id):
    lock = open(job_path(track_id) + ".lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return None
    return lock


acquire_job_lock = _acquire_job


def run_upload_promo(track_id: int, upload_folder: Optional[str] = None, *, style="auto") -> Dict[str, Any]:
    lock = _acquire_job(track_id)
    if lock is None:
        return read_promo_status(track_id)
    with lock:
        return _run_upload_promo(track_id, upload_folder, style)


def _run_upload_promo(track_id: int, upload_folder: Optional[str], style) -> Dict[str, Any]:
    """Build artwork, a highlight reel, and a full-length video."""
    from flask import current_app
    from blockchain_models import Track
    from extensions import db
    from utils.audio_clipping import create_track_clip_package, render_track_video, resolve_motion_style
    from utils.audio_intelligence import analyze_track_model
    from utils.i3_canvas import generate_track_canvas

    track = Track.query.get(int(track_id))
    if track is None:
        result = {"status": "error", "error": "Track not found"}
        _write_status(track_id, result)
        return result

    _write_status(track_id, {"status": "running", "step": "audio"})
    analysis = {}
    try:
        if getattr(track, "audio_filename", None):
            analysis = analyze_track_model(track, upload_folder=upload_folder, commit=True) or {}
    except Exception as exc:
        logger.exception("I3 Audio step failed for track %s", track_id)
        analysis = {"error": str(exc)}

    spotlight = {}
    try:
        if not analysis.get("error"):
            from economics.spotlight import consider_auto_spotlight

            spotlight = consider_auto_spotlight(track)
    except Exception as exc:
        logger.exception("Spotlight scoring failed for track %s", track_id)
        spotlight = {"error": str(exc), "placed": False}

    _write_status(track_id, {"status": "running", "step": "canvas", "analysis": _public_analysis(analysis)})
    canvas = {}
    try:
        has_cover = getattr(track, "track_image_filename", None) not in (None, "", "default_cover.jpg")
        canvas["release"] = generate_track_canvas(
            track,
            style="release",
            upload_folder=upload_folder,
            apply_cover=not has_cover,
        )
        canvas["story"] = generate_track_canvas(
            track,
            style="story",
            upload_folder=upload_folder,
            apply_cover=True,
        )
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.exception("I3 Canvas step failed for track %s", track_id)
        canvas = {"error": str(exc)}

    _write_status(track_id, {"status": "running", "step": "motion"})
    style = resolve_motion_style(track, style, analysis)
    clip = {}
    try:
        if getattr(track, "audio_filename", None):
            clip = create_track_clip_package(
                track,
                duration=15.0,
                generate_video=True,
                upload_folder=upload_folder,
                style=style,
            )
        else:
            clip = {"skipped": True, "reason": "No audio file on this upload."}
    except Exception as exc:
        logger.exception("I3 Motion step failed for track %s", track_id)
        clip = {"error": str(exc)}

    full_video = {"status": "skipped"}
    if getattr(track, "audio_filename", None):
        _write_status(track_id, {"status": "running", "step": "full_video"})
        try:
            render_track_video(
                track, analysis, Path(current_app.instance_path) / "i3_track_videos", upload_folder, style=style
            )
            full_video = {"status": "ready", "style": style}
            if not getattr(track, "video_filename", None):
                updated = False
                if hasattr(track, "playback_mode") and getattr(track, "playback_mode", None) in (None, "", "audio"):
                    track.playback_mode = "both"
                    updated = True
                if hasattr(track, "video_resolution") and not getattr(track, "video_resolution", None):
                    track.video_resolution = "720p"
                    updated = True
                if updated:
                    try:
                        db.session.commit()
                    except Exception:
                        db.session.rollback()
                        logger.warning("Could not persist playback_mode/video_resolution after full video render for track %s", track_id)
        except Exception:
            logger.exception("Full-length video render failed for track %s", track_id)
            full_video = {"status": "error", "error": "Full-length video render failed."}

    result = {
        "status": "partial" if analysis.get("error") or clip.get("error") or canvas.get("error")
        or full_video["status"] == "error" else "ready",
        "analysis": _public_analysis(analysis),
        "canvas": _public_canvas(canvas),
        "clip": _public_clip(clip),
        "full_video": full_video,
        "spotlight": {
            "placed": bool(spotlight.get("placed")),
            "score": spotlight.get("score"),
            "reason": spotlight.get("reason"),
            "error": spotlight.get("error"),
        },
    }
    if analysis.get("error") or canvas.get("error") or clip.get("error"):
        result["errors"] = {
            "audio": analysis.get("error"),
            "canvas": canvas.get("error"),
            "motion": clip.get("error"),
        }
    _write_status(track_id, result)
    return result


def _sync_job_step(job_id: Optional[int], *, step: Optional[str] = None, status: Optional[str] = None) -> None:
    if job_id is None:
        return
    try:
        row = db.session.get(PromoJob, int(job_id))
        if row is None:
            return
        if step is not None:
            row.step = step
        if status is not None:
            row.status = status
        row.updated_at = _utcnow()
        db.session.commit()
    except Exception:
        db.session.rollback()


def recover_stalled_promo_jobs() -> int:
    """Re-queue any jobs left in 'running' state after a process restart/crash."""
    _ensure_promo_jobs_table()
    now = _utcnow()
    stalled = PromoJob.query.filter(PromoJob.status == "running").all()
    recovered = 0
    for job in stalled:
        lock = _acquire_job(job.track_id)
        if lock is None:
            # Another live worker still holds the advisory lock for this track.
            continue
        lock.close()
        if int(job.attempts or 0) >= int(job.max_attempts or 3):
            job.status = "error"
            job.last_error = job.last_error or "Exceeded max attempts after worker interruption."
            job.finished_at = now
        else:
            job.status = "queued"
            job.step = "recovered"
            job.next_retry_at = now
            _write_status(job.track_id, {"status": "queued", "step": "recovered", "job_id": int(job.id)})
        job.updated_at = now
        recovered += 1
    if recovered:
        db.session.commit()
    return recovered


def process_next_promo_job(app) -> bool:
    """Claim and execute the next due queued PromoJob. Returns True if a job was processed."""
    with app.app_context():
        _ensure_promo_jobs_table()
        now = _utcnow()
        job = (
            PromoJob.query.filter(
                PromoJob.status == "queued",
                db.or_(PromoJob.next_retry_at.is_(None), PromoJob.next_retry_at <= now),
            )
            .order_by(PromoJob.id.asc())
            .first()
        )
        if job is None:
            return False

        lock = _acquire_job(job.track_id)
        if lock is None:
            return False

        job_id = int(job.id)
        track_id = int(job.track_id)
        upload_folder = job.upload_folder
        style = job.style or "auto"

        try:
            with _PROMO_WORKER_SEMAPHORE:
                job = db.session.get(PromoJob, job_id)
                if job is None or job.status != "queued":
                    return False
                job.status = "running"
                job.step = "audio"
                job.attempts = int(job.attempts or 0) + 1
                job.started_at = job.started_at or _utcnow()
                job.next_retry_at = None
                job.updated_at = _utcnow()
                db.session.commit()

                try:
                    result = _run_upload_promo(track_id, upload_folder, style)
                    job = db.session.get(PromoJob, job_id)
                    if job is not None:
                        job.status = result.get("status") or "ready"
                        job.step = "done"
                        job.result_json = result
                        job.last_error = result.get("error")
                        job.finished_at = _utcnow()
                        job.updated_at = _utcnow()
                        db.session.commit()
                except Exception as exc:
                    db.session.rollback()
                    logger.exception("I3 promo pack failed for track %s (job %s)", track_id, job_id)
                    job = db.session.get(PromoJob, job_id)
                    if job is not None:
                        job.last_error = str(exc)
                        job.updated_at = _utcnow()
                        if int(job.attempts or 0) < int(job.max_attempts or 3):
                            backoff = 15 * int(job.attempts or 1)
                            job.status = "queued"
                            job.step = "retry_scheduled"
                            job.next_retry_at = _utcnow() + timedelta(seconds=backoff)
                            _write_status(
                                track_id,
                                {
                                    "status": "queued",
                                    "step": "retry_scheduled",
                                    "job_id": job_id,
                                    "error": str(exc),
                                },
                            )
                        else:
                            job.status = "error"
                            job.step = "failed"
                            job.finished_at = _utcnow()
                            _write_status(
                                track_id,
                                {"status": "error", "job_id": job_id, "error": str(exc)},
                            )
                        db.session.commit()
                return True
        finally:
            lock.close()


def _promo_worker_loop(app) -> None:
    try:
        with app.app_context():
            recover_stalled_promo_jobs()
    except Exception:
        logger.exception("Failed recovering stalled promo jobs on worker startup")

    while True:
        _WORKER_WAKE_EVENT.clear()
        try:
            processed = process_next_promo_job(app)
            if processed:
                continue
        except Exception:
            logger.exception("Unexpected error in persistent promo worker loop")
        _WORKER_WAKE_EVENT.wait(timeout=5.0)


def ensure_promo_worker_started(app) -> None:
    """Start the managed persistent promo worker thread once per process."""
    global _WORKER_THREAD
    with _WORKER_LOCK:
        if _WORKER_THREAD is not None and _WORKER_THREAD.is_alive():
            _WORKER_WAKE_EVENT.set()
            return
        _WORKER_THREAD = threading.Thread(
            target=_promo_worker_loop,
            args=(app,),
            name="i3-promo-worker",
            daemon=True,
        )
        _WORKER_THREAD.start()
        _WORKER_WAKE_EVENT.set()


def queue_upload_promo(
    track_id: int,
    upload_folder: Optional[str],
    app,
    *,
    style="auto",
    user_id: Optional[int] = None,
    start_worker: bool = True,
) -> Dict[str, Any]:
    """Persist a promo job in DB (deduplicated per track) and wake the worker."""
    with app.app_context():
        _ensure_promo_jobs_table()
        existing = (
            PromoJob.query.filter(
                PromoJob.track_id == int(track_id),
                PromoJob.status.in_(("queued", "running")),
            )
            .order_by(PromoJob.id.desc())
            .first()
        )
        if existing is not None:
            if start_worker:
                ensure_promo_worker_started(app)
            return existing.to_status_dict()

        resolved_user_id = user_id
        if resolved_user_id is None:
            try:
                from blockchain_models import Track

                trk = db.session.get(Track, int(track_id))
                if trk is not None:
                    resolved_user_id = getattr(trk, "user_id", None) or getattr(trk, "artist_id", None)
            except Exception:
                pass

        job = PromoJob(
            track_id=int(track_id),
            user_id=int(resolved_user_id) if resolved_user_id is not None else None,
            status="queued",
            step="upload",
            style=str(style or "auto"),
            upload_folder=str(upload_folder) if upload_folder else None,
            attempts=0,
            max_attempts=3,
        )
        db.session.add(job)
        db.session.commit()
        payload = job.to_status_dict()
        _write_status(track_id, payload)

    if start_worker:
        ensure_promo_worker_started(app)
    return payload


def _public_analysis(analysis: Dict[str, Any]) -> Dict[str, Any]:
    if not analysis:
        return {}
    return {
        "bpm": analysis.get("bpm"),
        "energy": analysis.get("energy"),
        "mood_tag": analysis.get("mood_tag"),
        "error": analysis.get("error"),
    }


def _public_canvas(canvas: Dict[str, Any]) -> Dict[str, Any]:
    if canvas.get("error"):
        return {"error": canvas["error"]}
    out = {}
    for key in ("release", "story"):
        item = canvas.get(key) or {}
        if item:
            out[key] = {
                "url": item.get("canvas_url"),
                "applied": item.get("applied"),
                "style": item.get("style"),
            }
    return out


def _public_clip(clip: Dict[str, Any]) -> Dict[str, Any]:
    if not clip:
        return {}
    return {
        "audio_clip_url": clip.get("audio_clip_url"),
        "video_clip_url": clip.get("video_clip_url"),
        "start_time": clip.get("start_time"),
        "duration": clip.get("duration"),
        "skipped": clip.get("skipped"),
        "error": clip.get("error"),
    }
