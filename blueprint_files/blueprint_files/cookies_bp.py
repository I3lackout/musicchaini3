"""Cookie policy page and consent preference API."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from flask import Blueprint, jsonify, render_template, request, session
from flask_login import current_user

from extensions import db
from routes.helpers.helpers_complete import safe_commit

cookies_bp = Blueprint("cookies", __name__)

COOKIE_CONSENT_NAME = "mc_cookie_consent"
CONSENT_VERSION = 1
CONSENT_MAX_AGE = 365 * 24 * 60 * 60


def _normalize_prefs(data: dict | None) -> dict:
    data = data or {}
    return {
        "essential": True,
        "functional": bool(data.get("functional", False)),
        "analytics": bool(data.get("analytics", False)),
        "social": bool(data.get("social", False)),
        "consent_at": data.get("consent_at")
        or datetime.now(timezone.utc).isoformat(),
        "version": CONSENT_VERSION,
    }


def _prefs_response(prefs: dict, status: int = 200):
    response = jsonify({"message": "Preferences saved", "preferences": prefs})
    response.set_cookie(
        COOKIE_CONSENT_NAME,
        json.dumps(prefs),
        max_age=CONSENT_MAX_AGE,
        samesite="Lax",
        secure=request.is_secure,
        httponly=True,
    )
    return response, status


@cookies_bp.route("/cookies/")
def cookies():
    title = "MusicChain-Cookies"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get("user_status")
    return render_template(
        "cookies.html", title=title, user=user, user_status=user_status
    )


@cookies_bp.route("/save-cookie-prefs", methods=["POST"])
def save_cookie_prefs():
    if request.is_json:
        data = request.get_json(silent=True) or {}
    else:
        data = request.form.to_dict()

    if not data and not request.is_json:
        return jsonify({"error": "No preferences provided"}), 400

    prefs = _normalize_prefs(data)

    if current_user.is_authenticated:
        current_user.cookie_preferences = prefs
        if not safe_commit(db.session):
            return jsonify({"error": "Could not save preferences"}), 500

    return _prefs_response(prefs)


@cookies_bp.route("/cookies/get", methods=["GET"])
def get_cookie_prefs():
    prefs = None

    if current_user.is_authenticated and current_user.cookie_preferences:
        stored = current_user.cookie_preferences
        if isinstance(stored, str):
            try:
                stored = json.loads(stored)
            except json.JSONDecodeError:
                stored = {}
        prefs = _normalize_prefs(stored)
    else:
        raw = request.cookies.get(COOKIE_CONSENT_NAME)
        if raw:
            try:
                prefs = _normalize_prefs(json.loads(raw))
            except json.JSONDecodeError:
                prefs = None

    if prefs is None:
        return jsonify({"consent": False}), 404

    return jsonify(prefs)
