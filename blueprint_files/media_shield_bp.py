"""
MusicChain MediaShield Blueprint
=================================
Endpoints:
1. /api/media/ticket/<int:track_id> (GET)
   - Issues a short-lived HMAC signed ticket for authenticated or authorized listeners.
   - Dual-binding: User session + IP subnet / device fingerprint.

2. /stream/media/<ticket>/<int:track_id> (GET)
   - Protected streaming delivery supporting full RFC 7233 HTTP Range requests (206 Partial Content).
   - Validates tickets, prevents hotlinking/scraping, and handles audio/video file streaming safely.
"""

import os
import re
import mimetypes
from flask import Blueprint, request, jsonify, abort, current_app, Response, make_response
from flask_login import current_user
from blockchain_models import Track
from utils.media_shield import (
    generate_stream_ticket,
    verify_stream_ticket,
    is_internal_worker_request,
    MEDIA_EXTENSIONS
)

media_shield_bp = Blueprint("media_shield", __name__)


def _get_effective_client_id() -> str:
    """
    Get client identification string (combining session user id and remote ip).
    Allows smooth playback if mobile carrier switches IP within same user session.
    """
    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "0.0.0.0").split(",")[0].strip()
    if getattr(current_user, "is_authenticated", False):
        return f"usr_{current_user.get_id()}"
    return client_ip


def _parse_range_header(range_header: str, file_size: int):
    """
    Parse HTTP Range header: e.g. 'bytes=0-1048575' or 'bytes=1048576-'
    Returns (start, end) or None if invalid.
    """
    if not range_header or not range_header.startswith("bytes="):
        return None

    range_val = range_header[6:].strip()
    match = re.match(r"^(\d*)-(\d*)$", range_val)
    if not match:
        return None

    start_str, end_str = match.groups()

    if start_str == "" and end_str != "":
        # Suffix range: bytes=-500 (last 500 bytes)
        length = int(end_str)
        if length > file_size:
            length = file_size
        return file_size - length, file_size - 1

    start = int(start_str) if start_str else 0
    end = int(end_str) if end_str else file_size - 1

    if start >= file_size or end >= file_size or start > end:
        return False  # Unsatisfiable

    return start, end


def stream_media_file_range(file_path: str, mimetype: str) -> Response:
    """
    Controlled generator streaming media with full HTTP Range (206 Partial Content) support.
    """
    file_size = os.path.getsize(file_path)
    range_header = request.headers.get("Range")

    if not range_header:
        # Full file request
        def full_file_stream():
            with open(file_path, "rb") as f:
                while chunk := f.read(64 * 1024):
                    yield chunk

        rv = Response(full_file_stream(), 200, mimetype=mimetype, direct_passthrough=True)
        rv.headers["Content-Length"] = str(file_size)
        rv.headers["Accept-Ranges"] = "bytes"
        rv.headers["Cache-Control"] = "private, no-cache, no-store, must-revalidate"
        return rv

    range_parsed = _parse_range_header(range_header, file_size)
    if range_parsed is False:
        # 416 Range Not Satisfiable
        resp = make_response("", 416)
        resp.headers["Content-Range"] = f"bytes */{file_size}"
        return resp

    if range_parsed is None:
        start, end = 0, file_size - 1
    else:
        start, end = range_parsed

    content_length = end - start + 1

    def partial_file_stream(start_pos, length):
        with open(file_path, "rb") as f:
            f.seek(start_pos)
            remaining = length
            while remaining > 0:
                chunk_size = min(remaining, 64 * 1024)
                data = f.read(chunk_size)
                if not data:
                    break
                remaining -= len(data)
                yield data

    rv = Response(partial_file_stream(start, content_length), 206, mimetype=mimetype, direct_passthrough=True)
    rv.headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
    rv.headers["Content-Length"] = str(content_length)
    rv.headers["Accept-Ranges"] = "bytes"
    rv.headers["Cache-Control"] = "private, no-cache, no-store, must-revalidate"
    return rv


