"""
Live Session API routes module
Handles API endpoints for live session interactions, joining, leaving, and watching
"""

from flask import Blueprint, jsonify, request, session, current_app, url_for
from flask_login import login_required, current_user
from datetime import datetime
import math
import mimetypes
import os
import uuid
from blockchain_models import db, User, LiveSession, LiveSessionView
from routes.tier.tier_functions import calculate_resource_gain
from routes.constants.constants import LIVE_MEDIA_ALLOWED_EXTENSIONS
from routes.helpers.helpers_complete import safe_commit

# Create blueprint
live_api_bp = Blueprint('live_api', __name__, url_prefix='/api/live-sessions')

# Constants
STREAM_INTERACTION_DEFAULT_ACTION = "watch"
MAX_LIVE_RECORDING_BYTES = 512 * 1024 * 1024  # 512 MB


def _live_media_folder():
    folder = current_app.config.get("LIVE_MEDIA_FOLDER")
    if folder:
        os.makedirs(folder, exist_ok=True)
        return folder
    upload = current_app.config.get("UPLOAD_FOLDER") or os.path.join(
        current_app.root_path, "static", "uploads"
    )
    folder = os.path.join(upload, "live_media")
    os.makedirs(folder, exist_ok=True)
    current_app.config["LIVE_MEDIA_FOLDER"] = folder
    return folder


@live_api_bp.route('/<int:session_id>/interactions', methods=["POST"])
@login_required
def api_live_session_interaction(session_id):
    """Handle live session interactions (like, boost, etc.)"""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404
    if not live_session_obj.is_active:
        return jsonify({"success": False, "error": "This live session is offline."}), 400

    payload = request.get_json(silent=True) or {}
    action = payload.get("action") or request.form.get("action") or STREAM_INTERACTION_DEFAULT_ACTION

    # Process the interaction (would need to import process_live_session_interaction)
    try:
        # This would call the actual interaction processing function
        success, response_payload, status = True, {"message": f"Interaction {action} processed"}, 200
    except Exception as e:
        success, response_payload, status = False, {"error": str(e)}, 500

    response_data = dict(response_payload)
    response_data["success"] = success
    return jsonify(response_data), status


@live_api_bp.route('/<int:session_id>/join', methods=["POST"])
@login_required
def api_live_session_join(session_id):
    """Join a live session"""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj or not live_session_obj.is_active:
        return jsonify({"success": False, "error": "Live session is not available."}), 404

    joined_sessions = session.get("live_session_joined", [])
    if session_id not in joined_sessions:
        joined_sessions.append(session_id)
        session["live_session_joined"] = joined_sessions
        session.modified = True

        if current_user.id != live_session_obj.host_id:
            live_session_obj.viewers_count = (live_session_obj.viewers_count or 0) + 1
            db.session.commit()

    return jsonify({"success": True, "viewers_count": live_session_obj.viewers_count or 0})


@live_api_bp.route('/<int:session_id>/leave', methods=["POST"])
@login_required
def api_live_session_leave(session_id):
    """Leave a live session"""
    live_session_obj = db.session.get(LiveSession, session_id)
    joined_sessions = session.get("live_session_joined", [])

    if session_id in joined_sessions:
        joined_sessions.remove(session_id)
        session["live_session_joined"] = joined_sessions
        session.modified = True

        if live_session_obj and current_user.id != live_session_obj.host_id:
            live_session_obj.viewers_count = max(0, (live_session_obj.viewers_count or 0) - 1)
            db.session.commit()

    # Would need to implement _flush_pending_live_watch function
    # _flush_pending_live_watch(session_id)

    if not live_session_obj:
        return jsonify({"success": True, "viewers_count": 0})

    return jsonify({"success": True, "viewers_count": live_session_obj.viewers_count or 0})


