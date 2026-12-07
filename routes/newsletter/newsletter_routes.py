"""Newsletter subscribe/unsubscribe + optional API-key broadcast."""

from __future__ import annotations

import logging
import os

from flask import Blueprint, jsonify, redirect, render_template_string, request, url_for

from musicchain.mail.newsletter import (
    newsletter_stats,
    send_newsletter_campaign,
    subscribe_email,
    unsubscribe_email,
)

logger = logging.getLogger(__name__)

newsletter_bp = Blueprint("newsletter", __name__, url_prefix="/api/newsletter")


def _json_body() -> dict:
    return request.get_json(silent=True) or {}


def _email_from_request() -> str:
    data = _json_body()
    return (
        (data.get("email") or request.form.get("email") or request.args.get("email") or "")
        .strip()
        .lower()
    )


@newsletter_bp.route("/subscribe", methods=["POST"])
def subscribe():
    email = _email_from_request()
    source = (request.args.get("source") or _json_body().get("source") or "api").strip()
    result = subscribe_email(email, source=source[:32])
    code = 200 if result.get("success") else 400
    if request.form.get("email") and not request.is_json:
        if result.get("success"):
            return redirect(url_for("blog.blog", subscribed=1))
        return redirect(url_for("blog.blog", subscribed=0))
    return jsonify(result), code


@newsletter_bp.route("/unsubscribe", methods=["GET", "POST"])
def unsubscribe():
    email = _email_from_request()
    result = unsubscribe_email(email)
    if request.method == "GET" and not request.is_json:
        if result.get("success"):
            return render_template_string(
                "<!DOCTYPE html><html><body style='font-family:sans-serif;padding:2rem'>"
                "<h1>Unsubscribed</h1>"
                "<p>{{ email }} will no longer receive the MusicChain newsletter.</p>"
                "<p><a href='/'>Return home</a></p></body></html>",
                email=email,
            )
        return render_template_string(
            "<!DOCTYPE html><html><body style='font-family:sans-serif;padding:2rem'>"
            "<h1>Unsubscribe</h1><p>{{ error }}</p>"
            "<p><a href='/'>Return home</a></p></body></html>",
            error=result.get("error") or "Could not unsubscribe",
        ), 400
    code = 200 if result.get("success") else 400
    return jsonify(result), code


@newsletter_bp.route("/stats", methods=["GET"])
def public_stats():
    """Lightweight subscriber count (no addresses)."""
    stats = newsletter_stats()
    return jsonify(
        {
            "total_recipients": stats.get("total_recipients", 0),
            "from_address": stats.get("from_address"),
        }
    )


def _api_key_ok() -> bool:
    expected = (os.getenv("NEWSLETTER_API_KEY") or "").strip()
    if not expected:
        return False
    provided = (
        request.headers.get("X-Newsletter-Api-Key")
        or request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        or request.args.get("api_key")
        or ""
    )
    return provided == expected


@newsletter_bp.route("/send", methods=["POST"])
def api_send():
    """
    Server-to-server newsletter send when NEWSLETTER_API_KEY is set.
    Body: { subject, body, html?, test_to? }
    """
    if not _api_key_ok():
        return jsonify({"success": False, "error": "unauthorized"}), 401

    data = _json_body()
    result = send_newsletter_campaign(
        subject=(data.get("subject") or "").strip(),
        body=(data.get("body") or "").strip(),
        html=(data.get("html") or None),
        test_to=(data.get("test_to") or None),
        sent_by_user_id=None,
        async_send=not bool(data.get("sync")),
    )
    code = 200 if result.get("success") else 400
    return jsonify(result), code


def register_newsletter_routes(app):
    if newsletter_bp.name in app.blueprints:
        return
    app.register_blueprint(newsletter_bp)

    @app.route("/subscribe", methods=["POST"])
    def legacy_blog_subscribe():
        """Back-compat for blog.html form action=/subscribe."""
        return subscribe()

    app.logger.info("✅ Newsletter API routes registered")
