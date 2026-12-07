"""
Live session HTML page routes (monolith-compatible paths and endpoint names).
"""

from __future__ import annotations

import mimetypes
import os
import secrets
import uuid
from datetime import datetime

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func
from werkzeug.utils import secure_filename

from extensions import db
from blockchain_models import (
    AdvertisingCampaign,
    LiveSession,
    MusicChain,
    MusicChainLog,
    StreamInteraction,
    User,
)
from routes.constants.constants import (
    LIVE_MEDIA_ALLOWED_EXTENSIONS,
    LIVE_SESSION_CREATE_REASON,
)
from routes.helpers.helpers_complete import format_signed, log_track_event, safe_commit
from routes.helpers.live_session_schema import ensure_live_session_columns
from routes.helpers.live_session_download import download_info as _download_info, download_filename, download_availability, recording_path
from routes.tier.tier_functions import calculate_live_session_creation_rewards
from application.legacy_routing import legacy_url_for as _route_url_for

live_pages_bp = Blueprint("live_pages", __name__)


def _url(endpoint: str, **values):
    """Resolve monolith endpoint names from route handlers (not just templates)."""
    return _route_url_for(endpoint, **values)


def _now():
    return datetime.utcnow()


def _ensure_live_session_pentapool():
    blockchain = getattr(current_app, "blockchain", None)
    if not blockchain:
        return None
    if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
        blockchain.pentapool = {
            "listenings": [],
            "interactions": [],
            "generations": [],
            "trades": [],
            "shop": [],
            "advertising": [],
            "live_sessions": [],
        }
    blockchain.pentapool.setdefault("live_sessions", [])
    return blockchain.pentapool["live_sessions"]


def _live_media_folder():
    folder = current_app.config.get("LIVE_MEDIA_FOLDER")
    if folder:
        return folder
    upload = current_app.config.get("UPLOAD_FOLDER") or os.path.join(
        current_app.root_path, "static", "uploads"
    )
    folder = os.path.join(upload, "live_media")
    os.makedirs(folder, exist_ok=True)
    current_app.config["LIVE_MEDIA_FOLDER"] = folder
    return folder


def _live_create_template_defaults():
    return {
        "live_sessions": [],
        "selected_session": None,
        "upcoming_sessions": [],
        "recent_interactions": [],
        "sia_actions": [],
        "session_stats": {},
        "watch_tracking_enabled": False,
        "watch_record_url": None,
    }


def _safe_webrtc_ice_config() -> dict:
    try:
        from routes.helpers.webrtc_ice import build_rtc_configuration

        return build_rtc_configuration()
    except Exception as exc:
        current_app.logger.warning("WebRTC ICE config fallback: %s", exc)
        return {
            "iceTransportPolicy": "all",
            "iceServers": [
                {"urls": "stun:stun.l.google.com:19302"},
                {"urls": "stun:stun1.l.google.com:19302"},
            ],
        }


def _live_session_endpoint_urls(session_id: int) -> dict:
    sid = int(session_id)
    try:
        end_broadcast = url_for("live_session_end_broadcast", session_id=sid)
    except Exception:
        end_broadcast = f"/live_session/{sid}/end_broadcast"
    try:
        send_gift = url_for("live_session_send_gift", session_id=sid)
    except Exception:
        send_gift = f"/live_session/{sid}/send_gift"
    try:
        recording_upload = url_for("live_api.api_live_session_recording_upload", session_id=sid)
    except Exception:
        recording_upload = f"/api/live-sessions/{sid}/recording"
    return {
        "end_broadcast": end_broadcast,
        "send_gift": send_gift,
        "recording_upload": recording_upload,
    }


def _recording_download_context(session_obj):
    try:
        url = url_for("live_pages.live_session_download", session_id=session_obj.id)
    except Exception:
        url = f"/live-session/{session_obj.id}/download"
    return _download_info(
        session_obj,
        current_user.id,
        url,
        media_folder=current_app.config.get("LIVE_MEDIA_FOLDER"),
    )


def _session_record_enabled(session_obj) -> bool:
    if not session_obj:
        return False
    return bool(getattr(session_obj, "record_session", True))


def _watch_recording_context(session_obj, user):
    """Return (enabled, post_url) for viewer watch-time recording."""
    if not session_obj or not session_obj.is_active:
        return False, None
    if not user or not getattr(user, "is_authenticated", False):
        return False, None
    if session_obj.host_id == user.id:
        return False, None
    try:
        watch_url = url_for("live_api.api_live_session_watch", session_id=session_obj.id)
    except Exception:
        watch_url = f"/api/live-sessions/{session_obj.id}/watch"
    return True, watch_url


