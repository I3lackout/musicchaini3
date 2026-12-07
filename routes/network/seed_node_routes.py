"""Seed a Node — participation-based network growth."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from musicchain.network.node_activation import (
    dashboard_payload,
    invite_code_for_user,
    invite_url_for_user,
    mobile_seed_node_status,
    try_validate_invitation,
)
from routes.helpers.helpers_complete import find_inviter_by_code, safe_commit

seed_node_bp = Blueprint("seed_node", __name__)


def _derive_community_subblocks_after_commit() -> None:
    try:
        from musicchain.network.community_reward_pipeline import try_derive_community_subblocks

        try_derive_community_subblocks()
    except Exception as exc:
        current_app.logger.debug("Community subblock derive skipped: %s", exc)


def _sync_seed_node_state(user):
    """Validate pending invitation; never take down the page on failure."""
    result = None
    try:
        result = try_validate_invitation(db.session, user)
        if result is not None:
            safe_commit(db.session)
            if result.get("state") == "validated":
                _derive_community_subblocks_after_commit()
                try:
                    import sys
                    app_mod = sys.modules.get("app")
                    if app_mod and hasattr(app_mod, "refresh_live_scoreboard_snapshot"):
                        app_mod.refresh_live_scoreboard_snapshot()
                except Exception:
                    current_app.logger.debug("Seed-node scoreboard snapshot refresh skipped", exc_info=True)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Seed-node sync failed for user %s: %s", user.id, exc)
    return result


@seed_node_bp.route("/referrals", methods=["GET"])
@seed_node_bp.route("/referrals/", methods=["GET"])
@seed_node_bp.route("/referral-grants", methods=["GET"])
@seed_node_bp.route("/referral-grants/", methods=["GET"])
@login_required
def referral_grants_page():
    """Growth Engine Phase 1 — grants paid on a friend's first discovery."""
    from musicchain.network.qualified_referral import referral_screen_payload

    try:
        payload = referral_screen_payload(db.session, current_user)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Referral screen failed: %s", exc)
        payload = {
            "invite_code": "",
            "sent": [],
            "sent_count": 0,
            "qualified_count": 0,
            "waiting_count": 0,
            "own_qualified": False,
            "grant_inviter": {"mccc": "0.05", "fuel": "0.02"},
            "grant_invitee": {"mccc": "0.03", "fuel": "0.01"},
            "error": "Referral grants are temporarily unavailable.",
        }
    share_url = invite_url_for_user(current_user, request.url_root)
    return render_template(
        "referrals.html",
        title="Discovery referrals",
        referrals=payload,
        share_url=share_url,
    )


@seed_node_bp.route("/seed-node", methods=["GET"])
@seed_node_bp.route("/seed-node/", methods=["GET"])
@seed_node_bp.route("/seed_a_node", methods=["GET"])
@seed_node_bp.route("/seed_a_node/", methods=["GET"])
def seed_a_node_redirect():
    from routes.utils.mobile_api import preserve_mobile_query_url

    return redirect(preserve_mobile_query_url("/seed-a-node"), code=302)


@seed_node_bp.route("/seed-a-node", methods=["GET"])
@seed_node_bp.route("/seed-a-node/", methods=["GET"])
@login_required
def seed_a_node_page():
    validation = _sync_seed_node_state(current_user)
    data = dashboard_payload(db.session, current_user)
    share_url = invite_url_for_user(current_user, request.url_root)
    return render_template(
        "seed_node.html",
        title="Seed a Node",
        dashboard=data,
        share_url=share_url,
        validation=validation,
    )


@seed_node_bp.route("/api/network/seed-node", methods=["GET"])
@login_required
def seed_node_api():
    validation = _sync_seed_node_state(current_user)
    payload = dashboard_payload(db.session, current_user)
    payload["share_url"] = invite_url_for_user(current_user, request.url_root)
    payload["mobile"] = mobile_seed_node_status(
        db.session, current_user, request.url_root
    )
    if validation:
        payload["validation"] = validation
    from routes.utils.mobile_api import is_mobile_api_request, json_with_session

    if is_mobile_api_request():
        return json_with_session(payload)
    return jsonify(payload)


@seed_node_bp.route("/api/network/validate", methods=["POST"])
@login_required
def seed_node_validate():
    result = _sync_seed_node_state(current_user)
    return jsonify(result or {"state": "none"})


def register_invitation_from_signup(invitee, referral_code: str) -> None:
    """Called after signup when ?ref= was present."""
    if not referral_code or not invitee:
        return
    inviter = find_inviter_by_code(referral_code)
    if not inviter or int(inviter.id) == int(invitee.id):
        current_app.logger.warning(
            "Seed-node invitation skipped: unknown ref=%r for invitee_id=%s",
            referral_code,
            getattr(invitee, "id", None),
        )
        return
    try:
        from musicchain.network.node_activation import register_invitation

        register_invitation(db.session, inviter, invitee, referral_code)
        safe_commit(db.session)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.warning("Seed-node invitation register failed: %s", exc)


def on_user_session_activity(user) -> None:
    """Login / activity hook — validation, rooted, Top313 (no instant McCC dump)."""
    if not user:
        return
    try:
        from musicchain.network.node_activation import (
            process_inviter_lifecycle,
            repair_invitation_from_meta,
            try_rooted_promotion,
            try_validate_invitation,
        )

        repair_invitation_from_meta(db.session, user)
        safe_commit(db.session)

        try:
            from musicchain.continuity.invite_prompt import ensure_new_user_invite_window

            if ensure_new_user_invite_window(db.session, user):
                safe_commit(db.session)
        except Exception as exc:
            current_app.logger.debug("New-user invite window check: %s", exc)

        result = try_validate_invitation(db.session, user)
        if result and result.get("state") == "validated":
            safe_commit(db.session)
            _derive_community_subblocks_after_commit()
            return

        rooted = try_rooted_promotion(db.session, user=user)
        if rooted and rooted.get("state") in ("rooted", "dormant"):
            safe_commit(db.session)

        lifecycle = process_inviter_lifecycle(db.session, user)
        if lifecycle:
            safe_commit(db.session)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.debug("Seed-node validation check: %s", exc)
