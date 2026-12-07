"""
Lightweight Trust / Eligibility API for upload UI and profile surfaces.
"""

from __future__ import annotations

from flask import Blueprint, jsonify
from flask_login import current_user, login_required

trust_bp = Blueprint("trust_eligibility", __name__)


@trust_bp.route("/api/trust/eligibility", methods=["GET"])
@login_required
def api_trust_eligibility():
    from musicchain.core.eligibility_engine import evaluate, trust_ledger_summary

    try:
        return jsonify(
            {
                "ok": True,
                "eligibility": evaluate(current_user),
                "ledger": trust_ledger_summary(current_user),
            }
        )
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@trust_bp.route("/api/trust/ledger/<int:user_id>", methods=["GET"])
@login_required
def api_trust_ledger_public(user_id: int):
    """Public Trust Ledger summary for a creator profile / User-Chain."""
    from blockchain_models import User
    from musicchain.core.trust_block_engine import trust_ledger_summary

    user = User.query.get(user_id)
    if not user:
        return jsonify({"ok": False, "error": "User not found"}), 404
    try:
        return jsonify({"ok": True, "user_id": int(user_id), "ledger": trust_ledger_summary(user)})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@trust_bp.route("/api/trust/verify", methods=["GET"])
@login_required
def api_trust_verify_self():
    """Verify the current user's TrustBlock hash chain (content + links)."""
    from musicchain.core.trust_block_engine import verify_trust_chain

    try:
        result = verify_trust_chain(int(current_user.id))
        return jsonify({"ok": True, **result}), (200 if result.get("ok") else 409)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@trust_bp.route("/api/trust/verify/<int:user_id>", methods=["GET"])
@login_required
def api_trust_verify_user(user_id: int):
    """Verify a user's TrustBlock chain. Non-owners need admin."""
    from blockchain_models import User
    from musicchain.core.trust_block_engine import verify_trust_chain

    if int(user_id) != int(current_user.id) and not (
        getattr(current_user, "is_admin", False) or getattr(current_user, "is_superadmin", False)
    ):
        return jsonify({"ok": False, "error": "Admin access required for other users"}), 403

    user = User.query.get(user_id)
    if not user:
        return jsonify({"ok": False, "error": "User not found"}), 404
    try:
        result = verify_trust_chain(int(user_id))
        return jsonify({"ok": True, **result}), (200 if result.get("ok") else 409)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


def register_trust_routes(app) -> None:
    if trust_bp.name in getattr(app, "blueprints", {}):
        return
    app.register_blueprint(trust_bp)
