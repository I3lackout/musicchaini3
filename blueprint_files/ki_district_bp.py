from flask import Blueprint, jsonify, redirect, render_template, session, url_for, request, flash, current_app
from flask import abort, send_from_directory
from pathlib import Path
from flask_login import current_user, login_required
from flask_wtf.csrf import CSRFProtect
from datetime import datetime
import random
import logging

from sqlalchemy import func, desc
from extensions import db
from blockchain_models import Track
try:
    from utils.audio_intelligence import analyze_audio_file, analyze_track_model
except Exception:  # pragma: no cover - optional numpy/scipy DSP dependency
    analyze_audio_file = None
    analyze_track_model = None
try:
    from utils.audio_clipping import MOTION_STYLES, create_track_clip_package
except Exception:  # pragma: no cover
    MOTION_STYLES = {"auto": "Auto", "spectrum": "Spectrum"}
    create_track_clip_package = None
try:
    from utils.i3_canvas import STYLES, generate_track_canvas
except Exception:  # pragma: no cover - optional Pillow dependency
    STYLES = {}
    generate_track_canvas = None
try:
    from utils.i3_promo import list_promo_jobs, queue_upload_promo, read_promo_status, run_upload_promo
except Exception:  # pragma: no cover
    list_promo_jobs = queue_upload_promo = read_promo_status = run_upload_promo = None
try:
    from utils.track_media_helpers import generate_waveform_png_for_track, invalidate_track_blockchain_caches
except Exception:  # pragma: no cover
    generate_waveform_png_for_track = invalidate_track_blockchain_caches = None
from routes.helpers.guardian_guard import guardian_block_response

logger = logging.getLogger(__name__)

ki_district_bp = Blueprint("ki_district", __name__, url_prefix="/ki-musicchain-district")

try:
    from extensions import csrf
    csrf.exempt(ki_district_bp)
except Exception:
    pass

# Test route to verify blueprint is loading
@ki_district_bp.route("/test")
def test():
    return "KI District Blueprint is working!", 200


def _resolve_track_vault_mccc(t) -> float:
    """Resolve Vault / total McCC for a track, handling NULL DB columns gracefully."""
    if t is None:
        return 0.0

    stored = float(getattr(t, "stored_mccc", None) or 0.0)
    direct = float(getattr(t, "mccc", None) or 0.0)
    hybrid = float(getattr(t, "total_mccc", None) or 0.0)

    reward_mccc = 0.0
    try:
        from routes.tier.tier_functions import compute_track_reward_totals

        reward_summary = compute_track_reward_totals(t, session=db.session)
        reward_mccc = float((reward_summary.get("overall_positive") or {}).get("mccc", 0.0) or 0.0)
    except Exception:
        reward_mccc = 0.0

    MCCC_PER_SEC = 0.0000003521316 + 0.00000000361 + 0.00000000301
    playtime = float(
        getattr(t, "playtime", None)
        or getattr(t, "total_received_playtime", None)
        or getattr(t, "general_playtime", None)
        or 0.0
    )
    listenings = int(getattr(t, "listenings", None) or 0)
    if playtime <= 0.0 and listenings > 0:
        est_duration = float(getattr(t, "length", None) or 180.0)
        playtime = listenings * est_duration

    likes = int(getattr(t, "like_count", None) or 0)
    boosts = int(getattr(t, "boost_count", None) or 0)
    follows = int(getattr(t, "track_followers_count", None) or 0)
    downloads = int(getattr(t, "downloads_count", None) or 0)
    comments = int(getattr(t, "comment_count", None) or 0)

    computed_mccc = (
        playtime * MCCC_PER_SEC
        + likes * 0.000466
        + boosts * 0.000466
        + follows * 0.025
        + downloads * 0.231
        + comments * 0.000466
    )

    return round(max(stored, direct, hybrid, reward_mccc, computed_mccc), 6)


def _get_community_pulse():
    """Aggregate community listening preferences, genres, moods and top tracks."""
    try:
        # Top Genres by total listenings or track count
        top_genres_query = db.session.query(
            Track.genre,
            func.count(Track.id).label("track_count"),
            func.sum(func.coalesce(Track.listenings, 0)).label("total_listens")
        ).filter(
            Track.genre.isnot(None),
            Track.genre != "",
            Track.genre != "—",
            Track.genre != "Unclassified"
        ).group_by(Track.genre).order_by(desc("total_listens"), desc("track_count")).limit(6).all()

        top_genres = [
            {"genre": g[0], "tracks": g[1], "listens": int(g[2] or 0)}
            for g in top_genres_query
        ]

        # Top Moods
        top_moods_query = db.session.query(
            Track.mood_tag,
            func.count(Track.id).label("mood_count")
        ).filter(
            Track.mood_tag.isnot(None),
            Track.mood_tag != ""
        ).group_by(Track.mood_tag).order_by(desc("mood_count")).limit(6).all()

        top_moods = [
            {"mood": m[0], "count": m[1]}
            for m in top_moods_query
        ]

        # Highest valuable tracks (top listens / stored MCCC; exclude deleted tracks)
        valuable_tracks_query = Track.query.filter(
            (Track.is_deleted == False) | (Track.is_deleted.is_(None))  # noqa: E712
        ).order_by(
            func.coalesce(Track.listenings, 0).desc(),
            func.coalesce(Track.stored_mccc, Track.mccc, 0.0).desc()
        ).limit(5).all()

        highest_valuable_tracks = [
            {
                "id": t.id,
                "title": t.title or "Untitled",
                "artistname": getattr(t, "artistname", "Unknown Artist"),
                "genre": t.genre or "—",
                "bpm": t.bpm,
                "energy": t.energy,
                "mood_tag": t.mood_tag or "—",
                "listenings": getattr(t, "listenings", 0) or 0,
                "stored_mccc": _resolve_track_vault_mccc(t)
            }
            for t in valuable_tracks_query
        ]

        avg_bpm = db.session.query(func.avg(Track.bpm)).filter(Track.bpm.isnot(None), Track.bpm > 0).scalar()
        total_tracks = Track.query.count()
        analyzed_tracks = Track.query.filter(Track.bpm.isnot(None)).count()

        return {
            "top_genres": top_genres,
            "top_moods": top_moods,
            "highest_valuable_tracks": highest_valuable_tracks,
            "avg_bpm": int(round(avg_bpm)) if avg_bpm else 126,
            "total_tracks": total_tracks,
            "analyzed_tracks": analyzed_tracks
        }
    except Exception as e:
        logger.error(f"Error computing community pulse: {e}")
        return {
            "top_genres": [],
            "top_moods": [],
            "highest_valuable_tracks": [],
            "avg_bpm": 126,
            "total_tracks": 0,
            "analyzed_tracks": 0
        }