def _format_session_duration(started_at) -> str:
    if not started_at:
        return "0m"
    now = _now()
    if started_at.tzinfo and now.tzinfo is None:
        now = now.replace(tzinfo=started_at.tzinfo)
    elif now.tzinfo and started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=now.tzinfo)
    mins = max(0, int((now - started_at).total_seconds() // 60))
    if mins < 60:
        return f"{mins}m"
    return f"{mins // 60}h {mins % 60}m"


def _active_session_cards(active_sessions):
    """Normalize (LiveSession, User) rows for live_session_active.html."""
    cards = []
    for live_session, host in active_sessions:
        cards.append(
            {
                "id": live_session.id,
                "title": live_session.title,
                "host_username": host.username if host else "Unknown",
                "viewers_count": live_session.viewers_count or 0,
                "duration": _format_session_duration(live_session.start_time),
                "session_type": live_session.session_type or "Live Session",
                "genre": getattr(live_session, "genre", None) or "Music",
                "record_session": _session_record_enabled(live_session),
            }
        )
    return cards


def _render_live_session_create_page():
    ensure_live_session_columns()
    host_session = (
        LiveSession.query.filter_by(host_id=current_user.id, is_active=True)
        .order_by(LiveSession.start_time.desc())
        .first()
    )
    title = "🎥🎵 MusicChain - Create Live Session 🎵🎥"
    return render_template(
        "live_session_create_new.html",
        user=current_user,
        title=title,
        host_session=host_session,
        **_live_create_template_defaults(),
    )


def _process_live_session_create():
    """Handle raw HTML form POST from live_session_create_new.html (monolith contract)."""
    try:
        return _process_live_session_create_inner()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Live session create failed: %s", exc)
        flash("Could not start the live session. Please try again.", "danger")
        return redirect(_url("live_session_create_new"))


def _process_live_session_create_inner():
    ensure_live_session_columns()
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Give your live session a title so fans know what to join.", "warning")
        return redirect(_url("live_session_create_new"))

    # TrustBlock Level 3+ — Trusted Artist livestream gate
    try:
        from musicchain.core.eligibility_engine import assert_can_livestream

        assert_can_livestream(current_user)
    except PermissionError as exc:
        flash(str(exc), "warning")
        return redirect(_url("live_session_create_new"))
    except Exception:
        pass

    existing = LiveSession.query.filter_by(host_id=current_user.id, is_active=True).first()
    if existing:
        flash("You already have an active live session. End it before starting another.", "warning")
        return redirect(_url("live_session_view", session_id=existing.id))

    start_time_raw = (request.form.get("start_time") or "").strip()
    start_time = _now()
    if start_time_raw:
        parsed = None
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(start_time_raw, fmt)
                break
            except ValueError:
                continue
        if parsed:
            start_time = parsed
        else:
            flash("Couldn't read the start time, using now instead.", "info")

    description = (request.form.get("description") or "").strip()
    stream_url = (request.form.get("stream_url") or "").strip()
    preview_image_url = (request.form.get("preview_image_url") or "").strip()
    session_type = (request.form.get("session_type") or "public").strip() or "public"
    is_video = request.form.get("is_video") == "on"
    media_file = request.files.get("media_file")
    use_host_stream = request.form.get("use_musicchain_stream") == "on"

    advertising_campaign = None
    advertising_id = (request.form.get("advertising_campaign_id") or "").strip()
    if advertising_id.isdigit():
        advertising_campaign = AdvertisingCampaign.query.get(int(advertising_id))

    new_session = LiveSession(
        host_id=current_user.id,
        user_id=current_user.id,
        title=title,
        description=description,
        start_time=start_time,
        is_active=True,
        stream_url=stream_url or None,
        preview_image_url=preview_image_url or None,
        is_video=is_video,
        session_type=session_type,
        advertising_campaign_id=advertising_campaign.id if advertising_campaign else None,
    )
    if hasattr(LiveSession, "record_session"):
        record_on = request.form.get("record_session")
        new_session.record_session = record_on != "off" if record_on is not None else True
    db.session.add(new_session)
    db.session.flush()

    if media_file and media_file.filename:
        original_name = secure_filename(media_file.filename)
        if not original_name:
            db.session.rollback()
            flash("Media file name appears invalid.", "warning")
            return redirect(_url("live_session_create_new"))

        ext = os.path.splitext(original_name)[1].lower()
        allowed_audio = LIVE_MEDIA_ALLOWED_EXTENSIONS["audio"]
        allowed_video = LIVE_MEDIA_ALLOWED_EXTENSIONS["video"]
        if ext not in allowed_audio and ext not in allowed_video:
            db.session.rollback()
            flash(
                "Unsupported media format for live session. Please upload audio/video.",
                "warning",
            )
            return redirect(_url("live_session_create_new"))

        unique_name = f"{uuid.uuid4().hex}_{original_name}"
        save_path = os.path.join(_live_media_folder(), unique_name)
        try:
            media_file.save(save_path)
        except Exception as exc:
            db.session.rollback()
            current_app.logger.exception("Failed to save live session media: %s", exc)
            flash("Could not store the media file. Please try again.", "danger")
            return redirect(_url("live_session_create_new"))

        detected_mime = media_file.mimetype or mimetypes.guess_type(save_path)[0]
        if not detected_mime:
            if ext in allowed_audio:
                detected_mime = "audio/mpeg"
            elif ext in allowed_video:
                detected_mime = "video/mp4"
            else:
                detected_mime = "application/octet-stream"

        if ext in allowed_audio or (detected_mime and detected_mime.startswith("audio/")):
            media_kind = "audio"
        elif ext in allowed_video or (detected_mime and detected_mime.startswith("video/")):
            media_kind = "video"
        else:
            media_kind = "video" if is_video else "audio"

        new_session.media_filename = unique_name
        new_session.media_mime = detected_mime
        new_session.media_kind = media_kind
        new_session.stream_url = _url("live_session_media", session_id=new_session.id)
        new_session.is_video = media_kind == "video"

    if use_host_stream:
        ingest_base = current_app.config.get("LIVE_STREAM_INGEST_BASE")
        playback_base = current_app.config.get("LIVE_STREAM_PLAYBACK_BASE")
        host = request.host
        scheme = request.scheme
        if not ingest_base:
            ingest_base = f"rtmp://{host}/live"
        if not playback_base:
            playback_base = f"{scheme}://{host}/hls"

        ingest_key = secrets.token_urlsafe(12)
        ingest_url = f"{ingest_base.rstrip('/')}/{new_session.id}?key={ingest_key}"
        playback_url = f"{playback_base.rstrip('/')}/{new_session.id}/index.m3u8"

        new_session.host_stream_enabled = True
        new_session.ingest_key = ingest_key
        new_session.ingest_url = ingest_url
        if not new_session.stream_url:
            new_session.stream_url = playback_url

    creation_rewards = None
    creator_rewards = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}
    chain_rewards = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}
    try:
        creation_rewards = calculate_live_session_creation_rewards(current_user)
        creator_rewards = {k: float(v) for k, v in creation_rewards["creator"].items()}
        chain_rewards = {k: float(v) for k, v in creation_rewards["chain"].items()}

        for resource in ("fuel", "gas"):
            value = creator_rewards.get(resource, 0.0)
            if value > 0:
                chain_rewards[resource] = chain_rewards.get(resource, 0.0) + value
                creator_rewards[resource] = 0.0

        projected_fuel = (current_user.fuel_balance or 0.0) + creator_rewards["fuel"]
        projected_gas = (current_user.gas_balance or 0.0) + creator_rewards["gas"]
        if projected_fuel < 0 or projected_gas < 0:
            db.session.rollback()
            flash("Not enough Fuel or Gas to start a live session.", "warning")
            return redirect(_url("live_session_create_new"))

        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + creator_rewards["mccc"]
        current_user.fuel_balance = projected_fuel
        current_user.gas_balance = projected_gas

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0,
            )
            db.session.add(musicchain)

        musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0.0) + chain_rewards["mccc"]
        musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0.0) + chain_rewards["fuel"]
        musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0.0) + chain_rewards["gas"]
        musicchain.musicchain_interaction = float(musicchain.musicchain_interaction or 0.0) + chain_rewards["fuel"]

        now = _now()
        db.session.add(
            MusicChainLog(
                user_id=current_user.id,
                track_id=None,
                fuel_delta=float(creator_rewards["fuel"]),
                gas_delta=float(creator_rewards["gas"]),
                mccc_delta=float(creator_rewards["mccc"]),
                itc_delta=0.0,
                reason="live_session_create_creator",
                timestamp=now,
            )
        )
        db.session.add(
            MusicChainLog(
                user_id=current_user.id,
                track_id=None,
                fuel_delta=float(chain_rewards["fuel"]),
                gas_delta=float(chain_rewards["gas"]),
                mccc_delta=float(chain_rewards["mccc"]),
                itc_delta=0.0,
                reason=LIVE_SESSION_CREATE_REASON,
                timestamp=now,
            )
        )
    except Exception as exc:
        current_app.logger.warning("Live session economics skipped: %s", exc)

    pentapool_channel = _ensure_live_session_pentapool()
    if isinstance(pentapool_channel, list):
        pentapool_channel.append(
            {
                "type": "live_session_create",
                "session_id": new_session.id,
                "host_id": current_user.id,
                "rewards": {
                    "creator": {token: float(value) for token, value in creator_rewards.items()},
                    "chain": {token: float(value) for token, value in chain_rewards.items()},
                },
                "timestamp": _now().isoformat(),
            }
        )

    if not safe_commit(db.session):
        flash("Could not save the live session. Please try again.", "danger")
        return redirect(_url("live_session_create_new"))

    try:
        from musicchain.core.trust_block_emitters import emit_live_session_started

        emit_live_session_started(int(current_user.id), session_id=int(new_session.id))
    except Exception:
        pass

    log_track_event(
        "live_session.create",
        session_id=new_session.id,
        host_id=current_user.id,
        title=title,
    )
    try:
        from routes.helpers.creator_alerts import notify_creator_live_session

        notify_creator_live_session(current_user, new_session, went_live=False)
    except Exception as exc:
        current_app.logger.warning("Live session follower alerts skipped: %s", exc)
    if creation_rewards:
        creator_summary = ", ".join(
            f"{token.upper()} {format_signed(creator_rewards[token])}"
            for token in ("mccc", "fuel", "gas")
        )
        chain_summary = ", ".join(
            f"{token.upper()} {format_signed(chain_rewards[token])}"
            for token in ("mccc", "fuel", "gas")
        )
        base_message = (
            f"Live session launched! Creator delta: {creator_summary}; "
            f"Chain delta: {chain_summary}."
        )
    else:
        base_message = "Live session launched!"
    if new_session.host_stream_enabled:
        base_message += (
            f" RTMP ingest: {new_session.ingest_url} | "
            f"Playback: {new_session.stream_url}"
        )
    flash(base_message, "success")
    if new_session.host_stream_enabled:
        return redirect(_url("live_session_create_new"))
    return redirect(_url("live_session_redirect", session_id=new_session.id))


