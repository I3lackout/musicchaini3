"""
Handle POST /user/<username>/upload_track — save track to DB and redirect to library.
Ported from app_monolith upload_track (stub previously only flashed success).
"""

from __future__ import annotations

import glob
import logging
import os
import uuid
from typing import Optional

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user
from mutagen import File as MutagenFile
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from extensions import db
from blockchain_models import (
    Artist,
    Track,
    get_remaining_uploads,
    notify_creator_watchers,
)
from routes.helpers.helpers_complete import allowed_file, ensure_user_status, safe_commit
from routes.helpers.thermodynamic_shadow import run_shadow_thermodynamic_hook
from routes.upload.upload_economics import (
    append_action_block_to_pentapool,
    apply_track_upload_economics,
    build_upload_cost_breakdown,
    build_upload_resource_deltas,
    resolve_upload_tier,
)
from routes.helpers.playback_thermodynamics import detect_video_resolution_from_file

logger = logging.getLogger(__name__)

DEFAULT_TRACK_IMAGE = "default.jpg"
AUDIO_EXTENSIONS = {"mp3", "wav", "flac", "m4a", "ogg", "opus"}
VIDEO_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm"}
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


def _upload_dir() -> str:
    save_dir = current_app.config.get("UPLOAD_FOLDER")
    if not save_dir:
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        save_dir = os.path.join(root, "static", "uploads")
    os.makedirs(save_dir, exist_ok=True)
    return save_dir


def _respond_error(username: str, message: str, status: int = 400, *, error_code: Optional[str] = None, v12_eligibility: Optional[dict] = None):
    is_xhr = request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if is_xhr:
        payload = {"error": message, "success": False}
        if error_code:
            payload["error_code"] = error_code
        if v12_eligibility is not None:
            payload["v12_eligibility"] = v12_eligibility
        return jsonify(payload), status
    flash(message, "error")
    if status == 403 and error_code:
        # Render upload page directly with 403 instead of issuing a redirect loop.
        try:
            return (
                render_template(
                    "upload_track.html",
                    title="MusicChain - Upload Track",
                    user=current_user,
                    username=username,
                    user_status=session.get("user_status", {}),
                    v12_eligibility=v12_eligibility,
                    upload_error_message=message,
                ),
                403,
            )
        except Exception:
            from flask import make_response
            from markupsafe import escape

            html = (
                f"<!doctype html><html><body>"
                f"<div role='alert' data-error-code='{escape(error_code)}'>{escape(message)}</div>"
                f"</body></html>"
            )
            return make_response(html, 403)
    return redirect(url_for("upload_track", username=username))


def _apply_eligibility_visibility(track: Track, eligibility, *, force_draft: bool = False) -> None:
    """Level 1 or V1.2 draft → draft (unpublished); eligible → public listing."""
    from musicchain.growth.service import set_track_visibility

    if force_draft:
        set_track_visibility(track, is_published=False, is_private=True)
        return
    if eligibility is None:
        set_track_visibility(track, is_published=True, is_private=False)
        return
    if eligibility.draft_only or not eligibility.public_release:
        set_track_visibility(track, is_published=False, is_private=True)
    else:
        set_track_visibility(track, is_published=True, is_private=False)


def _apply_optional_playback_attrs(track: Track, playback_mode: str, video_resolution: Optional[str]) -> None:
    """Set optional runtime playback columns only when mapped on Track."""
    if hasattr(Track, "playback_mode"):
        setattr(track, "playback_mode", playback_mode)
    if hasattr(Track, "video_resolution"):
        setattr(track, "video_resolution", video_resolution)


def _record_upload_trust_block(user, track: Track, eligibility) -> None:
    """Append a small TrustBlock for a successful upload (creator category)."""
    if eligibility is None or not eligibility.can_upload:
        return
    try:
        from musicchain.core.trust_block_engine import append_trust_block

        append_trust_block(
            db.session,
            int(user.id),
            event_type="TRACK_UPLOAD",
            score_delta=0.75 if eligibility.public_release else 0.35,
            reason=f"Uploaded track #{track.id}"
            + (" (draft)" if not track.is_published else " (public)"),
            category="creator",
            group_key=f"upload_track_{track.id}",
            metadata={"track_id": track.id, "is_published": bool(track.is_published)},
            commit=False,
        )
        safe_commit(db.session)
    except Exception as exc:
        logger.debug("upload trust block skipped: %s", exc)


