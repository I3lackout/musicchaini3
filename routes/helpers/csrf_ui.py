"""Friendly JSON & HTML responses when a CSRF token is missing or session expired."""

from __future__ import annotations

from flask import jsonify, render_template

CSRF_EXPIRED_MESSAGE = "Your session has expired. Please refresh the site and try again."


def wants_json_csrf_response(req) -> bool:
    """Return True when the caller expects JSON rather than an HTML page."""
    if req.is_json:
        return True
    path = req.path or ""
    if path.startswith("/api/") or "/api/" in path:
        return True
    if (req.headers.get("X-Requested-With") or "").lower() == "xmlhttprequest":
        return True
    accept = (req.headers.get("Accept") or "").lower()
    if "application/json" in accept and "text/html" not in accept:
        return True
    best = req.accept_mimetypes.best_match(["application/json", "text/html"])
    return best == "application/json" and req.accept_mimetypes["application/json"] > req.accept_mimetypes["text/html"]


def csrf_json_payload() -> dict:
    return {
        "ok": False,
        "success": False,
        "code": "csrf_expired",
        "session_expired": True,
        "action": "refresh",
        "error": f"{CSRF_EXPIRED_MESSAGE} (CSRF token missing or invalid)",
    }


def csrf_error_response(req):
    """Return friendly JSON for API/fetch calls or a styled HTML refresh page for forms."""
    if wants_json_csrf_response(req):
        return jsonify(csrf_json_payload()), 400
    return render_template("csrf_expired.html", message=CSRF_EXPIRED_MESSAGE), 400