def _build_hub_session_stats(session_id: int) -> dict:
    """Economics snapshot for /live_session/ hub panel."""
    from live_session_economics import get_session_economics_summary

    summary = get_session_economics_summary(session_id) or {}

    def _fmt_signed(value: float) -> str:
        v = float(value or 0)
        return f"{v:+.10f}"

    return {
        "unique_viewers": summary.get("unique_viewers", summary.get("total_viewers", 0)),
        "current_viewers": summary.get("current_viewers", 0),
        "total_points": summary.get("total_sia_mccc", 0),
        "total_sia_interactions": summary.get("total_sia_interactions", 0),
        "total_watch_time_seconds": summary.get("total_watch_time_seconds", 0),
        "total_mccc_generated": summary.get("total_mccc_generated", 0),
        "total_fuel_generated": summary.get("total_fuel_generated", 0),
        "total_gas_generated": summary.get("total_gas_generated", 0),
        "fuel_rate_per_min": summary.get("avg_fuel_rate", 0),
        "gas_rate_per_min": summary.get("avg_gas_rate", 0),
        "mccc_rate_per_min": summary.get("avg_mccc_rate", 0),
        "summary": summary,
        "totals_formatted": {
            "viewer": {
                "mccc": _fmt_signed(summary.get("total_mccc_generated", 0)),
                "fuel": _fmt_signed(summary.get("total_fuel_generated", 0)),
                "gas": _fmt_signed(summary.get("total_gas_generated", 0)),
            },
            "host": {"mccc": "+0.0000000000", "fuel": "+0.0000000000", "gas": "+0.0000000000"},
            "chain": {"mccc": "+0.0000000000", "fuel": "+0.0000000000", "gas": "+0.0000000000"},
        },
    }