@ki_district_bp.route("/district-home/")
def district_home():
    """Main district home page - theater skeleton and creative intelligence hub"""
    title = "🎯 KI MusicChain District"
    user_status = session.get("user_status")
    
    # District rings structure
    rings_view = [
        {
            "key": "outer",
            "name": "Outer Ring", 
            "depth": 1,
            "description": "Public zone, basic discovery and KAI Guidance",
            "allowed": True,
            "url": url_for("ki_district.district_ring", ring_key="outer")
        },
        {
            "key": "member",
            "name": "Member Ring",
            "depth": 2, 
            "description": "Member-only recommendations and community pulse insights",
            "allowed": current_user.is_authenticated,
            "url": url_for("ki_district.district_ring", ring_key="member")
        },
        {
            "key": "theater",
            "name": "Hall of Fame Theater (AI-DJ)",
            "depth": 4,
            "description": "AI-DJ by DJ-I3LACKOUT: harmonic BPM sets & curated radio shows", 
            "allowed": current_user.is_authenticated,
            "url": url_for("ki_district.theater")
        }
    ]

    # Core Intelligence Modules (I3 Core)
    ai_modules = [
        {
            "id": "audio",
            "name": "I3 Audio & DJ-I3LACKOUT",
            "badge": "Active",
            "icon": "🎧",
            "desc": "Deterministic BPM detection, energy metrics, mood tagging & harmonic set mixing."
        },
        {
            "id": "motion",
            "name": "I3 Motion & Clipping",
            "badge": "Active",
            "icon": "🎬",
            "desc": "Automatic 15-30s highlight clipping and 9:16 vertical video rendering for Studio Vault."
        },
        {
            "id": "canvas",
            "name": "I3 Canvas",
            "badge": "Active",
            "icon": "🎨",
            "desc": "Visual artwork, cover generations and artist branding."
        },
        {
            "id": "guardian",
            "name": "I3 Guardian",
            "badge": "Security Layer",
            "icon": "🛡️",
            "desc": "Audio integrity, upload malware verification and bot defense."
        }
    ]

    community_pulse = _get_community_pulse()
    try:
        from economics.spotlight import list_public_spotlights

        spotlights = list_public_spotlights(limit=6)
    except Exception as exc:
        logger.warning("Spotlight strip unavailable: %s", exc)
        spotlights = []
    
    return render_template(
        "ki_district_home.html",
        title=title,
        user=current_user,
        user_status=user_status,
        rings=rings_view,
        ai_modules=ai_modules,
        community_pulse=community_pulse,
        spotlights=spotlights,
    )


@ki_district_bp.route("/ring/<ring_key>")
def district_ring(ring_key):
    """District ring pages"""
    if ring_key not in ["outer", "member"]:
        flash("Unknown district ring.", "warning")
        return redirect(url_for("ki_district.district_home"))
        
    ring_info = {
        "outer": {"name": "Outer Ring", "description": "Public zone and basic discovery"},
        "member": {"name": "Member Ring", "description": "Member-only recommendations and insights"}
    }
    
    title = f"District — {ring_info[ring_key]['name']}"
    user_status = session.get("user_status")
    
    return render_template(
        "ki_district_ring.html",
        title=title,
        user=current_user,
        user_status=user_status,
        ring={"key": ring_key, "name": ring_info[ring_key]['name'], "description": ring_info[ring_key]['description']}
    )


@ki_district_bp.route("/theater", methods=["GET", "POST"])
@login_required
def theater():
    """Hall of Fame Theater — Curated by AI-DJ DJ-I3LACKOUT with Harmonic BPM Progression"""
    title = "🎭 Hall of Fame Theater"
    user_status = session.get("user_status")
    
    # Get theater controls from UI
    mode = request.values.get("mode", "dj_set")
    genre = request.values.get("genre") or None
    mood = request.values.get("mood") or None
    limit = request.values.get("limit", "12")
    try:
        limit_i = max(3, min(30, int(limit)))
    except ValueError:
        limit_i = 12
    
    # Curate harmonic queue via musicchain.ai.kai_context_engine
    from musicchain.ai.kai_context_engine import build_harmonic_dj_queue

    dj_result = build_harmonic_dj_queue(
        db.session,
        mode=mode,
        genre=genre,
        mood=mood,
        limit=limit_i,
    )
    tracks = dj_result["tracks_objects"]

    # Generate DJ-I3LACKOUT dynamic show notes with harmonic flow score
    show_notes_lines = [
        dj_result["show_notes"],
        "",
        "⚡ Tracklist & Set Progression:",
    ]
    for idx, t in enumerate(tracks, start=1):
        artist = getattr(t, "artistname", "Unknown Artist")
        track_title = getattr(t, "title", "Untitled")
        t_genre = getattr(t, "genre", "—")
        bpm_str = f"{t.bpm} BPM" if getattr(t, "bpm", None) else "— BPM"
        energy_str = f"⚡ {t.energy}% Energy" if getattr(t, "energy", None) else ""
        mood_str = f"[{t.mood_tag}]" if getattr(t, "mood_tag", None) else ""
        show_notes_lines.append(f"{idx:02d}. {artist} — {track_title} ({bpm_str} | {t_genre} {energy_str} {mood_str})")

    if len(tracks) >= 2:
        bpm1 = getattr(tracks[0], "bpm", None) or 124
        bpm_last = getattr(tracks[-1], "bpm", None) or 128
        show_notes_lines.append("")
        show_notes_lines.append("🔥 DJ-I3LACKOUT Mix Notes:")
        show_notes_lines.append(f"• Set Curve: Opening at {bpm1} BPM → closing at {bpm_last} BPM ({dj_result['bpm_range']}).")
        show_notes_lines.append(f"• Harmonic Flow Score: {dj_result['avg_flow_score']}/100 across {len(tracks)} curated transitions.")

    show_notes = {"text": "\n".join(show_notes_lines)}

    # Prepare tracks data for player
    tracks_data = []
    for t in tracks:
        tracks_data.append({
            "id": t.id,
            "title": t.title,
            "artistname": getattr(t, "artistname", "Unknown Artist"),
            "genre": getattr(t, "genre", "Unknown"),
            "bpm": getattr(t, "bpm", None),
            "energy": getattr(t, "energy", None),
            "mood_tag": getattr(t, "mood_tag", None),
            "uploaded_at": t.uploaded_at,
            "audio_filename": t.audio_filename,
            "track_image_filename": t.track_image_filename,
            "listenings": getattr(t, "listenings", 0)
        })
    
    return render_template(
        "ki_district_theater.html",
        title=title,
        user=current_user,
        user_status=user_status,
        mode=mode,
        genre=genre,
        mood=mood,
        limit=limit_i,
        tracks_data=tracks_data,
        show_notes=show_notes
    )


