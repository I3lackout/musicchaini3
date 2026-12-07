"""Language preference API + catalog endpoint."""

from __future__ import annotations

from flask import Blueprint, jsonify, request, session
from flask_login import current_user, login_required

from extensions import db
from musicchain.i18n.catalog import get_catalog
from musicchain.i18n.locale import (
    DEFAULT_LOCALE,
    SESSION_KEY,
    SUPPORTED_LANGUAGES,
    apply_locale_cookie,
    resolve_content_locale,
    save_user_locale,
)

i18n_bp = Blueprint("i18n", __name__)


@i18n_bp.route("/api/i18n/locale", methods=["GET"])
def i18n_locale_get():
    locale = resolve_content_locale()
    return jsonify(
        {
            "locale": locale,
            "default_locale": DEFAULT_LOCALE,
            "supported": SUPPORTED_LANGUAGES,
            "scope": "#mc-i18n-content",
        }
    )


@i18n_bp.route("/api/i18n/catalog/<locale_code>", methods=["GET"])
def i18n_catalog(locale_code: str):
    locale = locale_code if locale_code in SUPPORTED_LANGUAGES else DEFAULT_LOCALE
    return jsonify({"locale": locale, "messages": get_catalog(locale)})


@i18n_bp.route("/api/i18n/locale", methods=["POST"])
def i18n_locale_set():
    payload = request.get_json(silent=True) or {}
    locale = (payload.get("locale") or "").strip().lower()
    if locale not in SUPPORTED_LANGUAGES:
        return jsonify({"success": False, "error": "Unsupported language."}), 400

    session[SESSION_KEY] = locale
    session.modified = True

    if current_user.is_authenticated:
        try:
            from blockchain_models import User

            user = db.session.get(User, int(current_user.id)) or current_user
            save_user_locale(user, locale)
            db.session.commit()
        except Exception:
            db.session.rollback()

    resp = jsonify(
        {
            "success": True,
            "locale": locale,
            "message_key": "lang.content_saved",
            "messages": get_catalog(locale),
            "scope": "#mc-i18n-content",
        }
    )
    apply_locale_cookie(resp, locale)
    return resp


def register_i18n_routes(app):
    if i18n_bp.name in app.blueprints:
        return
    app.register_blueprint(i18n_bp)