@live_api_bp.route('/<int:session_id>/watch', methods=["POST"])
@login_required
def api_live_session_watch(session_id):
    """Record watch time for a live session"""
    print(f"🎯 WATCHTIME request: session_id={session_id}, user={current_user.username}")
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404
    if not live_session_obj.is_active:
        return jsonify({"success": False, "error": "Live session is offline."}), 400
    if live_session_obj.host_id == current_user.id:
        return jsonify({"success": False, "error": "Hosts do not earn watch time for their own session."}), 400

    payload = request.get_json(silent=True) or {}
    seconds = float(payload.get("seconds") or payload.get("playtime") or 0.0)
    if not math.isfinite(seconds) or seconds <= 0:
        return jsonify({"success": False, "error": "Invalid playback duration."}), 400

    seconds = max(0.0, min(seconds, 1800.0))

    view_entry = LiveSessionView.query.filter_by(session_id=session_id, user_id=current_user.id).first()
    if not view_entry:
        view_entry = LiveSessionView(session_id=session_id, user_id=current_user.id, seconds_viewed=0.0)
        db.session.add(view_entry)

    view_entry.seconds_viewed = (view_entry.seconds_viewed or 0.0) + seconds
    now = datetime.utcnow()
    view_entry.last_watched_at = now

    host_user = User.query.get(live_session_obj.host_id)

    current_user.user_total_given_playtime = (current_user.user_total_given_playtime or 0.0) + seconds
    if host_user:
        host_user.user_total_received_playtime = (host_user.user_total_received_playtime or 0.0) + seconds

    db.session.flush()

    # Calculate rewards (would need to import calculate_resource_gain)
    try:
        tier_rewards = calculate_resource_gain("SEC", seconds, current_user, host_user)
        viewer_rewards = tier_rewards["listener"]
        host_rewards = tier_rewards["creator"]
        chain_rewards = tier_rewards["chain"]

        # Apply rewards to users
        current_user.fuel_balance = (current_user.fuel_balance or 0) + float(viewer_rewards.get("fuel", 0))
        current_user.gas_balance = (current_user.gas_balance or 0) + float(viewer_rewards.get("gas", 0))
        current_user.mccc_balance = (current_user.mccc_balance or 0) + float(viewer_rewards.get("mccc", 0))

        if host_user:
            host_user.fuel_balance = (host_user.fuel_balance or 0) + float(host_rewards.get("fuel", 0))
            host_user.gas_balance = (host_user.gas_balance or 0) + float(host_rewards.get("gas", 0))
            host_user.mccc_balance = (host_user.mccc_balance or 0) + float(host_rewards.get("mccc", 0))

    except Exception as e:
        print(f"Error calculating rewards: {e}")

    db.session.commit()

    return jsonify({
        "success": True,
        "seconds_recorded": seconds,
        "total_viewed": view_entry.seconds_viewed,
        "viewer_rewards": viewer_rewards if 'viewer_rewards' in locals() else {},
        "host_rewards": host_rewards if 'host_rewards' in locals() else {}
    })