def _session_with_host(session_obj):
    host = User.query.get(session_obj.host_id) if session_obj else None
    return {"live_session": session_obj, "session": session_obj, "host": host}


def _active_sessions_with_hosts():
    now = _now()
    rows = (
        LiveSession.query.filter(
            LiveSession.is_active.is_(True),
            LiveSession.start_time <= now,
        )
        .order_by(LiveSession.start_time.asc())
        .all()
    )
    return [_session_with_host(s) for s in rows]


@live_pages_bp.route("/live_session/", endpoint="live_session")
@login_required
def live_session():
    """Main live session hub."""
    now = _now()
    user = current_user
    user_status = session.get("user_status", "guest")

    live_sessions = _active_sessions_with_hosts()
    upcoming_sessions = []

    session_id_param = request.args.get("session_id", type=int)
    selected_session = None
    if session_id_param:
        selected_raw = LiveSession.query.get(session_id_param)
        if selected_raw:
            selected_session = _session_with_host(selected_raw)
    if not selected_session and live_sessions:
        selected_session = live_sessions[0]

    host_active_session = (
        LiveSession.query.filter_by(host_id=current_user.id, is_active=True)
        .order_by(LiveSession.start_time.desc())
        .first()
    )

    total_live_sessions = len(live_sessions)
    total_viewers = sum(
        (item["live_session"].viewers_count or 0) for item in live_sessions
    )

    discovery_sessions = list(live_sessions)
    trending_sessions = discovery_sessions[:5]
    genres = []

    session_stats = {}
    selected_session_id = None
    if selected_session:
        selected_session_id = selected_session["live_session"].id
        try:
            session_stats = _build_hub_session_stats(selected_session_id)
        except Exception as stats_exc:
            current_app.logger.warning(
                "Hub session stats skipped for %s: %s",
                selected_session_id,
                stats_exc,
            )

    title = "MusicChain - 🎥🟢 Live-Session 🟢🎥"
    return render_template(
        "live_session.html",
        user=user,
        user_status=user_status,
        track=None,
        top_tracks=[],
        search_query="",
        filter_by="created_at",
        track_type=None,
        has_video=None,
        live_sessions=live_sessions,
        upcoming_sessions=upcoming_sessions,
        selected_session=selected_session,
        selected_session_id=selected_session_id,
        host_session=host_active_session,
        session_stats=session_stats,
        recent_interactions=[],
        sia_actions=[],
        title=title,
        watch_tracking_enabled=False,
        watch_record_url=None,
        total_live_sessions=total_live_sessions,
        total_viewers=total_viewers,
        discovery_sessions=discovery_sessions,
        trending_sessions=trending_sessions,
        genres=genres,
        current_genre=None,
    )


