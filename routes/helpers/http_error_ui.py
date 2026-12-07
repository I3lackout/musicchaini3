"""Shared JSON/HTML HTTP error responses for MusicChain desktop and API clients."""

from __future__ import annotations

from flask import jsonify, render_template

from routes.helpers.csrf_ui import wants_json_csrf_response

_STATUS_SPECS: dict[int, dict[str, str]] = {
    405: {
        "code": "method_not_allowed",
        "icon": "🚫",
        "title": "Action not supported here",
        "message": "This URL cannot be opened directly with that request method.",
    },
    413: {
        "code": "payload_too_large",
        "icon": "📦",
        "title": "File too large",
        "message": "The uploaded file exceeds the maximum allowed size. Please choose a smaller file.",
    },
    429: {
        "code": "rate_limited",
        "icon": "⏱️",
        "title": "Slow down for a moment",
        "message": "Too many requests in a short time. Please wait a few seconds and try again.",
    },
    503: {
        "code": "service_unavailable",
        "icon": "🛠️",
        "title": "Service temporarily unavailable",
        "message": "MusicChain is restarting or under brief maintenance. Please refresh in a few seconds.",
    },
}


def http_error_response(req, status_code: int, *, error=None):
    """Return structured JSON for API/fetch clients or friendly HTML for browser views."""
    desc = (getattr(error, "description", None) or "").strip()
    wants_json = wants_json_csrf_response(req)

    if status_code == 403:
        msg = desc or "Forbidden"
        if wants_json:
            return jsonify({"ok": False, "success": False, "code": "forbidden", "error": msg}), 403
        try:
            return render_template("403.html", error=error), 403
        except Exception:
            return render_template("status_error.html", status_code=403, icon="🚫", title="Access Denied", message=msg), 403

    if status_code == 404:
        lower = desc.lower()
        if wants_json:
            return jsonify({"ok": False, "success": False, "code": "not_found", "error": desc or "Oops! That page does not exist!"}), 404
        if "user" in lower and "deleted" in lower:
            return render_template("user_deleted.html", username=""), 404
        if "track" in lower and "deleted" in lower:
            return render_template("track_deleted.html"), 404
        return render_template("404.html"), 404

    if status_code == 410:
        msg = desc or "This track or resource is no longer available."
        if wants_json:
            return jsonify({"ok": False, "success": False, "code": "gone", "error": msg}), 410
        return render_template("track_deleted.html"), 410

    if status_code == 500:
        msg = "Temporary server error. Please try again in a moment."
        if wants_json:
            return jsonify({"ok": False, "success": False, "code": "server_error", "error": msg}), 500
        try:
            return render_template("500.html"), 500
        except Exception:
            return render_template("status_error.html", status_code=500, icon="⚠️", title="Server Error", message=msg), 500

    spec = _STATUS_SPECS.get(
        status_code,
        {
            "code": f"http_{status_code}",
            "icon": "⚠️",
            "title": f"Request error ({status_code})",
            "message": desc or "Something went wrong. Please refresh or try again.",
        },
    )
    message = desc if (desc and status_code == 429) else spec["message"]
    if wants_json:
        return jsonify({"ok": False, "success": False, "code": spec["code"], "error": message}), status_code

    return (
        render_template(
            "status_error.html",
            status_code=status_code,
            icon=spec["icon"],
            title=spec["title"],
            message=message,
        ),
        status_code,
    )