def _save_image_if_ok(fileobj, save_dir: str) -> Optional[str]:
    if not fileobj or not fileobj.filename:
        return None
    fname = secure_filename(fileobj.filename.strip())
    _, ext = os.path.splitext(fname)
    ext = ext.lower().lstrip(".")
    if ext not in IMAGE_EXTENSIONS:
        return None
    unique = f"{uuid.uuid4().hex}.{ext}"
    fileobj.save(os.path.join(save_dir, unique))
    return unique


def _generate_waveform_image(audio_file_path: str, output_image_path: str) -> bool:
    try:
        import librosa
        import matplotlib.pyplot as plt
        import numpy as np
        from scipy.ndimage import uniform_filter1d

        y, sr = librosa.load(audio_file_path, sr=None)
        peak = np.max(np.abs(y))
        if peak > 0:
            y = y / peak
        times = np.linspace(0, len(y) / sr, len(y))
        y_smoothed = uniform_filter1d(y, size=5)

        plt.figure(figsize=(10, 4), facecolor="black")
        ax = plt.gca()
        ax.set_facecolor("black")
        plt.plot(times, y_smoothed, color="#FF0000")
        plt.axis("off")
        plt.savefig(output_image_path, bbox_inches="tight", facecolor="black", pad_inches=0)
        plt.close()
        return True
    except Exception as exc:
        logger.warning("Waveform generation failed for %s: %s", audio_file_path, exc)
        return False


def _extract_audio_from_video(video_file_path: str, audio_output_path: str) -> None:
    from moviepy.editor import VideoFileClip

    if not os.path.exists(video_file_path):
        raise FileNotFoundError(f"Video file does not exist: {video_file_path}")
    video = VideoFileClip(video_file_path)
    audio = video.audio
    if audio is None:
        raise ValueError("Video has no audio track")
    audio.write_audiofile(audio_output_path, logger=None)
    video.close()


def _normalize_audio(audio_file_path: str, output_file_path: str, target_dBFS: float = -20.0) -> None:
    import librosa
    import numpy as np
    import soundfile as sf

    if not os.path.exists(audio_file_path):
        raise FileNotFoundError(f"Audio file does not exist: {audio_file_path}")

    y, sr = librosa.load(audio_file_path, sr=None)
    rms = np.sqrt(np.mean(np.square(y)))
    current_dBFS = 20 * np.log10(rms) if rms > 0 else -np.inf
    gain = 10 ** ((target_dBFS - current_dBFS) / 20)
    sf.write(output_file_path, y * gain, sr)


def _compute_track_length(track: Track, save_dir: str) -> Optional[float]:
    media_name = track.audio_filename or track.video_filename
    if not media_name:
        return None
    path = os.path.join(save_dir, media_name)
    if not os.path.exists(path):
        return None
    try:
        meta = MutagenFile(path)
        if meta and meta.info and meta.info.length:
            track.length = float(meta.info.length)
            safe_commit(db.session)
            return track.length
    except Exception as exc:
        logger.warning("Failed to compute length for track %s: %s", track.id, exc)
    return None


def _serialize_track(track: Track) -> dict:
    return {
        "id": track.id,
        "title": track.title,
        "artist": track.artistname,
        "genre": track.genre,
        "description": track.description,
        "audio_filename": track.audio_filename,
        "video_filename": track.video_filename,
        "playback_mode": getattr(track, "playback_mode", None) or "audio",
        "video_resolution": getattr(track, "video_resolution", None),
        "waveform_image_filename": track.waveform_image_filename,
        "uploaded_at": track.uploaded_at.isoformat() if track.uploaded_at else None,
        "type": track.type,
    }


def _cleanup_temp_files(directory: str) -> None:
    patterns = ("*_normalized.wav", "*_extracted.wav", "*.tmp")
    for pattern in patterns:
        for file_path in glob.glob(os.path.join(directory, pattern)):
            try:
                os.remove(file_path)
            except OSError as exc:
                logger.debug("Temp cleanup skipped %s: %s", file_path, exc)