@live_pages_bp.route("/live_session/<int:session_id>/view", endpoint="live_session_view")
@login_required
def live_session_view(session_id):
    """View a live session (monolith template contract)."""
    session_obj = LiveSession.query.get(session_id)
    if not session_obj:
        flash("Live session not found", "error")
        return redirect(_url("live_session_discovery_new"))

    if not session_obj.is_active and session_obj.host_id != current_user.id:
        flash("This live session is not active", "warning")
        return redirect(_url("live_session_discovery_new"))

    try:
        host_user = User.query.get(session_obj.host_id)
        live_sessions = _active_sessions_with_hosts()
        selected_session = _session_with_host(session_obj)

        if session_obj.is_active:
            active_viewers = (
                db.session.query(StreamInteraction.user_id)
                .filter(
                    StreamInteraction.session_id == session_obj.id,
                    StreamInteraction.action.in_(["join", "view", "watch"]),
                )
                .distinct()
                .count()
            )
            session_obj.viewers_count = active_viewers

            existing_view = StreamInteraction.query.filter(
                StreamInteraction.session_id == session_obj.id,
                StreamInteraction.user_id == current_user.id,
                StreamInteraction.action == "view",
            ).first()
            if not existing_view:
                db.session.add(
                    StreamInteraction(
                        session_id=session_obj.id,
                        user_id=current_user.id,
                        action="view",
                        timestamp=_now(),
                    )
                )
                safe_commit(db.session)

        watch_tracking_enabled, watch_record_url = _watch_recording_context(
            session_obj, current_user
        )
        endpoints = _live_session_endpoint_urls(session_obj.id)

        return render_template(
            "live_session_view.html",
            live_session=session_obj,
            user=current_user,
            user_status=session.get("user_status", "guest"),
            title=f"🎥 MusicChain - {session_obj.title} 🎥",
            is_host=(session_obj.host_id == current_user.id),
            recording_download=_recording_download_context(session_obj),
            host_user=host_user,
            live_sessions=live_sessions,
            selected_session=selected_session,
            sia_recent_interactions=[],
            sia_totals={},
            sia_breakdown={},
            sia_points_total=0.0,
            tokens=("mccc", "fuel", "gas"),
            roles=("viewer", "host", "chain"),
            watchtime_recent=[],
            watch_tracking_enabled=watch_tracking_enabled,
            watch_record_url=watch_record_url,
            record_session_enabled=_session_record_enabled(session_obj),
            webrtc_ice_config=_safe_webrtc_ice_config(),
            live_session_endpoints=endpoints,
        )
    except Exception as exc:
        current_app.logger.exception("live_session_view failed for %s: %s", session_id, exc)
        flash("Live session page had a loading error — retrying with safe mode.", "warning")
        return render_template(
            "live_session_view.html",
            live_session=session_obj,
            user=current_user,
            user_status=session.get("user_status", "guest"),
            title=f"🎥 MusicChain - {session_obj.title} 🎥",
            is_host=(session_obj.host_id == current_user.id),
            recording_download=_recording_download_context(session_obj),
            host_user=User.query.get(session_obj.host_id),
            live_sessions=[],
            selected_session=_session_with_host(session_obj),
            sia_recent_interactions=[],
            sia_totals={},
            sia_breakdown={},
            sia_points_total=0.0,
            tokens=("mccc", "fuel", "gas"),
            roles=("viewer", "host", "chain"),
            watchtime_recent=[],
            watch_tracking_enabled=False,
            watch_record_url=None,
            record_session_enabled=False,
            webrtc_ice_config=_safe_webrtc_ice_config(),
            live_session_endpoints=_live_session_endpoint_urls(session_obj.id),
        )


@live_pages_bp.route("/live_session/<int:session_id>", endpoint="live_session_redirect")
@login_required
def live_session_redirect(session_id):
    session_obj = LiveSession.query.get(session_id)
    if not session_obj:
        flash("Live session not found", "error")
        return redirect(_url("live_session_discovery_new"))
    if session_obj.host_id == current_user.id:
        return redirect(_url("live_session_host", session_id=session_id))
    return redirect(_url("live_session_view", session_id=session_id))


@live_pages_bp.route("/live_session/<int:session_id>/host", endpoint="live_session_host")
@login_required
def live_session_host(session_id):
    return redirect(_url("live_session_view", session_id=session_id))