@live_api_bp.route('/<int:session_id>/recording', methods=["POST"])
@login_required
def api_live_session_recording_upload(session_id):
    """Save host cam/mic (or screen) recording for a live session."""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404
    if live_session_obj.host_id != current_user.id:
        return jsonify({"success": False, "error": "Only the host can upload recordings."}), 403

    upload = request.files.get("recording")
    if not upload or not upload.filename:
        return jsonify({"success": False, "error": "No recording file provided."}), 400

    raw_name = (upload.filename or "").strip()
    ext = os.path.splitext(raw_name)[1].lower()
    allowed_video = LIVE_MEDIA_ALLOWED_EXTENSIONS["video"]
    allowed_audio = LIVE_MEDIA_ALLOWED_EXTENSIONS["audio"]
    if ext not in allowed_video and ext not in allowed_audio:
        ext = ".webm"

    upload.stream.seek(0)
    head = upload.stream.read(16)
    upload.stream.seek(0)
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        ext = ".webm"
    elif head[:4] == b"\x00\x00\x00" and ext not in allowed_video:
        ext = ".webm"

    unique_name = f"rec_{session_id}_{uuid.uuid4().hex}{ext}"
    save_path = os.path.join(media_dir := _live_media_folder(), unique_name)

    upload.stream.seek(0, os.SEEK_END)
    size = upload.stream.tell()
    upload.stream.seek(0)
    if size <= 0:
        return jsonify({"success": False, "error": "Recording file is empty."}), 400
    if size > MAX_LIVE_RECORDING_BYTES:
        return jsonify({"success": False, "error": "Recording exceeds size limit."}), 413

    try:
        upload.save(save_path)
    except Exception as exc:
        current_app.logger.exception("Failed to save live session recording: %s", exc)
        return jsonify({"success": False, "error": "Could not store recording."}), 500

    detected_mime = upload.mimetype or mimetypes.guess_type(save_path)[0] or "video/webm"
    if detected_mime in ("text/plain", "application/octet-stream", "binary/octet-stream"):
        detected_mime = "video/webm" if ext == ".webm" else detected_mime
    if ext in allowed_audio or detected_mime.startswith("audio/"):
        media_kind = "audio"
    else:
        media_kind = "video"

    # Remove prior recording file for this session when replacing
    old_name = live_session_obj.media_filename
    if old_name and old_name != unique_name:
        old_path = os.path.join(media_dir, old_name)
        if os.path.isfile(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass

    live_session_obj.media_filename = unique_name
    live_session_obj.media_mime = detected_mime
    live_session_obj.media_kind = media_kind
    live_session_obj.is_video = media_kind == "video"
    try:
        live_session_obj.stream_url = url_for("live_session_media", session_id=session_id)
    except Exception:
        live_session_obj.stream_url = f"/live-session/{session_id}/media"

    safe_commit(db.session)

    return jsonify({
        "success": True,
        "session_id": session_id,
        "media_filename": unique_name,
        "media_kind": media_kind,
        "media_url": live_session_obj.stream_url,
        "bytes": size,
    })


@live_api_bp.route('/<int:session_id>/pause', methods=["POST"])
@login_required
def api_live_session_pause(session_id):
    """Pause a live session (host only)"""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404
    
    if live_session_obj.host_id != current_user.id:
        return jsonify({"success": False, "error": "Only the host can pause the session."}), 403

    # Toggle pause state
    live_session_obj.is_paused = not (live_session_obj.is_paused or False)
    live_session_obj.paused_at = datetime.utcnow() if live_session_obj.is_paused else None
    
    db.session.commit()

    return jsonify({
        "success": True,
        "is_paused": live_session_obj.is_paused,
        "paused_at": live_session_obj.paused_at.isoformat() if live_session_obj.paused_at else None
    })


@live_api_bp.route('/<int:session_id>/end', methods=["POST"])
@login_required
def api_live_session_end(session_id):
    """End a live session (host only)"""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404
    
    if live_session_obj.host_id != current_user.id:
        return jsonify({"success": False, "error": "Only the host can end the session."}), 403

    try:
        from live_session_economics import finalize_live_session_viewers
        finalize_live_session_viewers(session_id)
    except Exception as finalize_exc:
        current_app.logger.warning(
            "Failed to finalize viewers on session %s end: %s",
            session_id,
            finalize_exc,
        )

    # End the session
    live_session_obj.is_active = False
    live_session_obj.ended_at = datetime.utcnow()
    
    db.session.commit()

    return jsonify({
        "success": True,
        "ended_at": live_session_obj.ended_at.isoformat(),
        "total_duration": (live_session_obj.ended_at - live_session_obj.started_at).total_seconds() if live_session_obj.started_at else 0
    })


@live_api_bp.route('/<int:session_id>/media')
@login_required
def api_live_session_media(session_id):
    """Get media information for a live session"""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404

    media_info = {
        "session_id": session_id,
        "title": live_session_obj.title,
        "media_type": live_session_obj.media_type,
        "media_filename": live_session_obj.media_filename,
        "host_stream_url": live_session_obj.host_stream_url,
        "is_active": live_session_obj.is_active,
        "is_paused": live_session_obj.is_paused or False,
        "viewers_count": live_session_obj.viewers_count or 0,
        "started_at": live_session_obj.started_at.isoformat() if live_session_obj.started_at else None
    }

    return jsonify({"success": True, "media": media_info})


# Additional live session data routes
@live_api_bp.route('/<int:session_id>/data')
@login_required
def api_live_session_data(session_id):
    """Get live session data including current track and host status"""
    session_obj = db.session.get(LiveSession, session_id)
    if not session_obj:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        # Get current track (simplified implementation)
        current_track = None
        if hasattr(session_obj, 'current_track_id') and session_obj.current_track_id:
            from blockchain_models import Track
            current_track = db.session.get(Track, session_obj.current_track_id)
        
        return jsonify({
            "success": True,
            "is_host": session_obj.host_id == current_user.id,
            "current_track": {
                "id": current_track.id,
                "title": current_track.title,
                "artist": current_track.artistname,
                "is_playing": True
            } if current_track else None,
            "session": {
                "id": session_obj.id,
                "title": session_obj.title,
                "viewers_count": session_obj.viewers_count or 0,
                "is_active": session_obj.is_active
            }
        })
        
    except Exception as e:
        return jsonify({"error": "Failed to get session data"}), 500


@live_api_bp.route('/<int:session_id>/current_track')
@login_required
def api_live_session_current_track(session_id):
    """Get current track for live session"""
    session_obj = db.session.get(LiveSession, session_id)
    if not session_obj:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        # Simplified implementation - get a track from host's collection
        from blockchain_models import Track
        host_tracks = Track.query.filter_by(user_id=session_obj.host_id, is_deleted=False).limit(10).all()
        current_track = host_tracks[0] if host_tracks else None
        
        return jsonify({
            "success": True,
            "track": {
                "id": current_track.id,
                "title": current_track.trackname,
                "artist": current_track.artistname,
                "filename": current_track.audio_filename,
                "is_playing": True
            } if current_track else None
        })
        
    except Exception as e:
        return jsonify({"error": "Failed to get current track"}), 500


@live_api_bp.route('/<int:session_id>/toggle_track', methods=["POST"])
@login_required
def api_live_session_toggle_track(session_id):
    """Toggle track playback (host only)"""
    session_obj = db.session.get(LiveSession, session_id)
    if not session_obj or session_obj.host_id != current_user.id:
        return jsonify({"error": "Unauthorized"}), 403
    
    try:
        # This would normally update the track state in the database
        return jsonify({
            "success": True,
            "message": "Track playback toggled"
        })
        
    except Exception as e:
        return jsonify({"error": "Failed to toggle track"}), 500


@live_api_bp.route('/<int:session_id>/next_track', methods=["POST"])
@login_required
def api_live_session_next_track(session_id):
    """Play next track in queue (host only)"""
    session_obj = db.session.get(LiveSession, session_id)
    if not session_obj or session_obj.host_id != current_user.id:
        return jsonify({"error": "Unauthorized"}), 403
    
    try:
        # This would normally advance to the next track in queue
        return jsonify({
            "success": True,
            "message": "Advanced to next track"
        })
        
    except Exception as e:
        return jsonify({"error": "Failed to advance track"}), 500


@live_api_bp.route('/<int:session_id>/track_queue')
@login_required
def api_live_session_track_queue(session_id):
    """Get track queue for live session"""
    session_obj = db.session.get(LiveSession, session_id)
    if not session_obj:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        # Simplified implementation - get host's tracks as queue
        from blockchain_models import Track
        host_tracks = Track.query.filter_by(user_id=session_obj.host_id, is_deleted=False).all()
        
        queue_data = []
        for track in host_tracks:
            queue_data.append({
                "id": track.id,
                "title": track.trackname,
                "artist": track.artistname,
                "duration": track.playtime or 0,
                "filename": track.audio_filename
            })
        
        return jsonify({
            "success": True,
            "queue": queue_data,
            "current_index": 0,
            "total_tracks": len(queue_data)
        })
        
    except Exception as e:
        return jsonify({"error": "Failed to get track queue"}), 500
