"""
Socket.IO handlers for live session chat and room membership.

Ported from app_monolith — required after modular route split (handlers were not
registered in app_clean).
"""

from __future__ import annotations

import time
from datetime import datetime

from flask import request, current_app
from flask_login import current_user
from flask_socketio import emit, join_room, leave_room

from blockchain_models import LiveSession, StreamInteraction, User
from extensions import db
from routes.helpers.helpers_complete import safe_commit

LIVE_NAMESPACE = "/live-session"
_host_sid_by_session: dict[str, str] = {}
_viewer_ready_cooldown: dict[tuple[str, str], float] = {}


def _now():
    return datetime.utcnow()


def _live_room(session_id) -> str:
    return f"live:{session_id}"


def _normalize_session_id(data) -> str:
    raw = data.get("sessionId") if isinstance(data, dict) else data
    if raw in (None, ""):
        raw = data.get("session_id") if isinstance(data, dict) else None
    return str(raw or "").strip()


def _session_id_from_room_id(room_id) -> str | None:
    if room_id in (None, ""):
        return None
    room_id = str(room_id)
    if room_id.startswith("live:"):
        return room_id.split(":", 1)[1] or None
    if room_id.isdigit():
        return room_id
    return None


def _host_sid(session_id) -> str | None:
    return _host_sid_by_session.get(str(session_id))


def _resolve_user(data):
    """Return (user_id, username) strictly from verified session / current_user."""
    if current_user and getattr(current_user, "is_authenticated", False) and not getattr(current_user, "is_deleted", False):
        return current_user.id, current_user.username
    return None, "Anonymous"


def _persist_chat_message(session_id, user_id, message):
    if user_id is None:
        return None
    row = StreamInteraction(
        session_id=int(session_id),
        user_id=int(user_id),
        action="chat",
        metadata_json={"message": message},
        timestamp=_now(),
    )
    db.session.add(row)
    safe_commit(db.session)
    return int(row.id) if getattr(row, "id", None) else None