# --- Community Pulse & Audio Intelligence API Endpoints ---
@ki_district_bp.route("/api/district-pulse", methods=["GET"])
def api_district_pulse():
    """Return real-time community listening pulse, top genres, moods and top tracks."""
    pulse = _get_community_pulse()
    return jsonify({"success": True, "pulse": pulse})


@ki_district_bp.route("/api/track-feedback", methods=["POST"])
@login_required
def api_track_feedback():
    """
    Receive community preference feedback from player or K-DJ Next Up Overlay:
    Payload: { track_id, bpm, energy, mood_tag, genre }
    """
    blocked = guardian_block_response(current_user.id, "social", label="Track feedback")
    if blocked is not None:
        return blocked
    try:
        data = request.get_json(silent=True) or request.form.to_dict()
        if not data:
            return jsonify({"error": "No feedback payload provided"}), 400

        track_id = data.get("track_id")
        if not track_id:
            return jsonify({"error": "track_id is required"}), 400

        track = Track.query.get(track_id)
        if not track:
            return jsonify({"error": "Track not found"}), 404

        if not _owns_track(track):
            return jsonify({"error": "Only the track owner can update track metadata."}), 403

        # Update metadata if not already filled or requested
        if data.get("bpm"):
            try:
                track.bpm = int(data["bpm"])
            except (ValueError, TypeError):
                pass

        if data.get("energy"):
            try:
                track.energy = int(data["energy"])
            except (ValueError, TypeError):
                pass

        if data.get("mood_tag") and str(data["mood_tag"]).strip() not in ["", "any"]:
            track.mood_tag = str(data["mood_tag"]).strip()

        if data.get("genre") and str(data["genre"]).strip() not in ["", "All"]:
            track.genre = str(data["genre"]).strip()

        db.session.commit()
        return jsonify({
            "success": True,
            "track_id": track.id,
            "bpm": track.bpm,
            "energy": track.energy,
            "mood_tag": track.mood_tag,
            "genre": track.genre
        })
    except Exception as e:
        db.session.rollback()
        logger.exception("Error saving track feedback: %s", e)
        return jsonify({"error": str(e)}), 500


@ki_district_bp.route("/api/analyze-track/<int:track_id>", methods=["POST"])
@login_required
def api_analyze_track(track_id):
    """Trigger deterministic I3 Audio analysis on a track."""
    blocked = guardian_block_response(current_user.id, "upload", label="Studio audio analysis")
    if blocked is not None:
        return blocked
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404
    if not _owns_track(track):
        return jsonify({"error": "Only the track owner can analyze this track."}), 403

    upload_folder = current_app.config.get("UPLOAD_FOLDER")
    results = analyze_track_model(track, upload_folder=upload_folder, commit=True)
    if results.get("error"):
        return jsonify({"success": False, "error": results["error"]}), 400

    spotlight = {}
    try:
        from economics.spotlight import consider_auto_spotlight

        spotlight = consider_auto_spotlight(track)
    except Exception as exc:
        logger.warning("Spotlight scoring skipped for track %s: %s", track.id, exc)

    return jsonify({
        "success": True,
        "track_id": track.id,
        "bpm": track.bpm,
        "energy": track.energy,
        "mood_tag": track.mood_tag,
        "spectral_centroid": results.get("spectral_centroid"),
        "spotlight": {
            "placed": bool(spotlight.get("placed")),
            "score": spotlight.get("score"),
            "reason": spotlight.get("reason"),
        },
    })


@ki_district_bp.route("/api/generate-clip/<int:track_id>", methods=["POST"])
@login_required
def api_generate_clip(track_id):
    """Generate 15s or 30s audio & vertical 9:16 video reel highlight clip into Studio Vault."""
    blocked = guardian_block_response(current_user.id, "upload", label="Studio clip generation")
    if blocked is not None:
        return blocked
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404
    if not _owns_track(track):
        return jsonify({"error": "Only the track owner can generate clips for this track."}), 403

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    duration = float(data.get("duration", 15.0))
    if duration not in [15.0, 30.0, 60.0]:
        duration = 15.0

    generate_video = bool(data.get("generate_video", True))
    style = data.get("style", "auto")
    if not isinstance(style, str) or style not in MOTION_STYLES:
        return jsonify({"error": "Unknown Motion look."}), 400
    upload_folder = current_app.config.get("UPLOAD_FOLDER")
    from utils.i3_promo import acquire_job_lock

    lock = acquire_job_lock(track_id)
    if lock is None:
        return jsonify({
            "success": False,
            "status": "running",
            "error": "A clip or promo job is already rendering for this track. Please wait a moment.",
        }), 409

    with lock:
        package = create_track_clip_package(
            track,
            duration=duration,
            generate_video=generate_video,
            upload_folder=upload_folder,
            style=style,
        )
    if package.get("error"):
        return jsonify({"success": False, "error": package["error"]}), 400

    package["clip"] = dict(package)
    return jsonify(package)


