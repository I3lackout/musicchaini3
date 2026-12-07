"""Platform refresh continuity — restore resources after DB reset."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from extensions import db
from blockchain_models import User
from musicchain.continuity.invite_prompt import (
    apply_inviter_code,
    invite_prompt_status,
    merge_invite_prompt_into_status,
    skip_invite_prompt,
)
from musicchain.continuity.restore import apply_continuity_restore, continuity_status_for_user
from musicchain.platform_version import PLATFORM_VERSION, PLATFORM_VERSION_LABEL

try:
    from musicchain.continuity.freebie_policy import CONTINUITY_BUILD
except ImportError:
    CONTINUITY_BUILD = "unknown"

continuity_bp = Blueprint("continuity", __name__)


@continuity_bp.route("/api/continuity/ping", methods=["GET"])
def continuity_ping():
    """Deploy check — confirms Python continuity modules (not only static JS)."""
    try:
        from musicchain.continuity.claim_followup import apply_pending_followups

        has_followup = callable(apply_pending_followups)
    except ImportError:
        has_followup = False
    return jsonify(
        {
            "ok": has_followup,
            "continuity_build": CONTINUITY_BUILD,
            "platform_version": PLATFORM_VERSION,
            "has_claim_followup": has_followup,
        }
    )


@continuity_bp.route("/api/continuity/status", methods=["GET"])
@login_required
def continuity_status_api():
    user = db.session.get(User, current_user.id) or current_user
    status = continuity_status_for_user(user, session=db.session)
    status["current_platform_version"] = PLATFORM_VERSION
    status["current_platform_version_label"] = PLATFORM_VERSION_LABEL
    status["continuity_build"] = CONTINUITY_BUILD
    status = merge_invite_prompt_into_status(status, db.session, user)
    return jsonify(status)


@continuity_bp.route("/api/continuity/restore", methods=["POST"])
@login_required
def continuity_restore_api():
    user = db.session.get(User, current_user.id) or current_user
    try:
        result = apply_continuity_restore(db.session, user)
        code = 200 if result.get("success") else 400
        return jsonify(result), code
    except Exception as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500


@continuity_bp.route("/api/continuity/invite", methods=["POST"])
@login_required
def continuity_invite_api():
    """Link inviter within 72h after claim (username or MC-XXXXX)."""
    user = db.session.get(User, current_user.id) or current_user
    payload = request.get_json(silent=True) or {}

    if payload.get("skip"):
        skip_invite_prompt(user)
        db.session.commit()
        return jsonify({"success": True, "skipped": True})

    code = (payload.get("code") or payload.get("username") or "").strip()
    try:
        result = apply_inviter_code(db.session, user, code)
        if result.get("success"):
            db.session.commit()
            result["invite_prompt"] = invite_prompt_status(db.session, user)
            return jsonify(result), 200
        db.session.rollback()
        return jsonify(result), 400
    except Exception as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500


def register_continuity_routes(app):
    if continuity_bp.name in app.blueprints:
        return
    app.register_blueprint(continuity_bp)