def _shorten_filename(filename: str, max_len: int = 120) -> str:
    name, ext = os.path.splitext(filename)
    if len(filename) > max_len:
        return f"{name[: max_len - len(ext) - 1]}{ext}"
    return filename


def _finalize_upload_economics(user, new_track, user_tier: str, tier_rules: dict) -> Optional[object]:
    """
    Apply FUEL/GAS economics, ActionBlock, enrichment, and shadow projection in one commit.
  """
    resource_deltas = build_upload_resource_deltas(tier_rules)
    cost_breakdown = build_upload_cost_breakdown(tier_rules, user_tier)
    effects = {
        "track_minted": True,
        "track_id": new_track.id,
        "track_title": new_track.title,
        "track_type": new_track.type,
        "chain_entry_created": True,
        "genesis_stats_snapshot": True,
        "tier_applied": user_tier,
    }

    apply_track_upload_economics(
        user,
        new_track.id,
        tier_rules=tier_rules,
        user_tier=user_tier,
        resource_deltas=resource_deltas,
        cost_breakdown=cost_breakdown,
    )

    committed_block = None
    try:
        from action_block_factory import create_track_upload

        action_block = create_track_upload(
            user_id=user.id,
            track_id=new_track.id,
            track_title=new_track.title,
            cost_breakdown=cost_breakdown,
            resource_deltas=resource_deltas,
            effects=effects,
            confirmation_data=f"upload_track_{new_track.id}",
        )
        action_block.block_hash = action_block._generate_block_hash()
        db.session.add(action_block)
        db.session.flush()

        try:
            from action_block_transactions import enrich_action_block_with_transactions

            track_data = {
                "track_id": new_track.id,
                "track_title": new_track.title,
                "track_type": new_track.type,
            }
            enrich_action_block_with_transactions(action_block, track_data, commit=False)
        except Exception as exc:
            logger.warning("ActionBlock enrichment skipped for track %s: %s", new_track.id, exc)

        committed_block = action_block
    except Exception as exc:
        logger.warning("ActionBlock staging failed for track %s: %s", new_track.id, exc)

    run_shadow_thermodynamic_hook(
        user_id=user.id,
        event_type="track_upload",
        event_data={"track_id": new_track.id, "tier": user_tier},
        tier_rewards={
            "mccc": 0.0,
            "fuel": resource_deltas["fuel"],
            "gas": resource_deltas["gas"],
        },
        track_id=new_track.id,
    )

    if not safe_commit(db.session):
        db.session.rollback()
        raise RuntimeError("Failed to commit upload economics")

    if committed_block is not None:
        append_action_block_to_pentapool(committed_block)

    return committed_block


def _success_message(user_tier: str, tier_rules: dict, committed_block) -> str:
    msg = (
        f"🚀 Track uploaded successfully. Tier: {user_tier} | "
        f"⚡ PIA: {abs(tier_rules['pinteraction_balance'])} | "
        f"📼 TIA: {abs(tier_rules['tinteraction_balance'])} | "
        f"⛽→🛢️ Fuel→Gas: {tier_rules['fuel_cost']}→{tier_rules['gas_gain']}"
    )
    if committed_block:
        msg += f" | 🟨 Action Block: #{committed_block.id}"
    return msg


