"""
Live session viewer API — /api/live_session/<id>/...

Used by static/js/live_session_interactions.js (interact, join, leave, pause, resume, economics).
"""

from __future__ import annotations

import traceback
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from functools import wraps

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required

from blockchain_models import LiveSession, LiveSessionView, LiveSessionViewerResource, User
from extensions import db
from routes.helpers.helpers_complete import safe_commit

live_session_api_bp = Blueprint(
    "live_session_api",
    __name__,
    url_prefix="/api/live_session",
)


@live_session_api_bp.route("/ice-config", methods=["GET"])
def api_live_session_ice_config():
    """STUN/TURN servers for viewer/host WebRTC (fixes NAT / TURN 701)."""
    from routes.helpers.webrtc_ice import build_rtc_configuration

    return jsonify(build_rtc_configuration())


def _api_login_required(view):
    """Return JSON 401 instead of redirecting to login."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify(
                {
                    "error": "Authentication required",
                    "message": "Please login to access this resource",
                }
            ), 401
        return view(*args, **kwargs)

    return wrapped


def _get_active_session(session_id: int):
    session_obj = LiveSession.query.get(session_id)
    if not session_obj or not session_obj.is_active:
        return None
    return session_obj


def _get_session_or_error(session_id: int):
    """Return (session, error_response) — 404 only when session row is missing."""
    session_obj = LiveSession.query.get(session_id)
    if not session_obj:
        return None, (jsonify({"error": "Session not found", "success": False}), 404)
    if not session_obj.is_active:
        return None, (
            jsonify({"error": "This live session is offline.", "success": False}),
            400,
        )
    return session_obj, None


_SIA_LABELS = {
    "love": "Send ❤️",
    "boost": "Send 🔥",
    "tip": "Send 💰",
}


def process_sia_interaction_http(
    session_id: int,
    *,
    interaction_type: str,
    resource_type: str = "MCCC",
    amount=None,
    multiplier=1,
    message: str = "",
    legacy_format: bool = False,
    custom_amount=None,
):
    """Shared HTTP handler for SIA interact endpoints."""
    from live_session_economics import (
        INTERACTION_MULTIPLIERS,
        process_interaction,
    )

    session_obj, error = _get_session_or_error(session_id)
    if error:
        return error

    if session_obj.host_id == current_user.id:
        return jsonify({"error": "Host cannot send interactions to their own session", "success": False}), 403

    interaction_type = str(interaction_type or "").lower().strip()
    if interaction_type not in ("love", "boost", "tip"):
        return jsonify({"error": "Invalid interaction type", "success": False}), 400

    if custom_amount is not None and custom_amount != "":
        try:
            amount = Decimal(str(custom_amount))
            multiplier = Decimal("1")
        except (InvalidOperation, TypeError, ValueError):
            return jsonify({"error": "Invalid custom amount", "success": False}), 400
    else:
        try:
            multiplier = Decimal(str(multiplier))
        except (InvalidOperation, TypeError, ValueError):
            multiplier = Decimal("1")

        mult_int = int(multiplier) if multiplier == multiplier.to_integral_value() else None
        if mult_int not in INTERACTION_MULTIPLIERS:
            return jsonify(
                {
                    "error": "Invalid multiplier. Use 1, 3, 5, 8, 13 or provide custom_amount",
                    "success": False,
                }
            ), 400

    parsed_amount = None
    if amount is not None and amount != "":
        try:
            parsed_amount = Decimal(str(amount))
            multiplier = Decimal("1")
        except (InvalidOperation, TypeError, ValueError):
            return jsonify({"error": "Invalid amount", "success": False}), 400

    try:
        result = process_interaction(
            session_id=session_id,
            user_id=current_user.id,
            interaction_type=interaction_type,
            resource_type=resource_type,
            amount=parsed_amount,
            multiplier=multiplier,
            message=message,
        )
    except ValueError as exc:
        return jsonify(
            {"error": str(exc), "success": False, "requires_resources": True}
        ), 400

    if result:
        try:
            from routes.helpers.play_notifications import notify_live_interaction

            if notify_live_interaction(
                sender=current_user,
                live_session=session_obj,
                interaction_type=interaction_type,
                multiplier=multiplier,
                custom_message=message,
            ):
                safe_commit(db.session)
        except Exception:
            current_app.logger.debug("live interaction notification skipped", exc_info=True)

        try:
            import sys
            app_mod = sys.modules.get("app")
            if app_mod and hasattr(app_mod, "refresh_live_scoreboard_snapshot"):
                app_mod.refresh_live_scoreboard_snapshot()
        except Exception:
            current_app.logger.debug("live scoreboard snapshot refresh skipped", exc_info=True)

        if legacy_format:
            from live_session_economics import sia_points_for

            return jsonify(
                {
                    "success": True,
                    "message": f"{interaction_type.capitalize()} sent successfully!",
                    "action": interaction_type,
                    "label": _SIA_LABELS.get(interaction_type, interaction_type.title()),
                    "viewers_count": session_obj.viewers_count or 0,
                    "points": sia_points_for(interaction_type, multiplier),
                }
            )
        return jsonify(
            {
                "success": True,
                "message": f"{interaction_type.title()} sent successfully!",
                "blockchain_block": True,
            }
        )

    return jsonify(
        {
            "error": "Failed to process interaction - insufficient balance or system error",
            "success": False,
        }
    ), 400


@live_session_api_bp.route("/<int:session_id>/interact", methods=["POST"])
@_api_login_required
def api_live_session_interact(session_id):
    """Process viewer SIA interactions (love, boost, tip)."""
    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

    guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(current_user.id), scope="live")
    if not guardian_dec.allowed:
        return jsonify({"error": f"Live restricted by I3 Guardian: {guardian_dec.reason}", "success": False}), 403

    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({"error": "No JSON data received", "success": False}), 400

        interaction_type = data.get("interaction_type") or data.get("action")
        if not interaction_type:
            return jsonify({"error": "Interaction type is required", "success": False}), 400

        return process_sia_interaction_http(
            session_id,
            interaction_type=interaction_type,
            resource_type=data.get("resource_type", "MCCC"),
            amount=data.get("amount"),
            custom_amount=data.get("custom_amount"),
            multiplier=data.get("multiplier", 1),
            message=data.get("message", ""),
            legacy_format=False,
        )

    except ValueError as exc:
        return jsonify({"error": str(exc), "success": False, "requires_resources": True}), 400
    except Exception as exc:
        current_app.logger.error("Error processing live session interaction: %s", exc)
        current_app.logger.error(traceback.format_exc())
        return jsonify({"error": f"Failed to process interaction: {exc}", "success": False}), 500


@live_session_api_bp.route("/<int:session_id>/viewer/join", methods=["POST"])
@login_required
def api_live_session_viewer_join(session_id):
    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed
    from live_session_economics import initialize_viewer_resources, update_host_resources

    guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(current_user.id), scope="live")
    if not guardian_dec.allowed:
        return jsonify({"error": f"Live restricted by I3 Guardian: {guardian_dec.reason}"}), 403

    session_obj = _get_active_session(session_id)
    if not session_obj:
        return jsonify({"error": "Session not found or not active"}), 404

    try:
        is_host = session_obj.host_id == current_user.id
        viewer_resource = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            user_id=current_user.id,
        ).first()

        if not viewer_resource:
            viewer_resource = initialize_viewer_resources(
                session_id, current_user.id, is_host
            )
        elif hasattr(viewer_resource, "is_active") and not viewer_resource.is_active:
            viewer_resource.is_active = True
            if hasattr(viewer_resource, "current_session_start"):
                viewer_resource.current_session_start = datetime.now(timezone.utc)

        if not is_host:
            update_host_resources(session_id)

        safe_commit(db.session)

        return jsonify(
            {
                "success": True,
                "message": "Joined session successfully",
                "viewer_id": current_user.id,
                "session_id": session_id,
                "is_host": is_host,
                "resource_tracking": True,
                "viewers_count": LiveSessionView.query.filter_by(session_id=session_id).count(),
            }
        )
    except Exception as exc:
        current_app.logger.error("Error joining live session: %s", exc)
        return jsonify({"error": "Failed to join session"}), 500


def _notify_live_watch_deltas(session_obj, resource_deltas) -> None:
    if not session_obj or not resource_deltas:
        return
    if not any(abs(float(resource_deltas.get(k, 0) or 0)) > 0 for k in ("mccc", "fuel", "gas")):
        return
    try:
        from routes.helpers.play_notifications import notify_live_watch_play

        notify_live_watch_play(
            viewer=current_user,
            live_session=session_obj,
            viewer_rewards=resource_deltas,
        )
    except Exception:
        current_app.logger.debug("live watch delta notification skipped", exc_info=True)


@live_session_api_bp.route("/<int:session_id>/viewer/leave", methods=["POST"])
@login_required
def api_live_session_viewer_leave(session_id):
    from live_session_economics import (
        update_host_resources,
        update_viewer_resources,
    )

    try:
        resource_deltas = update_viewer_resources(
            session_id=session_id,
            user_id=current_user.id,
            is_disconnect=True,
            create_block=True,
        )

        session_obj = LiveSession.query.get(session_id)
        if session_obj and session_obj.host_id != current_user.id:
            update_host_resources(session_id)

        _notify_live_watch_deltas(session_obj, resource_deltas)
        safe_commit(db.session)

        return jsonify(
            {
                "success": True,
                "message": "Left session successfully",
                "resource_deltas": {
                    "mccc": float(resource_deltas.get("mccc", 0)),
                    "fuel": float(resource_deltas.get("fuel", 0)),
                    "gas": float(resource_deltas.get("gas", 0)),
                },
                "resources_settled": bool(resource_deltas.get("mccc")),
            }
        )
    except Exception as exc:
        current_app.logger.error("Error leaving live session: %s", exc)
        return jsonify({"error": "Failed to leave session"}), 500


@live_session_api_bp.route("/<int:session_id>/viewer/pause", methods=["POST"])
@login_required
def api_live_session_viewer_pause(session_id):
    from live_session_economics import update_viewer_resources

    try:
        resource_deltas = update_viewer_resources(
            session_id=session_id,
            user_id=current_user.id,
            is_pause=True,
            create_block=True,
        )
        _notify_live_watch_deltas(LiveSession.query.get(session_id), resource_deltas)
        safe_commit(db.session)
        return jsonify(
            {
                "success": True,
                "message": "Stream paused",
                "resource_deltas": {
                    "mccc": float(resource_deltas.get("mccc", 0)),
                    "fuel": float(resource_deltas.get("fuel", 0)),
                    "gas": float(resource_deltas.get("gas", 0)),
                },
            }
        )
    except Exception as exc:
        current_app.logger.error("Error pausing live session stream: %s", exc)
        return jsonify({"error": "Failed to pause stream"}), 500


@live_session_api_bp.route("/<int:session_id>/viewer/resume", methods=["POST"])
@login_required
def api_live_session_viewer_resume(session_id):
    try:
        viewer_resource = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            user_id=current_user.id,
        ).first()

        if viewer_resource and getattr(viewer_resource, "is_paused", False):
            viewer_resource.is_paused = False
            if hasattr(viewer_resource, "current_session_start"):
                viewer_resource.current_session_start = datetime.now(timezone.utc)

        safe_commit(db.session)
        return jsonify({"success": True, "message": "Stream resumed"})
    except Exception as exc:
        current_app.logger.error("Error resuming live session stream: %s", exc)
        return jsonify({"error": "Failed to resume stream"}), 500


def _empty_economics(session_id: int, session_active: bool = False) -> dict:
    return {
        "session_id": session_id,
        "current_viewers": 0,
        "total_viewers": 0,
        "total_mccc_generated": 0.0,
        "total_fuel_generated": 0.0,
        "total_gas_generated": 0.0,
        "avg_mccc_rate": 0.0,
        "avg_fuel_rate": 0.0,
        "avg_gas_rate": 0.0,
        "session_active": session_active,
    }


def _empty_user_resources(is_host: bool = False) -> dict:
    rates = (
        {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131}
        if is_host
        else {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003}
    )
    return {
        "is_active": False,
        "accumulated_mccc": 0,
        "accumulated_fuel": 0,
        "accumulated_gas": 0,
        "current_rates": rates,
        "is_host": is_host,
    }


def _fetch_live_session_economics(session_id: int, session_active: bool) -> dict:
    """Session-level economics for API + hub."""
    try:
        from live_session_economics import get_session_economics_summary

        summary = get_session_economics_summary(session_id)
        if summary:
            return summary
    except Exception as exc:
        current_app.logger.warning("economics summary unavailable: %s", exc)
    return _empty_economics(session_id, session_active)


def _fetch_user_resource_snapshot(session_id: int, user_id: int, is_host: bool) -> dict:
    """Per-user resource row for API."""
    try:
        from live_session_economics import get_viewer_resource_status

        snapshot = get_viewer_resource_status(session_id, user_id)
        if snapshot:
            snapshot.setdefault("is_host", is_host)
            return snapshot
    except Exception as exc:
        current_app.logger.warning("viewer resource snapshot unavailable: %s", exc)
    return _empty_user_resources(is_host)


@live_session_api_bp.route("/<int:session_id>/economics", methods=["GET"])
@_api_login_required
def api_live_session_economics(session_id):
    session_obj = LiveSession.query.get(session_id)
    if not session_obj:
        return jsonify({"success": False, "error": "Session not found"}), 404

    is_host = session_obj.host_id == current_user.id
    session_active = bool(getattr(session_obj, "is_active", False))
    empty_economics = _empty_economics(session_id, session_active)
    empty_user_resources = _empty_user_resources(is_host)

    try:
        session_summary = _fetch_live_session_economics(session_id, session_active)
        user_resources = _fetch_user_resource_snapshot(session_id, current_user.id, is_host)
        host_resources = None
        if is_host:
            host_resources = {
                "host_mccc_earned": user_resources.get("accumulated_mccc", 0),
                "host_fuel_earned": user_resources.get("accumulated_fuel", 0),
                "host_gas_spent": abs(float(user_resources.get("accumulated_gas", 0) or 0)),
            }

        return jsonify(
            {
                "success": True,
                "economics": session_summary or empty_economics,
                "user_resources": user_resources or empty_user_resources,
                "user_balances": {
                    "mccc": float(getattr(current_user, "mccc_balance", 0) or 0),
                    "fuel": float(getattr(current_user, "fuel_balance", 0) or 0),
                    "gas": float(getattr(current_user, "gas_balance", 0) or 0),
                },
                "is_host": is_host,
                "host_resources": host_resources,
            }
        )
    except Exception as exc:
        current_app.logger.exception("Error fetching live session economics: %s", exc)
        return jsonify(
            {
                "success": True,
                "economics": empty_economics,
                "user_resources": empty_user_resources,
                "user_balances": {
                    "mccc": float(getattr(current_user, "mccc_balance", 0) or 0),
                    "fuel": float(getattr(current_user, "fuel_balance", 0) or 0),
                    "gas": float(getattr(current_user, "gas_balance", 0) or 0),
                },
                "is_host": is_host,
                "host_resources": None,
                "degraded": True,
                "error": str(exc),
            }
        )


def register_live_session_api_routes(app):
    if live_session_api_bp.name not in app.blueprints:
        app.register_blueprint(live_session_api_bp)
        app.logger.info("✅ Live session API routes registered at /api/live_session")