def _owner_tracks(limit: int = 24):
    query = Track.query.filter_by(user_id=current_user.id)
    if hasattr(Track, "is_deleted"):
        query = query.filter(Track.is_deleted == False)  # noqa: E712
    return query.order_by(Track.uploaded_at.desc()).limit(limit).all()


def _owns_track(track) -> bool:
    if not current_user.is_authenticated or track is None:
        return False
    return int(getattr(track, "user_id", 0) or 0) == int(current_user.id)


@ki_district_bp.route("/motion")
@login_required
def motion_studio():
    """I3 Motion studio — highlight clips and 9:16 reels for the signed-in library."""
    tracks = _owner_tracks()
    video_dir = Path(current_app.instance_path) / "i3_track_videos"
    return render_template(
        "ki_district_motion.html",
        title="I3 Motion & Clipping",
        user=current_user,
        tracks=tracks,
        full_video_ids={track.id for track in tracks if (video_dir / f"track_{track.id}.mp4").is_file()},
        motion_styles=MOTION_STYLES,
    )


@ki_district_bp.route("/canvas")
@login_required
def canvas_studio():
    """I3 Canvas studio — deterministic covers, brand plates, and story frames."""
    return render_template(
        "ki_district_canvas.html",
        title="I3 Canvas",
        user=current_user,
        tracks=_owner_tracks(),
        styles=list(STYLES),
    )


@ki_district_bp.route("/api/generate-canvas/<int:track_id>", methods=["POST"])
@login_required
def api_generate_canvas(track_id):
    """Paint a Canvas frame. Applying it as the live cover is owner-only."""
    blocked = guardian_block_response(current_user.id, "upload", label="Studio canvas generation")
    if blocked is not None:
        return blocked
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404
    if not _owns_track(track):
        return jsonify({"error": "Only the uploader can generate or apply a canvas for this track."}), 403

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    style = str(data.get("style") or "release").strip().lower()
    if style not in STYLES:
        style = "release"
    apply_cover = str(data.get("apply", "")).lower() in {"1", "true", "yes", "on"}

    try:
        result = generate_track_canvas(
            track,
            style=style,
            upload_folder=current_app.config.get("UPLOAD_FOLDER"),
            apply_cover=apply_cover,
        )
        if apply_cover:
            db.session.commit()
        return jsonify(result)
    except Exception as exc:
        db.session.rollback()
        logger.exception("I3 Canvas failed for track %s", track_id)
        return jsonify({"success": False, "error": str(exc)}), 500


@ki_district_bp.route("/api/promo-status/<int:track_id>", methods=["GET"])
@login_required
def api_promo_status(track_id):
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404
    if not _owns_track(track):
        return jsonify({"error": "Only the uploader can read this promo pack."}), 403
    return jsonify(read_promo_status(track_id))


