"""User-Chain explorer routes (third chain — per-user chunk blocks)."""

import logging

from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required

from extensions import db
from routes.userchain.userchain_builder import build_userchain_context, empty_userchain_context

logger = logging.getLogger(__name__)

userchain_bp = Blueprint("userchain", __name__)


@userchain_bp.route("/", methods=["GET"], endpoint="user_chain", strict_slashes=False)
@userchain_bp.route("/<int:page>", methods=["GET"], endpoint="user_chain_paged", strict_slashes=False)
@login_required
def user_chain(page=1):
    """Network-wide User-Chain explorer (active + passive chunk blocks)."""
    try:
        context = build_userchain_context(page=page)
        return render_template("user_blockchain.html", **context)
    except Exception as exc:
        logger.exception("User-Chain page failed (page=%s)", page)
        try:
            db.session.rollback()
        except Exception:
            pass
        context = empty_userchain_context(f"User-Chain page error: {exc}")
        return render_template("user_blockchain.html", **context)


@userchain_bp.route("/user/<int:user_id>", methods=["GET"], endpoint="user_chain_for_user", strict_slashes=False)
@userchain_bp.route("/user/<int:user_id>/<int:page>", methods=["GET"], endpoint="user_chain_for_user_paged", strict_slashes=False)
@login_required
def user_chain_for_user(user_id, page=1):
    """Per-user User-Chain view."""
    try:
        context = build_userchain_context(page=page, user_id=user_id)
        return render_template("user_blockchain.html", **context)
    except Exception as exc:
        logger.exception("User-Chain page failed (user=%s page=%s)", user_id, page)
        try:
            db.session.rollback()
        except Exception:
            pass
        context = empty_userchain_context(f"User-Chain page error: {exc}", user_id=user_id)
        return render_template("user_blockchain.html", **context)


@userchain_bp.route("/api/user/<int:user_id>/trust", methods=["GET"], strict_slashes=False)
@login_required
def user_trust_api(user_id: int):
    from musicchain.core.user_trust_ledger import (
        build_user_trust_profile,
        ensure_user_trust_ledger_table,
    )

    ensure_user_trust_ledger_table(db.session)
    persist = request.args.get("persist", "1").lower() not in ("0", "false", "no")
    profile = build_user_trust_profile(db.session, user_id, persist=persist)
    if profile.get("error"):
        return jsonify(profile), 404
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
    return jsonify(profile)


def register_userchain_routes(app):
    """Register User-Chain routes with Flask app."""
    if userchain_bp.name in app.blueprints:
        return
    app.register_blueprint(userchain_bp, url_prefix="/userchain")
    try:
        from musicchain.core.user_trust_ledger import ensure_user_trust_ledger_table
        from extensions import db

        with app.app_context():
            ensure_user_trust_ledger_table(db.session)
    except Exception:
        pass