@live_pages_bp.route("/live_session_discovery", endpoint="live_session_discovery_new")
@live_pages_bp.route("/live_session_discovery/<genre>")
@login_required
def live_session_discovery_new(genre=None):
    """Browse active live sessions."""
    now = _now()
    user = current_user
    user_status = session.get("user_status", "guest")
    session_type_filter = genre or request.args.get("genre")

    query = LiveSession.query.filter(
        LiveSession.is_active.is_(True),
        LiveSession.start_time <= now,
    )
    if session_type_filter:
        query = query.filter(LiveSession.session_type == session_type_filter)

    live_sessions = []
    for session_obj in query.order_by(LiveSession.viewers_count.desc()).all():
        live_sessions.append(_session_with_host(session_obj))

    trending_sessions = live_sessions[:5]

    session_types = (
        db.session.query(LiveSession.session_type)
        .filter(LiveSession.is_active.is_(True), LiveSession.session_type.isnot(None))
        .distinct()
        .all()
    )
    genres = []
    for (session_type,) in session_types:
        if not session_type:
            continue
        stats = (
            db.session.query(
                func.count(LiveSession.id).label("session_count"),
                func.sum(LiveSession.viewers_count).label("total_viewers"),
            )
            .filter(
                LiveSession.session_type == session_type,
                LiveSession.is_active.is_(True),
            )
            .first()
        )
        genres.append(
            {
                "name": session_type.title(),
                "value": session_type,
                "session_count": stats.session_count or 0,
                "total_viewers": stats.total_viewers or 0,
            }
        )
    genres.sort(key=lambda x: x["total_viewers"], reverse=True)

    title = "🧭✨ MusicChain - Live Session Discovery ✨🧭"
    return render_template(
        "live_session_discovery.html",
        user=user,
        user_status=user_status,
        live_sessions=live_sessions,
        trending_sessions=trending_sessions,
        genres=genres,
        current_genre=session_type_filter,
        title=title,
    )


@live_pages_bp.route("/live_session_create_discovery", methods=["GET", "POST"], endpoint="live_session_create_discovery")
@live_pages_bp.route("/live_session_create_new", methods=["GET", "POST"], endpoint="live_session_create_new")
@login_required
def live_session_create_new():
    if request.method == "POST":
        return _process_live_session_create()
    try:
        return _render_live_session_create_page()
    except Exception as exc:
        current_app.logger.exception("live_session_create_new GET failed: %s", exc)
        flash("Could not load the live session page. Please try again.", "danger")
        return redirect(_url("live_session"))


@live_pages_bp.route("/live_session_manage", endpoint="live_session_manage_new")
@login_required
def live_session_manage_new():
    user_sessions = (
        LiveSession.query.filter_by(host_id=current_user.id)
        .order_by(LiveSession.start_time.desc())
        .all()
    )
    live_sessions = _active_sessions_with_hosts()
    host_active = (
        LiveSession.query.filter_by(host_id=current_user.id, is_active=True)
        .order_by(LiveSession.start_time.desc())
        .first()
    )
    selected_session = _session_with_host(host_active) if host_active else None
    title = "⚙️ MusicChain - Manage Live Sessions ⚙️"
    download_info_by_session = {}
    for user_session in user_sessions:
        info = _recording_download_context(user_session)
        if info["available"]:
            download_info_by_session[user_session.id] = info
    return render_template(
        "live_session_manage.html",
        user=current_user,
        user_status=session.get("user_status", "guest"),
        user_sessions=user_sessions,
        download_info_by_session=download_info_by_session,
        live_sessions=live_sessions,
        selected_session=selected_session,
        title=title,
    )


@live_pages_bp.route("/live_session_active", endpoint="live_session_active_new")
@login_required
def live_session_active_new():
    """Active live sessions page — only currently live sessions."""
    now = _now()
    user = current_user
    user_status = session.get("user_status", "guest")

    active_sessions = (
        db.session.query(LiveSession, User)
        .join(User, LiveSession.host_id == User.id)
        .filter(
            LiveSession.is_active.is_(True),
            LiveSession.start_time <= now,
        )
        .order_by(LiveSession.viewers_count.desc())
        .all()
    )

    total_live_sessions = len(active_sessions)
    total_viewers = sum(ls.viewers_count or 0 for ls, _host in active_sessions)
    total_chat_messages = 0
    total_tips = 0

    title = "🔴🎥 MusicChain - Active Live Sessions 🎥🔴"
    sessions = _active_session_cards(active_sessions)
    return render_template(
        "live_session_active.html",
        user=user,
        user_status=user_status,
        active_sessions=active_sessions,
        sessions=sessions,
        total_live_sessions=total_live_sessions,
        total_viewers=total_viewers,
        total_chat_messages=total_chat_messages,
        total_tips=total_tips,
        title=title,
    )


@live_pages_bp.route("/live_session_settings", endpoint="live_session_settings_new")
@login_required
def live_session_settings_new():
    """Live session settings."""
    user = current_user
    user_status = session.get("user_status", "guest")
    title = "⚙️ MusicChain - Live Session Settings ⚙️"
    return render_template(
        "live_session_settings.html",
        user=user,
        user_status=user_status,
        title=title,
    )


@live_pages_bp.route("/live-session/create", methods=["GET", "POST"], endpoint="live_session_create")
@login_required
def live_session_create():
    """Legacy create path — GET redirects to new form; POST uses monolith form handler."""
    if request.method == "GET":
        return redirect(_url("live_session_create_new"))
    return _process_live_session_create()