@ki_district_bp.route("/motion/video/<int:track_id>", methods=["GET"])
@login_required
def track_video(track_id):
    track = db.session.get(Track, track_id)
    if not _owns_track(track) or getattr(track, "is_deleted", False):
        abort(404)
    response = send_from_directory(
        Path(current_app.instance_path) / "i3_track_videos",
        f"track_{track_id}.mp4",
        mimetype="video/mp4",
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


@ki_district_bp.route("/api/promo-jobs", methods=["GET"])
@login_required
def api_promo_jobs():
    """List persisted promo-pipeline jobs for the authenticated creator's tracks."""
    owned_ids = [int(t.id) for t in _owner_tracks(limit=200)]
    jobs = list_promo_jobs(track_ids=owned_ids, limit=50)
    return jsonify({"success": True, "jobs": jobs})


@ki_district_bp.route("/api/promo-pack/<int:track_id>", methods=["POST"])
@login_required
def api_promo_pack(track_id):
    """Queue analysis, canvas, and a 15s reel for a track the caller uploaded."""
    blocked = guardian_block_response(current_user.id, "upload", label="Studio promo pack")
    if blocked is not None:
        return blocked
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404
    if not _owns_track(track):
        return jsonify({"error": "Only the uploader can build a promo pack for this track."}), 403

    data = request.get_json(silent=True) or {}
    style = data.get("style", "auto")
    if not isinstance(style, str) or style not in MOTION_STYLES:
        return jsonify({"error": "Unknown Motion look."}), 400
    upload_folder = current_app.config.get("UPLOAD_FOLDER")
    # Always enqueue asynchronously to avoid blocking HTTP worker threads with FFmpeg renders.
    queued = queue_upload_promo(
        track_id,
        upload_folder,
        current_app._get_current_object(),
        style=style,
        user_id=int(current_user.id),
    )
    return jsonify({"success": True, "promo": queued}), 202


@ki_district_bp.route("/api/generate-waveform/<int:track_id>", methods=["POST"])
@login_required
def api_generate_waveform(track_id):
    """Generate a fresh waveform PNG for an owned track (audio, video, or both)."""
    blocked = guardian_block_response(current_user.id, "upload", label="Studio waveform generation")
    if blocked is not None:
        return blocked
    track = db.session.get(Track, track_id)
    if not track or getattr(track, "is_deleted", False):
        return jsonify({"success": False, "error": "Track not found"}), 404
    if not _owns_track(track):
        return jsonify({"success": False, "error": "Only the uploader can generate a waveform for this track."}), 403

    upload_folder = current_app.config.get("UPLOAD_FOLDER")
    if not upload_folder:
        return jsonify({"success": False, "error": "Upload folder is not configured."}), 500

    ok, new_filename, err = generate_waveform_png_for_track(track, upload_folder)
    if not ok or not new_filename:
        return jsonify({"success": False, "error": err or "Waveform generation failed."}), 422

    try:
        track.waveform_image_filename = new_filename
        db.session.commit()
        invalidate_track_blockchain_caches()
    except Exception as exc:
        db.session.rollback()
        logger.exception("Failed to save generated waveform for track %s", track_id)
        return jsonify({"success": False, "error": str(exc)}), 500

    return jsonify(
        {
            "success": True,
            "track_id": track.id,
            "waveform_image_filename": new_filename,
            "waveform_image_url": url_for("static", filename=f"uploads/{new_filename}"),
        }
    )




@ki_district_bp.route("/district-home")
@login_required
def legacy_district_home_redirect():
    return redirect(url_for("ki_district.district_home"))


# --- KAI - Knowledgeable AI Guide ---
def _get_user_membership_level() -> int:
    """Get user membership level"""
    if not current_user.is_authenticated:
        return 0
    # Simplified - adjust to your actual membership logic
    return 1  # Default authenticated user level


def _kai_generate_response(message: str, user_level: int) -> str:
    """
    Generate KAI responses based on user input and context.
    Rule-based system for Outer Ring guide.
    """
    message_lower = message.lower().strip()
    
    # Greeting responses
    if any(word in message_lower for word in ['hello', 'hi', 'hey', 'greetings']):
        return f"Hello there! I'm KAI, your guide to KI MusicChain District. I can see you're at membership level {user_level}. How can I help you explore the district today?"
    
    # Account creation questions
    if any(word in message_lower for word in ['create account', 'sign up', 'register', 'how to create', 'new account']):
        return """Creating an account on MusicChain is easy and free! Here's how:

📝 **Sign Up Steps:**
1. Click on "Sign Up" or "Register" button
2. Choose your username and secure password
3. Verify your email address
4. You're ready to explore the Outer Ring!

🎁 **What you get immediately:**
- Access to the Outer Ring (where you are now)
- Discover new music and artists
- Basic features and navigation

Ready to start your MusicChain journey?"""
    
    # Free account questions
    if any(word in message_lower for word in ['free', 'cost', 'price', 'how much', 'is it free']):
        return """Yes! MusicChain is **FREE to join**! 🎉

💰 **What's Free:**
- Account creation
- Outer Ring access
- Music discovery
- Basic features

💎 **Premium Features:**
- Member Ring (upgraded membership)
- Hall of Fame Theater access
- Advanced recommendations
- Special programming

You can start exploring right away at no cost. Upgrade anytime for premium features!"""
    
    # Security questions (moved up before theater)
    if any(word in message_lower for word in ['security', 'safe', 'secure', 'privacy', 'how safe']):
        return """MusicChain takes security very seriously! Here's how we protect you:

🔒 **Security Features:**
- **Blockchain Technology**: Your data and transactions are cryptographically secured
- **Encrypted Connections**: All data transfers use HTTPS encryption
- **Secure Authentication**: Password protection and session management
- **Regular Security Updates**: We continuously improve our security measures

🛡️ **Your Privacy:**
- Your personal information is protected
- Blockchain transactions are transparent but pseudonymous
- We follow industry best practices for data protection

Your music and data are in safe hands with MusicChain!"""
    
    # Earning money questions
    if any(word in message_lower for word in ['earn money', 'make money', 'how to earn', 'monetize', 'income']):
        return """Great question! Here's how you can earn on MusicChain:

💰 **Ways to Earn:**
- **Create & Upload Music**: Mint tracks as NFTs and earn from every play
- **Get Plays & Likes**: Earn McCC tokens when users interact with your music
- **Collect Royalties**: Smart contracts ensure creators get 100% of royalties
- **Trade Resources**: Buy/sell McCC, FUEL, and GAS on exchanges
- **Participate**: Earn through interactions and community engagement

🎵 **For Artists:**
- Keep 100% ownership of your music
- Earn McCC from every interaction
- Build your fanbase and monetize directly

Start creating and earning today!"""
    
    # iThree Resources questions
    if any(word in message_lower for word in ['resources', 'mccc', 'fuel', 'gas', 'ithree resources']):
        return """MusicChain has three main resources you can manage:

🪙 **McCC (MusicChain-Coin):**
- Primary currency for music transactions
- Earned from plays, likes, and boosts
- Can be traded for ITC or external crypto
- Used for premium features

⛽ **FUEL (Active Action-Points):**
- Used for active interactions (playing, liking, boosting)
- Consumed when you take actions
- Regenerates over time
- Can be collected and stacked

🛢️ **GAS (Passive Action-Points):**
- Used for passive operations
- Slowly burns during background processes
- Can be saved or let it burn naturally
- Affects your interaction limits

🔄 **Trading & Management:**
- Collect resources through activity
- Stack them for later use
- Trade on internal and external exchanges
- Convert McCC to ITC for better contracts

Each resource plays a unique role in MusicChain ecosystem!"""
    
    # Interaction Points (IA) questions
    if any(word in message_lower for word in ['interaction', 'ia', 'aia', 'sia', 'pia', 'tia', 'interaction points']):
        return """MusicChain has 4 types of Interaction Points (IAs):

⚡ **AIA (Advertising-Interactions):**
- Advertising engagement and interactions
- Ad campaign participation
- Promotional content interactions
- Marketing-related activities

🔥 **SIA (Live Session-Interactions):**
- Live session participation
- Real-time engagement
- Interactive live performances
- Session-based interactions

💥 **PIA (Profile-Interactions):**
- User profile interactions
- Following, messaging, profile visits
- Social engagement between users
- Community building activities

🚀 **TIA (Track-Interactions):**
- Track-based interactions
- Playing, liking, boosting tracks
- Commenting and sharing music
- Artist-fan connections

Each interaction type earns different rewards and contributes to your overall activity level!"""
    
    # Exchange questions
    if any(word in message_lower for word in ['exchange', 'trade', 'swap', 'itc', 'convert']):
        return """MusicChain offers flexible exchange options:

🔄 **Internal Exchanges:**
- **McCC → ITC**: Convert MusicChain-Coin to iThreeCoin for better contracts
- **ITC → McCC**: Trade ITC back for McCC when needed
- **Resource Trading**: Exchange FUEL/GAS for other resources

💱 **External Exchanges:**
- **ITC to External Crypto**: Trade ITC for Bitcoin, Ethereum, etc.
- **MoneySwap Integration**: Connect with external exchanges
- **Fiat Options**: Convert to traditional currencies

📈 **Benefits of ITC:**
- Better contract terms
- Enhanced platform features
- Premium membership benefits
- Lower transaction fees

Exchange through your dashboard or authorized trading partners!"""
    
    # Offchain questions
    if any(word in message_lower for word in ['offchain', 'off-chain', 'offchain operations', 'off chain']):
        return """⚡ **Off-Chain Operations on MusicChain:**

Off-chain operations allow ultra-fast, zero-gas interactions while preserving full cryptographic integrity:

💨 **Instant Playtime & Streaming Tracking:**
- High-frequency playback increments are buffered off-chain in real-time.
- Consolidates hundreds of microseconds into verifiable summary blocks.

🛡️ **State Channels & Deferred Commits:**
- Frequent interactions (likes, micro-rewards, listening pings) run with zero latency.
- Periodically batched and settled directly to the I3lockchain when thresholds are reached.

🔗 **Bridge to On-Chain:**
- Keeps user experiences instantaneous without network congestion or unnecessary gas fees!"""

    # IX3 bridge questions
    if any(word in message_lower for word in ['ix3 bridge', 'ix3 tunnel', 'bridge', 'ix3']):
        return """🌉 **The IX3 Smart Contract Tunnel & Bridge:**

The IX3 bridge connects MusicChain's native economy to external ecosystems and on-chain networks:

🚀 **Cross-Chain Liquidity & Settlement:**
- Safely bridges assets, McCC, and ITC tokens across chain boundaries.
- Uses cryptographic chunk audits and multi-node consensus.

🔒 **Smart Contract Tunneling:**
- Fast, automated asset swaps with verifiable proof-of-work/stake guarantees.
- Explore the bridge live via the [ix3 Smart Contract Tunnel](/ix3_sc_tunnel/) or [On-Chain Treasury](/on_chain/)!"""
    
    # I3lockchain questions
    if any(word in message_lower for word in ['i3lockchain', 'blockchain', 'block', 'genesis', 'pentablock', 'itc block']):
        return """The I3lockchain is MusicChain's innovative 5-layer blockchain system! Here's how it works:

🧱 **Genesis Block:**
- The very first block that started the entire chain
- Contains initial system setup and first transactions
- Foundation for all subsequent blocks

🌐 **Genesis PentaBlock:**
- First block in 5-layer PentaBlock system
- Initiates multi-layer architecture
- Handles complex multi-operation processing

🎯 **Block Types in I3lockchain:**

🎧 **Listenings Blocks:**
- Record track plays and listening sessions
- Generate rewards for artists and listeners
- Track music consumption patterns

🔁 **Interaction Blocks:**
- Handle user interactions (likes, follows, comments)
- Process AIA, SIA, PIA, and TIA interactions
- Generate McCC and activity rewards

🎼 **Generation Blocks:**
- Create new resources (McCC, FUEL, GAS)
- Handle staking and generation rewards
- Maintain ecosystem balance

🎼 **Daily Blocks:**
- Process daily rewards and statistics
- Handle recurring system operations
- Calculate daily activity bonuses

♻️ **Trade Blocks:**
- Process resource trades and exchanges
- Handle McCC ↔ ITC conversions
- Manage marketplace transactions

🛍️ **Shop Blocks:**
- Process shop purchases and transactions
- Handle premium feature acquisitions
- Manage commercial activities

🎥 **Live Session Blocks:**
- Record live session interactions
- Process SIA (Live Session Interactions)
- Handle real-time engagement data

🟥 **ITC Sub-Blocks:**
- Handle iThreeCoin transactions
- Process premium currency operations
- Manage ITC minting and transfers

🟪 **Main ITC Blocks:**
- Primary ITC transaction blocks
- Handle large-scale ITC operations
- Maintain ITC ledger integrity

🔍 **How to Explore:**
- Visit the I3lockchain view page to see all blocks
- Use search filters to find specific block types
- Each block shows transactions, timestamps, and hashes
- Blocks are cryptographically linked for security

The I3lockchain ensures transparency, security, and fair reward distribution across the entire MusicChain ecosystem!"""
    
    # Resource Generation questions
    if any(word in message_lower for word in ['generate', 'generation', 'how generated', 'pentablockchain']):
        return """MusicChain uses the innovative Pentablockchain system with 5 generation methods:

🏗️ **The Pentablockchain:**
1. **Play-Based Generation**: Earn from track plays
2. **Interaction Mining**: Generate through user interactions
3. **Creation Rewards**: Earn from uploading content
4. **Staking Yields**: Generate by holding resources
5. **Community Contributions**: Earn from platform participation

🔄 **How Resources Are Generated:**
- **McCC**: Generated through music interactions and plays
- **FUEL**: Active points from engagement
- **GAS**: Passive points from system operations
- **ITC**: Premium coin from conversions and staking

⛓️ **I3lockchain Technology:**
- 5-layer blockchain architecture
- Each layer handles different operations
- Optimized for music streaming
- Ensures fair distribution
- Maintains network security

Every action you take contributes to ecosystem and generates rewards!"""
    
    # Ring information
    if any(word in message_lower for word in ['rings', 'ring', 'levels', 'kugel']):
        return """Great question! The KI MusicChain District has 3 main rings:
        
🔵 **Outer Ring** (Level 1): Where you are now - Public discovery and basic features
🟡 **Member Ring** (Level 2): Member-only recommendations and insights  
🔴 **Hall of Fame Theater** (Level 4): Curated showcases and special programming

Each deeper ring requires higher membership levels. Would you like to know more about any specific ring?"""
    
    # Access questions
    if any(word in message_lower for word in ['access', 'how do i get', 'upgrade', 'membership']):
        if user_level >= 2:
            return f"You already have good access at level {user_level}! The Theater is available to you. For even more features, consider upgrading your membership."
        else:
            return "To access deeper rings like the Member Ring and Theater, you'll need to upgrade your membership. Check your account settings for upgrade options!"
    
    # Theater questions (moved to end)
    if any(word in message_lower for word in ['theater', 'dj', 'radio', 'music']):
        if user_level >= 2:
            return "The Hall of Fame Theater is amazing! It features AI-curated radio shows, dynamic track mixing, and special programming. You have access - would you like me to take you there?"
        else:
            return f"The Hall of Fame Theater is our premium AI DJ experience! It requires higher membership levels. You're currently at level {user_level}, so you'd need to upgrade to access this incredible music experience."
    
    # MusicChain questions
    if any(word in message_lower for word in ['musicchain', 'blockchain', 'tracks', 'music']):
        return "MusicChain is a revolutionary music platform built on blockchain technology! Tracks are minted as unique digital assets, artists get fair compensation, and fans can truly own and support the music they love."
    
    # Membership benefits questions
    if any(word in message_lower for word in ['membership benefits', 'benefits', 'higher level', 'premium benefits', 'what benefits', 'membership tiers']):
        return f"""Great question! Here are the membership benefits at different levels:

🏆 **Current Level {user_level} Benefits:**
- Outer Ring access
- Basic music discovery
- KAI chat assistance
- Profile creation
- Track listening

🎯 **Level 2+ Benefits:**
- Member Ring access
- Advanced recommendations
- Personalized insights
- Enhanced analytics
- Priority support

🎭 **Level 4+ Benefits:**
- Hall of Fame Theater access
- AI DJ experiences
- Curated programming
- Special events
- Premium content

💎 **Higher Level Benefits:**
- Lower transaction fees
- Better resource generation rates
- Exclusive features
- Advanced trading options
- Premium marketplace access

Ready to upgrade? Check your account settings for membership options!"""
    
    # Page library/navigation questions
    if any(word in message_lower for word in ['pages', 'library', 'sitemap', 'what pages', 'find page', 'go to', 'navigate', 'link to', 'navigate to another page', 'navigation', 'help navigate']):
        return """I can help you navigate to any page on MusicChain! Here's our complete page library:

🏠 **Main Pages:**
- **Frontpage**: Main landing page
- **Index**: Music discovery and streaming
- **Library**: Your personal music library
- **Live**: Live sessions and performances

🎵 **Music Features:**
- **Stream**: Music streaming interface
- **Feed**: Community feed and updates
- **Trading Market**: Music trading marketplace
- **Track Blockchain**: Blockchain explorer

👤 **User Pages:**
- **Profile**: Your personal profile page
- **Analytics**: Your music analytics
- **Notifications**: Your notifications
- **Wallet**: Your wallet management

💰 **Economy:**
- **Cash**: Cash management
- **Shop**: Music shop and marketplace
- **Membership**: Membership tiers and benefits

🎭 **KI District:**
- **KI District Home**: KAI guide and district hub
- **Theater**: AI DJ and radio shows

📊 **Insights & Analytics:**
- **Insights**: Platform insights and statistics
- **Insights Diary**: Personal insights diary
- **Dashboard**: Admin dashboard overview

🔗 **Blockchain & Tech:**
- **I3lockchain View**: Full blockchain explorer
- **On-Chain**: On-chain operations
- **MusicChain**: MusicChain information

🎮 **Interactive:**
- **Effectificienty**: Productivity tools
- **More**: Additional features and tools

🌐 **Community:**
- **Discord**: Join our Discord community
- **Advertising**: Advertising and discovery

Just tell me which page you'd like to visit, and I can provide the direct link! For example: "take me to the shop" or "I want to see the blockchain"."""
    
    # Specific page navigation requests
    if any(word in message_lower for word in ['take me to', 'go to', 'navigate to', 'show me', 'open']):
        # Main pages
        if any(word in message_lower for word in ['frontpage', 'home', 'main']):
            return f"Here's the link to Frontpage: {url_for('frontpage')} - This is our main landing page with an overview of MusicChain!"
        
        if any(word in message_lower for word in ['index', 'music', 'discover', 'streaming']):
            return f"Here's the link to Index page: {url_for('index')} - Discover and stream amazing music on MusicChain!"
        
        if any(word in message_lower for word in ['library', 'my music', 'collection']):
            return f"Here's the link to your Library: {url_for('library')} - Access your personal music collection and favorites!"
        
        if any(word in message_lower for word in ['live', 'session', 'live session']):
            return f"Here's the link to Live Sessions: {url_for('live_session')} - Join live music sessions and performances!"
        
        # Economy pages
        if any(word in message_lower for word in ['shop', 'buy', 'purchase', 'store']):
            return f"Here's the link to Shop: {url_for('shop')} - Browse and purchase music, features, and more!"
        
        if any(word in message_lower for word in ['cash', 'money', 'balance']):
            return f"Here's the link to Cash management: {url_for('cash')} - Manage your cash balance and transactions!"
        
        if any(word in message_lower for word in ['wallet', 'funds']):
            return f"Here's the link to your Wallet: {url_for('wallet')} - Manage your wallet and cryptocurrency!"
        
        if any(word in message_lower for word in ['membership', 'upgrade', 'tier']):
            return f"Here's the link to Membership: {url_for('membership')} - Explore membership tiers and upgrade your account!"
        
        # Blockchain pages
        if any(word in message_lower for word in ['blockchain', 'block', 'chain', 'explorer']):
            return f"Here's the link to Blockchain Explorer: {url_for('track_blockchain')} - Explore MusicChain blockchain and view transactions!"
        
        if any(word in message_lower for word in ['on chain', 'onchain']):
            return f"Here's the link to On-Chain operations: {url_for('on_chain_bp.on_chain')} - Access on-chain features and operations!"
        
        # Community pages
        if any(word in message_lower for word in ['discord', 'chat', 'community']):
            return f"Here's the link to our Discord: {url_for('discord')} - Join our Discord community and connect with other music lovers!"
        
        if any(word in message_lower for word in ['feed', 'social', 'updates']):
            return f"Here's the link to Feed: {url_for('feed')} - See the latest updates and community activity!"
        
        # Trading
        if any(word in message_lower for word in ['trading', 'market', 'trade', 'exchange']):
            return f"Here's the link to Trading Market: {url_for('trading_market')} - Trade music and resources in our marketplace!"
        
        # Analytics
        if any(word in message_lower for word in ['analytics', 'stats', 'statistics', 'insights']):
            return f"Here's the link to Insights: {url_for('insights')} - View platform insights and detailed statistics!"
        
        # KI District
        if any(word in message_lower for word in ['ki district', 'district', 'kai']):
            return f"Here's the link to KI District: {url_for('ki_district.district_home')} - Visit KI District and chat with me, KAI!"
        
        # Theater
        if any(word in message_lower for word in ['theater', 'dj', 'radio']):
            if user_level >= 2:
                return f"Here's the link to Theater: {url_for('ki_district.theater')} - Enjoy AI DJ and radio shows!"
            else:
                return f"The Theater requires membership level 2 or higher. You're currently at level {user_level}. Upgrade your membership to access the AI DJ experience: {url_for('membership')}"
    
    # Help/what can you do
    if any(word in message_lower for word in ['help', 'what can you do', 'features']):
        return """I can help you with:
🔍 Explaining district rings and features
🔑 Understanding access requirements  
🎭 Telling you about Theater and AI DJ
🎵 Answering questions about MusicChain
📊 Explaining membership benefits
👤 Account creation and sign-up help
🔒 Security and privacy information
💰 Earning money and monetization
🪙 Resources (McCC, FUEL, GAS) explained
⚡ Interaction Points (IA) details
💱 Trading and exchange information
🏗️ Resource generation and blockchain
🧱 I3lockchain and block types explained
🗺️ Page navigation and site links
🚀 Guiding you to any page on MusicChain

What would you like to know more about?"""
    
    # Default responses
    responses = [
        "That's interesting! While I focus on helping you navigate the KI MusicChain District, I'm always learning. Is there something specific about rings, resources, or features you'd like to explore?",
        "I appreciate your question! My main purpose is to guide you through the district's features, resources, and earning opportunities. Would you like to know more about accessing different areas or how to earn on MusicChain?",
        f"Thanks for chatting! I'm here to help you make the most of your level {user_level} access. What aspect of MusicChain interests you most - district features, earning opportunities, or resource management?"
    ]
    
    return random.choice(responses)


@ki_district_bp.route("/api/track-coach/<int:track_id>", methods=["GET"])
@login_required
def api_track_coach(track_id: int):
    """Phase 3: Read-only Creator AI Track Readiness & Chain Coach API (owner/admin gated)."""
    from musicchain.ai.kai_context_engine import build_creator_track_coach

    track = db.session.get(Track, int(track_id))
    if track is None:
        return jsonify({"ok": False, "error": "Track not found."}), 404
    is_owner = track.user_id is not None and int(track.user_id) == int(current_user.id)
    is_admin = bool(getattr(current_user, "is_admin", False))
    if not is_owner and not is_admin:
        return jsonify({"ok": False, "error": "Only the track owner or an admin can run AI Track Coach."}), 403

    report = build_creator_track_coach(db.session, track, current_user)
    return jsonify(report), int(report.get("status_code", 200))


@ki_district_bp.route("/api/dj-queue", methods=["GET"])
@login_required
def api_dj_queue():
    """Phase 4: DJ-I3LACKOUT Harmonic Queue & Mini Media Player playlist JSON API."""
    from musicchain.ai.kai_context_engine import build_harmonic_dj_queue

    mode = (request.args.get("mode") or "dj_set").strip()
    genre = (request.args.get("genre") or "").strip() or None
    mood = (request.args.get("mood") or "").strip() or None
    target_bpm_raw = request.args.get("target_bpm")
    target_bpm = None
    if target_bpm_raw:
        try:
            target_bpm = max(60, min(210, int(target_bpm_raw)))
        except (TypeError, ValueError):
            target_bpm = None
    try:
        limit_i = max(3, min(30, int(request.args.get("limit", "12"))))
    except (TypeError, ValueError):
        limit_i = 12

    res = build_harmonic_dj_queue(
        db.session,
        mode=mode,
        genre=genre,
        mood=mood,
        target_bpm=target_bpm,
        limit=limit_i,
    )
    payload = {k: v for k, v in res.items() if k != "tracks_objects"}
    return jsonify(payload), 200


@ki_district_bp.route("/kai-chat", methods=["POST"])
@ki_district_bp.route("/member-chat", methods=["POST"])
def kai_chat():
    """Phase 1: Context-aware read-only KAI Copilot endpoint for outer & member rings."""
    try:
        if getattr(current_user, "is_authenticated", False):
            blocked = guardian_block_response(current_user.id, "social", label="KAI chat")
            if blocked is not None:
                return blocked
        data = request.get_json(silent=True)
        if not data or "message" not in data:
            return jsonify({"error": "No message provided"}), 400

        user_message = str(data.get("message") or "").strip()
        if not user_message:
            return jsonify({"error": "Empty message"}), 400
        if len(user_message) > 500:
            user_message = user_message[:500]

        ring = "member" if request.path.endswith("/member-chat") else str(data.get("ring") or "outer")
        from musicchain.ai.kai_context_engine import answer_kai_query

        result = answer_kai_query(
            db.session,
            message=user_message,
            user=current_user if getattr(current_user, "is_authenticated", False) else None,
            ring=ring,
        )
        return jsonify(result), 200

    except Exception as e:
        logger.warning("KAI chat error: %s", e)
        return jsonify({"error": "KAI assistant temporarily unavailable."}), 500