def handle_upload_track(username: str):
    """Process upload form POST and persist track immediately."""
    user = current_user
    user_status = session.get("user_status", {})
    save_dir = _upload_dir()

    from musicchain.security.upload_ownership_guard import (
        check_external_url_preflight,
        record_ownership_waf_event,
        verify_artistname_matches_user,
        verify_extracted_media_ownership,
        UploadOwnershipVerdict,
    )

    if (user.username or "").strip().lower() != (username or "").strip().lower():
        verdict = UploadOwnershipVerdict.block(
            "cross_account_upload_route",
            "⚠️ You can only upload to your own account.",
            status_code=403,
            severity="high",
            claimed_creator=username,
        )
        record_ownership_waf_event(verdict)
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"error": verdict.message, "success": False}), 403
        abort(403, description=verdict.message)

    if request.method == "GET":
        eligibility_payload = None
        v12_payload = None
        try:
            from musicchain.core.eligibility_engine import evaluate_result

            eligibility_payload = evaluate_result(user).to_dict()
        except Exception as exc:
            logger.debug("upload eligibility preview skipped: %s", exc)
        try:
            from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility

            v12_payload = evaluate_creator_publishing_eligibility(db.session, user).to_dict()
        except Exception as exc:
            logger.debug("v12 eligibility preview skipped: %s", exc)
        return render_template(
            "upload_track.html",
            title="MusicChain - Upload Track",
            user=user,
            username=username,
            user_status=user_status,
            eligibility=eligibility_payload,
            v12_eligibility=v12_payload,
        )

    try:
        from musicchain.core.privileged_membrane import enter_privileged_mutation

        enter_privileged_mutation(
            "track.upload",
            actor_user_id=int(user.id),
            subject_user_id=int(user.id),
            payload={"username": username},
        )
    except PermissionError as exc:
        return _respond_error(username, str(exc), 403)
    except Exception:
        pass

    # TrustBlock EligibilityEngine — Level 0 deny, Level 1 draft-only, Level 2+ public
    try:
        from musicchain.core.eligibility_engine import evaluate_result

        eligibility = evaluate_result(user)
    except Exception as exc:
        logger.warning("eligibility evaluate failed user=%s: %s", getattr(user, "id", None), exc)
        eligibility = None

    if eligibility is not None and not eligibility.can_upload:
        return _respond_error(
            username,
            (
                f"⚠️ Upload Eligibility denied (Trust {eligibility.trust_score:.1f}/100 — "
                f"{eligibility.level_label}). Explore MusicChain to earn TrustBlocks."
            ),
            403,
        )

    if not get_remaining_uploads(user):
        return _respond_error(username, "⚠️ Upload limit reached for your Membership.", 403)

    if eligibility is not None and eligibility.daily_upload_limit is not None:
        from datetime import datetime, timezone

        from blockchain_models import Track as TrackModel

        start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
        today_count = (
            TrackModel.query.filter_by(user_id=user.id)
            .filter(TrackModel.is_deleted == False)  # noqa: E712
            .filter(TrackModel.uploaded_at >= start)
            .count()
        )
        if today_count >= int(eligibility.daily_upload_limit):
            return _respond_error(
                username,
                (
                    f"⚠️ Trust level {eligibility.level_label} allows "
                    f"{eligibility.daily_upload_limit} upload(s) per day."
                ),
                403,
            )

    is_xhr = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    files = request.files if request.files else {}

    from musicchain.growth.eligibility_v12 import enforce_upload_publish_gate, is_draft_requested

    want_draft = is_draft_requested(data)
    v12_allowed, save_as_draft, v12_status, v12_decision = enforce_upload_publish_gate(
        db.session,
        user,
        want_draft=want_draft,
        endpoint="upload_track_handler",
    )
    if not v12_allowed:
        return _respond_error(
            username,
            v12_decision.reason,
            v12_status,
            error_code=v12_decision.error_code,
            v12_eligibility=v12_decision.to_dict(),
        )

    def _is_i3_promo_enabled() -> bool:
        try:
            from utils.i3_promo import promo_enabled_from_values
            if request.form and "i3_promo" in request.form:
                return promo_enabled_from_values(request.form.getlist("i3_promo"))
            if isinstance(data, dict) and "i3_promo" in data:
                return promo_enabled_from_values(data.get("i3_promo"))
            return True
        except Exception:
            return True

    def _queue_i3_promo(track_obj):
        try:
            from utils.i3_promo import queue_upload_promo
            if not _is_i3_promo_enabled() or not getattr(track_obj, "audio_filename", None):
                return None
            return queue_upload_promo(track_obj.id, save_dir, current_app._get_current_object())
        except Exception as promo_exc:
            logger.warning("I3 promo pack was not queued: %s", promo_exc)
            return None

    audio = files.get("audio")
    video = files.get("video")
    if audio and not getattr(audio, "filename", ""):
        audio = None
    if video and not getattr(video, "filename", ""):
        video = None
    media_url = (data.get("media_url") or "").strip()

    artistname_field = (data.get("artistname") or "").strip()
    artist_verdict = verify_artistname_matches_user(artistname_field, user)
    if not artist_verdict.allowed:
        record_ownership_waf_event(artist_verdict)
        return _respond_error(username, artist_verdict.message, artist_verdict.status_code)
    artistname = (user.username or "").strip()
    trackname = (data.get("trackname") or "").strip()
    title = (data.get("title") or "").strip()
    genre = (data.get("genre") or "Unclassified").strip()
    description = (data.get("description") or "#iThreeMusicChain!").strip()

    if not (audio or video or media_url):
        return _respond_error(username, "⚠️ You must upload an audio/video file or provide a media URL.")

    playback_mode = (data.get("playback_mode") or "").strip().lower()
    if not playback_mode and not media_url:
        if audio and video:
            playback_mode = "both"
        elif video:
            playback_mode = "video"
        elif audio:
            playback_mode = "audio"

    if not media_url:
        if playback_mode == "both":
            if audio and not video and not _is_i3_promo_enabled():
                return _respond_error(
                    username,
                    "⚠️ Both mode requires an audio and video file (or enable the I3 promo pack to render the full-length video).",
                )
        elif playback_mode == "video":
            if not video or audio:
                return _respond_error(username, "⚠️ Video mode requires a video file only.")
        elif playback_mode == "audio":
            if not audio or video:
                return _respond_error(username, "⚠️ Audio mode requires an audio file only.")
        elif playback_mode:
            return _respond_error(username, "⚠️ Invalid playback mode.")
        else:
            return _respond_error(username, "⚠️ Select a playback mode and upload the matching file(s).")

    if not title:
        return _respond_error(username, "⚠️ Title is required.")
    if not trackname and not media_url:
        return _respond_error(username, "⚠️ Track name is required.")

    if artistname and trackname:
        artist_for_dup = Track.query.filter_by(artistname=artistname).first()
        if artist_for_dup:
            maybe_dup = Track.query.filter_by(artist_id=artist_for_dup.artist_id, trackname=trackname).first()
            if maybe_dup:
                return _respond_error(username, "⚠️ This Track from this Creator is already uploaded.")

    new_track = None
    try:
        artist_instance = Artist.query.filter_by(name=artistname).first()
        if not artist_instance:
            artist_instance = Artist(name=artistname)
            db.session.add(artist_instance)
            safe_commit(db.session)
        artistname = artist_instance.name

        user_tier, tier_rules = resolve_upload_tier(user)

        # ---- External media import ----
        if media_url:
            preflight = check_external_url_preflight(
                media_url,
                user,
                session=db.session,
                request_host=getattr(request, "host", None),
            )
            if not preflight.allowed:
                record_ownership_waf_event(preflight, url=media_url)
                return _respond_error(username, preflight.message, preflight.status_code)

            try:
                import yt_dlp
            except ImportError:
                return _respond_error(username, "⚠️ Missing dependency: install yt_dlp via 'pip install yt-dlp'.")

            ydl_opts = {
                "format": "bestaudio/best",
                "outtmpl": os.path.join(save_dir, "%(id)s.%(ext)s"),
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
                "cookiefile": "/root/.config/yt-dlp/youtube-cookies.txt",
                "geo_bypass": True,
                "extract_flat": False,
                "postprocessors": [],
                "retries": 3,
                "socket_timeout": 20,
                "cachedir": False,
            }
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    probe_info = ydl.extract_info(media_url, download=False)
                    meta_verdict = verify_extracted_media_ownership(
                        media_url,
                        probe_info,
                        user,
                        session=db.session,
                        request_host=getattr(request, "host", None),
                    )
                    if not meta_verdict.allowed:
                        record_ownership_waf_event(meta_verdict, url=media_url)
                        return _respond_error(username, meta_verdict.message, meta_verdict.status_code)
                    info = ydl.extract_info(media_url, download=True)
                    file_path = ydl.prepare_filename(info)
            except Exception as exc:
                if "Sign in to confirm" in str(exc):
                    return _respond_error(
                        username,
                        "⚠️ YouTube download requires authentication. Please use SoundCloud or another source.",
                    )
                return _respond_error(username, f"⚠️ Could not download media: {exc}")

            if not os.path.exists(file_path):
                return _respond_error(username, "⚠️ Media file not downloaded properly.")

            title = info.get("title") or title or "Untitled"
            artistname = user.username
            duration = int(info.get("duration") or 0)
            provider = info.get("extractor") or "external"
            ext = os.path.splitext(file_path)[1].lower().lstrip(".")

            normalized_audio = os.path.join(save_dir, f"{uuid.uuid4().hex}_normalized.wav")
            waveform_file = os.path.join(save_dir, f"{uuid.uuid4().hex}_waveform.png")
            try:
                if ext in AUDIO_EXTENSIONS:
                    _normalize_audio(file_path, normalized_audio)
                else:
                    _extract_audio_from_video(file_path, normalized_audio)
                _generate_waveform_image(normalized_audio, waveform_file)
            except Exception as exc:
                return _respond_error(username, f"⚠️ Failed to process audio: {exc}")

            track_type = "mix" if duration > 13 * 60 else "song"
            new_track = Track(
                user_id=user.id,
                artist_id=artist_instance.id,
                artistname=artistname,
                trackname=title,
                title=title,
                genre="Imported",
                description=f"Imported from {provider}",
                audio_filename=_shorten_filename(os.path.basename(file_path)),
                track_image_filename=DEFAULT_TRACK_IMAGE,
                waveform_image_filename=_shorten_filename(os.path.basename(waveform_file)),
                background_image_filename=None,
                video_filename=None,
                type=track_type,
                is_deleted=False,
            )
            _apply_optional_playback_attrs(new_track, "audio", None)
            _apply_eligibility_visibility(new_track, eligibility)
            db.session.add(new_track)
            if not safe_commit(db.session):
                db.session.rollback()
                return _respond_error(username, "⚠️ Failed to save track to database.", 500)

            try:
                _finalize_upload_economics(user, new_track, user_tier, tier_rules)
            except Exception as exc:
                logger.exception("Upload economics failed for imported track %s: %s", new_track.id, exc)
                db.session.rollback()
                return _respond_error(username, "⚠️ Track saved but resource economics failed.", 500)

            _compute_track_length(new_track, save_dir)
            _record_upload_trust_block(user, new_track, eligibility)
            notify_creator_watchers(user.id, new_track)
            _cleanup_temp_files(save_dir)
            ensure_user_status(user, force=True)
            msg = f"✅ Imported {title} from {provider} successfully! " + _success_message(
                user_tier, tier_rules, None
            )
            if request.is_json or is_xhr:
                return jsonify({"success": True, "message": msg, "track": _serialize_track(new_track)}), 201
            flash(msg, "success")
            return redirect(url_for("library"))

        # ---- Both audio + video upload ----
        if audio and video:
            audio_filename = secure_filename(audio.filename.strip())
            video_filename_orig = secure_filename(video.filename.strip())
            if not allowed_file(audio_filename, AUDIO_EXTENSIONS):
                return _respond_error(username, "⚠️ Invalid audio file format")
            if not allowed_file(video_filename_orig, VIDEO_EXTENSIONS):
                return _respond_error(username, "⚠️ Invalid video file format")

            unique_audio = f"{uuid.uuid4().hex}_{audio_filename}"
            unique_video = f"{uuid.uuid4().hex}_{video_filename_orig}"
            audio_path = os.path.join(save_dir, unique_audio)
            video_path = os.path.join(save_dir, unique_video)
            audio.save(audio_path)
            video.save(video_path)

            video_resolution = detect_video_resolution_from_file(video_path)

            try:
                mutagen_audio = MutagenFile(audio_path)
                duration_seconds = mutagen_audio.info.length if mutagen_audio and mutagen_audio.info else 0
            except Exception as exc:
                logger.error("Failed to read audio metadata: %s", exc)
                return _respond_error(username, "⚠️ Failed to process the audio file.")

            track_type = "mix" if (duration_seconds or 0) / 60 > 13 else "song"
            waveform_filename = f"{unique_audio}.png"
            waveform_path = os.path.join(save_dir, waveform_filename)
            if not _generate_waveform_image(audio_path, waveform_path):
                waveform_filename = "default_waveform.png"

            track_image_filename = _save_image_if_ok(files.get("track_image"), save_dir) or DEFAULT_TRACK_IMAGE
            background_image_filename = _save_image_if_ok(files.get("background_image"), save_dir)

            new_track = Track(
                user_id=user.id,
                artist_id=artist_instance.id,
                artistname=artistname,
                trackname=trackname or title,
                title=title,
                audio_filename=unique_audio,
                video_filename=unique_video,
                track_image_filename=track_image_filename,
                waveform_image_filename=waveform_filename,
                background_image_filename=background_image_filename,
                genre=genre,
                description=description,
                type=track_type,
                is_deleted=False,
            )
            _apply_optional_playback_attrs(new_track, "both", video_resolution)

        # ---- Local audio upload ----
        elif audio:
            filename = secure_filename(audio.filename.strip())
            if not allowed_file(filename, AUDIO_EXTENSIONS):
                return _respond_error(username, "⚠️ Invalid audio file format")

            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            audio_path = os.path.join(save_dir, unique_filename)
            audio.save(audio_path)

            try:
                mutagen_audio = MutagenFile(audio_path)
                duration_seconds = mutagen_audio.info.length if mutagen_audio and mutagen_audio.info else 0
            except Exception as exc:
                logger.error("Failed to read audio metadata: %s", exc)
                return _respond_error(username, "⚠️ Failed to process the audio file.")

            track_type = "mix" if (duration_seconds or 0) / 60 > 13 else "song"
            waveform_filename = f"{unique_filename}.png"
            waveform_path = os.path.join(save_dir, waveform_filename)
            if not _generate_waveform_image(audio_path, waveform_path):
                waveform_filename = "default_waveform.png"

            track_image_filename = _save_image_if_ok(files.get("track_image"), save_dir) or DEFAULT_TRACK_IMAGE
            background_image_filename = _save_image_if_ok(files.get("background_image"), save_dir)

            new_track = Track(
                user_id=user.id,
                artist_id=artist_instance.id,
                artistname=artistname,
                trackname=trackname or title,
                title=title,
                audio_filename=unique_filename,
                track_image_filename=track_image_filename,
                waveform_image_filename=waveform_filename,
                background_image_filename=background_image_filename,
                video_filename=None,
                genre=genre,
                description=description,
                type=track_type,
                is_deleted=False,
            )
            _apply_optional_playback_attrs(new_track, "audio", None)

        # ---- Local video upload ----
        elif video:
            filename = secure_filename(video.filename.strip())
            if not allowed_file(filename, VIDEO_EXTENSIONS):
                return _respond_error(username, "⚠️ Invalid video file format")

            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            video_path = os.path.join(save_dir, unique_filename)
            video.save(video_path)
            video_resolution = detect_video_resolution_from_file(video_path)

            extracted_audio_path = os.path.join(save_dir, f"{uuid.uuid4().hex}_extracted.wav")
            normalized_audio_path = os.path.join(save_dir, f"{uuid.uuid4().hex}_normalized.wav")
            try:
                _extract_audio_from_video(video_path, extracted_audio_path)
                _normalize_audio(extracted_audio_path, normalized_audio_path)
            except Exception as exc:
                logger.error("Video audio extraction failed: %s", exc)
                return _respond_error(username, "⚠️ Could not process the video audio track.")

            waveform_filename = f"{uuid.uuid4().hex}_waveform.png"
            waveform_path = os.path.join(save_dir, waveform_filename)
            if not _generate_waveform_image(normalized_audio_path, waveform_path):
                waveform_filename = "default_waveform.png"

            video_audio_filename = ""
            if playback_mode == "both":
                from utils.track_media_helpers import extract_audio_from_video_file

                candidate_mp3 = f"{uuid.uuid4().hex}_audio.mp3"
                candidate_mp3_path = os.path.join(save_dir, candidate_mp3)
                if extract_audio_from_video_file(video_path, candidate_mp3_path):
                    video_audio_filename = candidate_mp3

            try:
                mutagen_audio = MutagenFile(normalized_audio_path)
                duration_seconds = mutagen_audio.info.length if mutagen_audio and mutagen_audio.info else 0
            except Exception:
                duration_seconds = 0
            track_type = "mix" if (duration_seconds or 0) / 60 > 13 else "song"
            track_image_filename = _save_image_if_ok(files.get("track_image"), save_dir) or DEFAULT_TRACK_IMAGE
            background_image_filename = _save_image_if_ok(files.get("background_image"), save_dir)

            new_track = Track(
                user_id=user.id,
                artist_id=artist_instance.id,
                artistname=artistname,
                trackname=trackname or title,
                title=title,
                video_filename=unique_filename,
                track_image_filename=track_image_filename,
                background_image_filename=background_image_filename,
                waveform_image_filename=waveform_filename,
                genre=genre,
                description=description,
                type=track_type,
                audio_filename=video_audio_filename,
                is_deleted=False,
            )
            effective_video_mode = "both" if (playback_mode == "both" and video_audio_filename) else "video"
            _apply_optional_playback_attrs(new_track, effective_video_mode, video_resolution)

        if new_track is None:
            return _respond_error(username, "⚠️ No track was created.")

        # Transactional race-condition recheck immediately before committing public release.
        re_allowed, re_save_draft, re_status, re_decision = enforce_upload_publish_gate(
            db.session,
            user,
            want_draft=bool(save_as_draft),
            endpoint="upload_track_handler:pre_commit",
        )
        if not re_allowed:
            db.session.rollback()
            return _respond_error(
                username,
                re_decision.reason,
                re_status,
                error_code=re_decision.error_code,
                v12_eligibility=re_decision.to_dict(),
            )
        _apply_eligibility_visibility(new_track, eligibility, force_draft=bool(re_save_draft))
        db.session.add(new_track)
        if not safe_commit(db.session):
            db.session.rollback()
            return _respond_error(username, "⚠️ Failed to save track to database.", 500)

        try:
            committed_block = _finalize_upload_economics(user, new_track, user_tier, tier_rules)
        except Exception as exc:
            logger.exception("Upload economics failed for track %s: %s", new_track.id, exc)
            db.session.rollback()
            return _respond_error(username, "⚠️ Track saved but resource economics failed.", 500)

        try:
            from economics.entitlements import consume_upload_credit_if_needed

            consume_upload_credit_if_needed(user, track_id=new_track.id, session=db.session)
        except Exception as exc:
            logger.warning("Could not consume upload entitlement for track %s: %s", new_track.id, exc)

        _compute_track_length(new_track, save_dir)
        _record_upload_trust_block(user, new_track, eligibility)
        try:
            from musicchain.growth.hooks import handle_upload_growth
            handle_upload_growth(db.session, user, new_track)
        except Exception:
            logger.debug("Growth upload hook skipped", exc_info=True)
        notify_creator_watchers(user.id, new_track)
        _cleanup_temp_files(save_dir)
        ensure_user_status(user, force=True)

        promo = _queue_i3_promo(new_track)
        msg = _success_message(user_tier, tier_rules, committed_block)
        if promo:
            msg += " | 🎬 I3 promo pack is rendering into Studio Vault."
        if eligibility is not None and eligibility.draft_only:
            msg = (
                f"📝 Draft saved (Trust {eligibility.trust_score:.1f}/100 — "
                f"{eligibility.level_label}). Not listed publicly until Verified Creator (50+). "
                + msg
            )
        elif eligibility is not None:
            msg = f"✅ Public release allowed (Trust {eligibility.trust_score:.1f}/100). " + msg

        if request.is_json or is_xhr:
            payload = {"success": True, "message": msg, "track": _serialize_track(new_track), "promo": promo}
            if eligibility is not None:
                payload["eligibility"] = eligibility.to_dict()
            return jsonify(payload), 201

        flash(msg, "success")
        return redirect(url_for("library"))

    except IntegrityError as exc:
        logger.error("Upload integrity error: %s", exc)
        db.session.rollback()
        return _respond_error(username, "⚠️ Integrity error occurred while handling the upload.")
    except Exception as exc:
        logger.exception("Upload error: %s", exc)
        db.session.rollback()
        return _respond_error(username, f"⚠️ Unexpected error: {exc}")