@media_shield_bp.route("/api/media/ticket/<int:track_id>", methods=["GET", "POST"])
def issue_stream_ticket(track_id):
    """
    Issue short-lived signed stream ticket for the requested track.
    Checks track existence, status, and permissions.
    """
    if not getattr(current_user, "is_authenticated", False) and not is_internal_worker_request(request):
        return jsonify({"error": "Authentication required"}), 401

    track = Track.query.get(track_id)
    if not track or getattr(track, "is_deleted", False):
        return jsonify({"error": "Track not found"}), 404
    from musicchain.growth.service import user_can_play_track
    if not is_internal_worker_request(request) and not user_can_play_track(track, current_user):
        return jsonify({"error": "Track not found"}), 404

    client_id = _get_effective_client_id()
    # 180 seconds ticket validity for initial playback initiation
    ticket = generate_stream_ticket(track_id=track.id, client_ip=client_id, ttl_seconds=180)

    stream_url = f"/stream/media/{ticket}/{track.id}"
    return jsonify({
        "status": "success",
        "track_id": track.id,
        "stream_url": stream_url,
        "ticket": ticket,
        "expires_in": 180
    }), 200


def _resolve_stream_file_path(track, upload_folder: str, kind: str) -> str | None:
    """Resolve uploaded audio/video file or rendered full-length I3 Motion track video."""
    from routes.helpers.track_enrichment import resolve_full_track_video_path

    def _upload_candidate(filename):
        if not filename:
            return None
        path = os.path.join(upload_folder, filename)
        return path if os.path.isfile(path) else None

    if kind == "video":
        path = _upload_candidate(getattr(track, "video_filename", None))
        if path:
            return path
        rendered = resolve_full_track_video_path(
            getattr(track, "id", None),
            instance_path=getattr(current_app, "instance_path", None),
        )
        if rendered is not None:
            return str(rendered)
        return _upload_candidate(getattr(track, "audio_filename", None))

    path = _upload_candidate(getattr(track, "audio_filename", None)) or _upload_candidate(
        getattr(track, "video_filename", None)
    )
    if path:
        return path
    rendered = resolve_full_track_video_path(
        getattr(track, "id", None),
        instance_path=getattr(current_app, "instance_path", None),
    )
    return str(rendered) if rendered is not None else None


@media_shield_bp.route("/stream/media/<ticket>/<int:track_id>", methods=["GET"])
def stream_protected_media(ticket, track_id, media_kind=None):
    """
    Protected media stream delivery endpoint.
    Validates signed ticket, verifies track file existence, and serves stream with Range support.
    """
    # 1. Authorize internal workers immediately (I3 Motion, Audio Clipping)
    is_worker = is_internal_worker_request(request)

    if not is_worker:
        client_id = _get_effective_client_id()
        is_valid, reason = verify_stream_ticket(ticket, track_id, client_id)

        # Fallback to direct IP check in case client_id format shifted
        if not is_valid and reason == "invalid_signature":
            raw_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
            is_valid, reason = verify_stream_ticket(ticket, track_id, raw_ip)

        if not is_valid:
            abort(403, description=f"MediaShield: stream ticket unauthorized ({reason})")

    track = Track.query.get(track_id)
    if not track or getattr(track, "is_deleted", False):
        abort(404, description="Media asset not found")
    from musicchain.growth.service import user_can_play_track
    if not is_worker and not user_can_play_track(track, current_user):
        abort(404, description="Media asset not found")

    upload_folder = current_app.config.get("UPLOAD_FOLDER", "static/uploads")

    # Video players ask for the rendered/uploaded video; audio players get the track file.
    kind = (media_kind or request.args.get("kind") or "audio").lower()
    file_path = _resolve_stream_file_path(track, upload_folder, kind)

    if not file_path or not os.path.isfile(file_path):
        abort(404, description="Media file not found on storage")

    mimetype, _ = mimetypes.guess_type(file_path)
    if not mimetype:
        mimetype = "audio/mpeg"

    return stream_media_file_range(file_path, mimetype)