@live_pages_bp.route("/hls/<int:session_id>/<path:filename>", endpoint="live_hls_asset")
def live_hls_asset(session_id, filename):
    """Serve HLS playlists/segments from local disk (nginx-rtmp fallback)."""
    hls_root = current_app.config.get("HLS_STORAGE_ROOT") or os.getenv(
        "HLS_STORAGE_ROOT", "/var/www/hls"
    )
    root_real = os.path.realpath(hls_root)
    session_dir = os.path.realpath(os.path.join(hls_root, str(session_id)))
    if not session_dir.startswith(root_real + os.sep):
        abort(403)

    file_path = os.path.realpath(os.path.join(session_dir, filename))
    if not file_path.startswith(session_dir + os.sep) and file_path != session_dir:
        abort(403)
    if not os.path.isfile(file_path):
        abort(404)

    if filename.endswith(".m3u8"):
        mimetype = "application/vnd.apple.mpegurl"
    elif filename.endswith(".ts"):
        mimetype = "video/mp2t"
    else:
        mimetype = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    return send_file(file_path, mimetype=mimetype)


@live_pages_bp.route("/live-session/<int:session_id>/media", endpoint="live_session_media")
@login_required
def live_session_media(session_id):
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj or not live_session_obj.media_filename:
        abort(404)
    file_path = os.path.join(_live_media_folder(), live_session_obj.media_filename)
    if not os.path.exists(file_path):
        abort(404)
    mimetype = (
        live_session_obj.media_mime
        or mimetypes.guess_type(file_path)[0]
        or "application/octet-stream"
    )
    return send_file(file_path, mimetype=mimetype)


@live_pages_bp.route(
    "/live-session/<int:session_id>/download",
    endpoint="live_session_download",
)
@login_required
def live_session_download(session_id):
    """Download a host recording within 3 days after the session ends."""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        abort(404)
    if live_session_obj.host_id != current_user.id:
        abort(403)
    availability = download_availability(live_session_obj)
    if not availability["available"]:
        abort(410 if availability["reason"] == "expired" else 409)
    file_path = recording_path(live_session_obj, current_app.config.get("LIVE_MEDIA_FOLDER"))
    if file_path is None:
        abort(404)
    mimetype = (
        live_session_obj.media_mime
        or mimetypes.guess_type(str(file_path))[0]
        or "application/octet-stream"
    )
    return send_file(
        str(file_path),
        mimetype=mimetype,
        as_attachment=True,
        download_name=download_filename(live_session_obj),
    )


@live_pages_bp.route(
    "/live-session/<int:session_id>/chat",
    methods=["POST"],
    endpoint="live_session_chat",
)
@login_required
def live_session_chat(session_id):
    """HTTP fallback for live session chat (used when Socket.IO is unavailable)."""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404
    if not live_session_obj.is_active:
        return jsonify({"success": False, "error": "Session is not active."}), 400

    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"success": False, "error": "Message cannot be empty."}), 400
    if len(message) > 500:
        return jsonify({"success": False, "error": "Message too long."}), 400

    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

    guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(current_user.id), scope="live")
    if not guardian_dec.allowed:
        return jsonify({"success": False, "error": f"Live chat restricted by I3 Guardian: {guardian_dec.reason}"}), 403

    from musicchain.security.content_moderation import check_text_safety

    msg_safe, msg_cats = check_text_safety(message, context="live_chat")
    if not msg_safe:
        from musicchain.security.security_engine_bridge import record_automated_content_block

        record_automated_content_block(
            db.session,
            user_id=int(current_user.id),
            context="live_chat",
            categories=msg_cats,
            source_path=request.path,
        )
        safe_commit(db.session)
        return jsonify({
            "success": False,
            "error": f"Message blocked by chat moderation ({', '.join(msg_cats)}).",
        }), 400

    try:
        chat_interaction = StreamInteraction(
            session_id=session_id,
            user_id=current_user.id,
            action="chat",
            metadata_json={"message": message},
            timestamp=_now(),
        )
        db.session.add(chat_interaction)
        safe_commit(db.session)

        payload = _build_chat_payload(
            session_id=session_id,
            user_id=current_user.id,
            username=current_user.username,
            message=message,
            is_host=(live_session_obj.host_id == current_user.id),
        )
        _emit_live_chat_message(payload)

        return jsonify({"success": True, "message": "Chat message sent"})
    except Exception as exc:
        current_app.logger.error("Error sending live session chat message: %s", exc)
        db.session.rollback()
        return jsonify({"success": False, "error": "Failed to send message"}), 500


def _build_chat_payload(
    *,
    session_id,
    user_id,
    username,
    message,
    is_host=False,
    is_system=False,
    action=None,
):
    return {
        "session_id": session_id,
        "user_id": user_id,
        "username": username,
        "message": message,
        "timestamp": _now().isoformat(),
        "isHost": is_host,
        "isSystem": is_system,
        "action": action,
    }


def _emit_live_chat_message(payload):
    try:
        from app import socketio

        if socketio is None:
            return
        socketio.emit(
            "chat-message",
            payload,
            room=f"live:{payload['session_id']}",
            namespace="/live-session",
        )
    except Exception as exc:
        current_app.logger.warning("Could not broadcast live chat message: %s", exc)


