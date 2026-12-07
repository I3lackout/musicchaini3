"""Register before_request hook to keep User.last_seen current."""

from __future__ import annotations

from flask import request

from routes.helpers.presence_helpers import touch_user_presence


def _skip_presence(path: str) -> bool:
    if not path:
        return True
    if path.startswith("/static/"):
        return True
    if path.startswith("/favicon"):
        return True
    if path.endswith((".ico", ".png", ".jpg", ".webp", ".css", ".js", ".map")):
        return True
    return False


def register_presence_hooks(app) -> None:
    @app.before_request
    def _update_user_presence():
        if request.method == "OPTIONS":
            return None
        if _skip_presence(request.path or ""):
            return None
        touch_user_presence()
        return None

    app.logger.info("User presence hooks registered")