def register_live_session_socket_handlers(socketio) -> None:
    """Register /live-session namespace handlers on the app Socket.IO instance."""
    if socketio is None:
        return

    @socketio.on("connect", namespace=LIVE_NAMESPACE)
    def _live_connect():
        return True

    @socketio.on("disconnect", namespace=LIVE_NAMESPACE)
    def _live_disconnect():
        stale = [sid for sid, host_sid in _host_sid_by_session.items() if host_sid == request.sid]
        for session_id in stale:
            _host_sid_by_session.pop(session_id, None)

    @socketio.on("join_live_session", namespace=LIVE_NAMESPACE)
    def handle_join_live_session(data):
        data = data or {}
        session_id = str(data.get("sessionId") or data.get("session_id") or "").strip()
        if not session_id:
            return {"ok": False, "error": "missing session_id"}

        session_obj = LiveSession.query.get(int(session_id))
        if not session_obj:
            return {"ok": False, "error": "session_not_found"}
        if not session_obj.is_active:
            return {"ok": False, "error": "session_not_active"}

        role = "viewer"
        display_name = "Viewer"
        is_host = False

        if current_user and getattr(current_user, "is_authenticated", False) and not getattr(current_user, "is_deleted", False):
            display_name = current_user.username
            if session_obj.host_id == current_user.id:
                role = "host"
                is_host = True

        if display_name in ("Viewer", "Host"):
            display_name = f"{display_name}-{request.sid[:5]}"

        room = _live_room(session_id)
        join_room(room)

        if is_host:
            _host_sid_by_session[session_id] = request.sid
            emit(
                "host_joined",
                {
                    "host_sid": request.sid,
                    "host_name": display_name,
                    "session_id": int(session_id),
                },
                room=room,
                namespace=LIVE_NAMESPACE,
            )

        emit(
            "user_joined",
            {
                "sid": request.sid,
                "role": role,
                "display_name": display_name,
                "username": display_name,
            },
            room=room,
            namespace=LIVE_NAMESPACE,
        )

        return {
            "ok": True,
            "room": room,
            "sid": request.sid,
            "role": role,
            "display_name": display_name,
        }

    @socketio.on("leave-session", namespace=LIVE_NAMESPACE)
    def handle_leave_session(data):
        data = data or {}
        session_id = data.get("session_id")
        if not session_id:
            return
        leave_room(_live_room(session_id))

    @socketio.on("chat-message", namespace=LIVE_NAMESPACE)
    def handle_chat_message(data):
        data = data or {}
        session_id = data.get("session_id")
        message = (data.get("message") or "").strip()
        if not session_id or not message:
            return

        user_id, username = _resolve_user(data)
        if user_id is not None:
            from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

            guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(user_id), scope="live")
            if not guardian_dec.allowed:
                emit("chat-moderated", {"error": f"Live chat restricted by I3 Guardian: {guardian_dec.reason}"})
                return

        from musicchain.security.content_moderation import check_text_safety

        msg_safe, msg_cats = check_text_safety(message, context="live_chat")
        if not msg_safe:
            from musicchain.security.security_engine_bridge import record_automated_content_block

            record_automated_content_block(
                db.session,
                user_id=user_id,
                context="live_chat",
                categories=msg_cats,
                source_path="/socket/live-session/chat-message",
            )
            safe_commit(db.session)
            emit("chat-moderated", {"error": f"Message blocked by chat moderation ({', '.join(msg_cats)})."})
            return

        session_obj = LiveSession.query.get(int(session_id))
        if not session_obj or not session_obj.is_active:
            return

        is_host = user_id is not None and session_obj.host_id == user_id

        try:
            chat_id = _persist_chat_message(session_id, user_id, message)
        except Exception as exc:
            db.session.rollback()
            from flask import current_app

            current_app.logger.error("Live chat persist failed: %s", exc)
            return

        emit(
            "chat-message",
            {
                "id": chat_id,
                "session_id": int(session_id),
                "user_id": user_id,
                "username": username,
                "message": message,
                "timestamp": _now().isoformat(),
                "isHost": is_host,
                "isSystem": bool(data.get("isSystem", False)),
                "action": data.get("action"),
            },
            room=_live_room(session_id),
            namespace=LIVE_NAMESPACE,
        )

    @socketio.on("ping_ack", namespace=LIVE_NAMESPACE)
    def handle_ping_ack(data):
        return {"ok": True, "sid": request.sid, "ns": LIVE_NAMESPACE}

    @socketio.on("viewer_ready", namespace=LIVE_NAMESPACE)
    def handle_viewer_ready(data):
        data = data or {}
        session_id = _normalize_session_id(data)
        if not session_id:
            return {"ok": False, "error": "missing session_id"}

        room = _live_room(session_id)
        key = (session_id, request.sid)
        now = time.time()
        last = _viewer_ready_cooldown.get(key, 0)
        if now - last < 8:
            return {"ok": True, "deduped": True}
        _viewer_ready_cooldown[key] = now

        host_sid = _host_sid(session_id)
        payload = {"viewer_sid": request.sid}
        if host_sid:
            emit("viewer_joined", payload, to=host_sid, namespace=LIVE_NAMESPACE)
        else:
            emit("viewer_joined", payload, room=room, namespace=LIVE_NAMESPACE)
        return {"ok": True}

    def _forward_viewer_request_offer(data):
        data = data or {}
        session_id = _normalize_session_id(data)
        if not session_id:
            return {"ok": False, "error": "missing session_id"}
        current_app.logger.info("📡 viewer_request_offer received from %s for session %s", request.sid, session_id)

        host_sid = _host_sid(session_id)
        if not host_sid:
            return {"ok": False, "error": "no_host"}

        emit(
            "viewer_request_offer",
            {"viewer_sid": request.sid, "session_id": session_id},
            to=host_sid,
            namespace=LIVE_NAMESPACE,
        )
        return {"ok": True, "host_sid": host_sid}

    @socketio.on("viewer_request_offer", namespace=LIVE_NAMESPACE)
    def handle_viewer_request_offer(data):
        return _forward_viewer_request_offer(data)

    @socketio.on("request_stream", namespace=LIVE_NAMESPACE)
    def handle_request_stream(data):
        return _forward_viewer_request_offer(data)

    @socketio.on("viewer_request_screen_share", namespace=LIVE_NAMESPACE)
    def handle_viewer_request_screen_share(data):
        data = data or {}
        session_id = _normalize_session_id(data)
        if not session_id:
            return {"ok": False, "error": "missing session_id"}

        host_sid = _host_sid(session_id)
        if not host_sid:
            return {"ok": False, "error": "no_host"}

        emit(
            "viewer_request_screen_share",
            {
                "viewerSid": request.sid,
                "viewer_sid": request.sid,
                "session_id": session_id,
            },
            to=host_sid,
            namespace=LIVE_NAMESPACE,
        )
        return {"ok": True, "host_sid": host_sid}

    @socketio.on("host_ready", namespace=LIVE_NAMESPACE)
    def handle_host_ready(data):
        data = data or {}
        session_id = _normalize_session_id(data)
        if not session_id:
            return {"ok": False, "error": "missing session_id"}

        emit(
            "host_ready",
            {
                "session_id": session_id,
                "stream_info": data.get("stream_info", {}),
                "timestamp": _now().isoformat(),
            },
            room=_live_room(session_id),
            namespace=LIVE_NAMESPACE,
        )
        return {"ok": True}

    @socketio.on("host_offer", namespace=LIVE_NAMESPACE)
    def handle_host_offer(data):
        data = data or {}
        viewer_sid = data.get("viewer_sid")
        offer = data.get("offer")
        session_id = _normalize_session_id(data)
        if not viewer_sid or not offer:
            return {"ok": False, "error": "missing_required_data"}
        current_app.logger.info("🎯 host_offer from %s to viewer %s for session %s", request.sid, viewer_sid, session_id)

        emit(
            "host_offer",
            {
                "offer": offer,
                "session_id": session_id,
                "from_host": True,
                "fromSid": request.sid,
                "mediaType": data.get("mediaType"),
            },
            to=viewer_sid,
            namespace=LIVE_NAMESPACE,
        )
        emit(
            "webrtc-offer",
            {
                "toSid": viewer_sid,
                "fromSid": request.sid,
                "roomId": _live_room(session_id) if session_id else None,
                "offer": offer,
            },
            to=viewer_sid,
            namespace=LIVE_NAMESPACE,
        )
        return {"ok": True}

    @socketio.on("viewer_answer", namespace=LIVE_NAMESPACE)
    def handle_viewer_answer(data):
        data = data or {}
        session_id = _normalize_session_id(data)
        answer = data.get("answer")
        if not session_id or not answer:
            return {"ok": False, "error": "missing_required_data"}

        host_sid = _host_sid(session_id)
        if not host_sid:
            return {"ok": False, "error": "no_host"}

        emit(
            "viewer_answer",
            {
                "answer": answer,
                "viewer_sid": request.sid,
                "session_id": session_id,
            },
            to=host_sid,
            namespace=LIVE_NAMESPACE,
        )
        return {"ok": True}

    @socketio.on("ice_candidate", namespace=LIVE_NAMESPACE)
    def handle_ice_candidate(data):
        data = data or {}
        session_id = _normalize_session_id(data)
        candidate = data.get("candidate")
        target_sid = data.get("target_sid")
        if not candidate:
            return {"ok": False, "error": "missing_candidate"}

        if target_sid == "host":
            target_sid = _host_sid(session_id)
            if not target_sid:
                return {"ok": False, "error": "no_host"}
        elif not target_sid:
            return {"ok": False, "error": "missing_target_sid"}

        payload = {
            "candidate": candidate,
            "sender_sid": request.sid,
            "session_id": session_id,
        }
        emit("ice_candidate", payload, to=target_sid, namespace=LIVE_NAMESPACE)
        emit(
            "webrtc-ice",
            {
                "toSid": target_sid,
                "fromSid": request.sid,
                "roomId": _live_room(session_id) if session_id else None,
                "candidate": candidate,
            },
            to=target_sid,
            namespace=LIVE_NAMESPACE,
        )
        return {"ok": True}

    @socketio.on("webrtc-offer", namespace=LIVE_NAMESPACE)
    def handle_webrtc_offer(data):
        data = data or {}
        room = data.get("roomId")
        to_sid = data.get("toSid")
        if to_sid == "all" and room:
            emit("webrtc-offer", data, room=room, include_self=False, namespace=LIVE_NAMESPACE)
        elif to_sid:
            emit("webrtc-offer", data, to=to_sid, namespace=LIVE_NAMESPACE)

    @socketio.on("webrtc-answer", namespace=LIVE_NAMESPACE)
    def handle_webrtc_answer(data):
        data = data or {}
        to_sid = data.get("toSid")
        if to_sid:
            emit("webrtc-answer", data, to=to_sid, namespace=LIVE_NAMESPACE)

    @socketio.on("webrtc-ice", namespace=LIVE_NAMESPACE)
    def handle_webrtc_ice(data):
        data = data or {}
        room = data.get("roomId")
        to_sid = data.get("toSid")
        if to_sid == "all" and room:
            emit("webrtc-ice", data, room=room, include_self=False, namespace=LIVE_NAMESPACE)
        elif to_sid:
            emit("webrtc-ice", data, to=to_sid, namespace=LIVE_NAMESPACE)

    def _update_pipeline_status(room_id, *, active: bool):
        session_id = _session_id_from_room_id(room_id)
        if not session_id:
            return
        try:
            session_obj = LiveSession.query.get(int(session_id))
            if not session_obj:
                return
            session_obj.is_live = active
            session_obj.pipeline_status = "active" if active else "deactivated"
            safe_commit(db.session)
            if active:
                try:
                    from routes.helpers.creator_alerts import notify_creator_live_session

                    host = User.query.get(session_obj.host_id)
                    if host:
                        notify_creator_live_session(host, session_obj, went_live=True)
                except Exception as alert_exc:
                    from flask import current_app

                    current_app.logger.warning(
                        "Live-on-air follower alerts skipped: %s", alert_exc
                    )
        except Exception as exc:
            db.session.rollback()
            from flask import current_app

            current_app.logger.warning("Failed to update live pipeline status: %s", exc)

    @socketio.on("webrtc-screen-share-started", namespace=LIVE_NAMESPACE)
    def handle_webrtc_screen_share_started(data):
        data = data or {}
        room_id = data.get("roomId")
        session_id = _session_id_from_room_id(room_id)
        _update_pipeline_status(room_id, active=True)
        emit(
            "webrtc-screen-share-started",
            {
                "userId": data.get("userId"),
                "roomId": room_id,
                "timestamp": _now().isoformat(),
            },
            room=_live_room(session_id) if session_id else room_id,
            namespace=LIVE_NAMESPACE,
        )

    @socketio.on("webrtc-screen-share-stopped", namespace=LIVE_NAMESPACE)
    def handle_webrtc_screen_share_stopped(data):
        data = data or {}
        room_id = data.get("roomId")
        session_id = _session_id_from_room_id(room_id)
        _update_pipeline_status(room_id, active=False)
        emit(
            "webrtc-screen-share-stopped",
            {
                "userId": data.get("userId"),
                "roomId": room_id,
                "timestamp": _now().isoformat(),
            },
            room=_live_room(session_id) if session_id else room_id,
            namespace=LIVE_NAMESPACE,
        )