def _finalize_live_session_blockchain(session_obj):
    """Create host summary block when a live session ends."""
    if not session_obj:
        return None
    try:
        from live_session_blockchain import create_live_session_host_summary_block

        summary_block = create_live_session_host_summary_block(
            session_id=session_obj.id,
            host_id=session_obj.host_id,
        )
        if summary_block:
            current_app.logger.info(
                "Created live session summary block for session %s",
                session_obj.id,
            )
        else:
            current_app.logger.warning(
                "Failed to create live session summary block for session %s",
                session_obj.id,
            )
        return summary_block
    except Exception as exc:
        current_app.logger.exception(
            "Error creating live session summary block for session %s: %s",
            getattr(session_obj, "id", "?"),
            exc,
        )
        return None


@live_pages_bp.route(
    "/live-session/<int:session_id>/end",
    methods=["POST"],
    endpoint="live_session_end",
)
@login_required
def live_session_end(session_id):
    """End a live session (monolith-compatible POST handler)."""
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        flash("Live session not found", "error")
        return redirect(_url("live_session"))
    if live_session_obj.host_id != current_user.id:
        flash("Only the host can end this live session.", "warning")
        return redirect(_url("live_session"))
    if not live_session_obj.is_active:
        flash("This live session is already closed.", "info")
        return redirect(_url("live_session"))

    try:
        from live_session_economics import finalize_live_session_viewers
        finalize_live_session_viewers(session_id)
    except Exception as finalize_exc:
        current_app.logger.warning(
            "Failed to finalize viewers on session %s end: %s",
            session_id,
            finalize_exc,
        )

    live_session_obj.is_active = False
    live_session_obj.ended_at = _now()
    safe_commit(db.session)
    _finalize_live_session_blockchain(live_session_obj)
    flash("Live session ended.", "success")
    return redirect(_url("live_session"))


@live_pages_bp.route(
    "/live_session/<int:session_id>/end-broadcast",
    methods=["POST"],
    endpoint="live_session_end_broadcast",
)
@login_required
def live_session_end_broadcast(session_id):
    live_session_obj = db.session.get(LiveSession, session_id)
    if not live_session_obj:
        return jsonify({"success": False, "error": "Live session not found."}), 404
    if live_session_obj.host_id != current_user.id:
        return jsonify({"success": False, "error": "Only the host can end the broadcast."}), 403

    try:
        from live_session_economics import finalize_live_session_viewers
        finalize_live_session_viewers(session_id)
    except Exception as finalize_exc:
        current_app.logger.warning(
            "Failed to finalize viewers on session %s end-broadcast: %s",
            session_id,
            finalize_exc,
        )

    live_session_obj.is_active = False
    if hasattr(live_session_obj, "ended_at"):
        live_session_obj.ended_at = _now()

    end_interaction = StreamInteraction(
        session_id=session_id,
        user_id=current_user.id,
        action="end_broadcast",
        timestamp=_now(),
    )
    db.session.add(end_interaction)
    safe_commit(db.session)
    _finalize_live_session_blockchain(live_session_obj)
    return jsonify({"success": True, "message": "Broadcast ended successfully."})


@live_pages_bp.route(
    "/live_session/<int:session_id>/send-gift",
    methods=["POST"],
    endpoint="live_session_send_gift",
)
@login_required
def live_session_send_gift(session_id):
    session_obj = LiveSession.query.get(session_id)
    if not session_obj or not session_obj.is_active:
        return jsonify({"error": "Session not found or not active"}), 404

    try:
        data = request.get_json() or {}
        amount = float(data.get("amount", 0))
        currency = data.get("currency", "mccc")
        if amount <= 0:
            return jsonify({"error": "Invalid gift amount"}), 400

        if hasattr(session_obj, "total_tips"):
            session_obj.total_tips = (session_obj.total_tips or 0) + amount
        safe_commit(db.session)
        return jsonify(
            {
                "success": True,
                "message": f"Gift of {amount} {currency.upper()} sent successfully!",
            }
        )
    except Exception as exc:
        current_app.logger.error("Error sending gift: %s", exc)
        return jsonify({"error": "Failed to send gift"}), 500


@live_pages_bp.route(
    "/live-session/<int:session_id>/sia",
    methods=["POST"],
    endpoint="live_session_sia",
)
@login_required
def live_session_sia(session_id):
    """Legacy SIA endpoint used by live_session.js and live_session_view_simple.js."""
    from routes.live.live_session_api import process_sia_interaction_http

    data = request.get_json(silent=True) or {}
    action = data.get("action") or data.get("interaction_type")
    if not action:
        return jsonify({"success": False, "error": "No action specified"}), 400

    try:
        return process_sia_interaction_http(
            session_id,
            interaction_type=action,
            resource_type=data.get("resource_type", "MCCC"),
            amount=data.get("amount"),
            multiplier=data.get("multiplier", 1),
            message=data.get("message", ""),
            legacy_format=True,
        )
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        current_app.logger.error("Error processing legacy SIA: %s", exc)
        return jsonify({"success": False, "error": "Failed to send interaction"}), 500
