"""Server-side revocable session versioning and signed-token identity binding."""

from __future__ import annotations

import re
from typing import Any, Callable, Optional, Tuple

from flask import current_app, g, has_app_context, has_request_context, request, session as flask_session
from flask_login import current_user, login_user, logout_user
from itsdangerous import URLSafeTimedSerializer

AUTH_SESSION_KEYS: Tuple[str, ...] = (
    "_user_id",
    "_fresh",
    "_id",
    "user_id",
    "session_version",
    "user_status",
    "acting_as",
)

_VERSIONED_UID_RE = re.compile(r"^([1-9]\d*):(\d+)$")


def get_user_session_version(user: Any) -> int:
    """Return the user's non-negative integer session_version."""
    if user is None:
        return 0
    raw = getattr(user, "session_version", 0)
    try:
        parsed = int(raw if raw is not None else 0)
    except (TypeError, ValueError):
        return 0
    return max(0, parsed)


def format_session_user_id(user: Any, *, require_versioned: bool = True) -> str:
    """Format a user's Flask-Login identity token as ``<id>:<session_version>``."""
    uid = int(user.id)
    if not require_versioned:
        return str(uid)
    return f"{uid}:{get_user_session_version(user)}"


def parse_session_user_id(raw_user_id: Any) -> Optional[Tuple[int, int]]:
    """Parse ``<id>:<session_version>``. Legacy unversioned values return ``None``."""
    if raw_user_id is None:
        return None
    text = str(raw_user_id).strip()
    match = _VERSIONED_UID_RE.match(text)
    if not match:
        return None
    uid = int(match.group(1))
    sv = int(match.group(2))
    if uid <= 0 or sv < 0:
        return None
    return uid, sv


def clear_authenticated_session_keys(sess: Any) -> None:
    """Remove all authentication/identity keys from a Flask session."""
    if sess is None:
        return
    removed = False
    for key in AUTH_SESSION_KEYS:
        if key in sess:
            sess.pop(key, None)
            removed = True
    if removed:
        sess.modified = True


def _mark_stale_auth_cleanup() -> None:
    clear_authenticated_session_keys(flask_session)
    if hasattr(g, "user_cache"):
        delattr(g, "user_cache")
    if hasattr(g, "_user_cache_sv"):
        delattr(g, "_user_cache_sv")
    g._clear_stale_auth_cookies = True


def bind_session_identity(user: Any, sess: Any = None) -> None:
    """Bind ``user_id`` and ``session_version`` onto the active Flask session."""
    target_sess = flask_session if sess is None else sess
    target_sess["user_id"] = int(user.id)
    target_sess["session_version"] = get_user_session_version(user)
    target_sess.permanent = True
    target_sess.modified = True


def start_clean_authenticated_session(
    user: Any,
    sess: Any = None,
    *,
    remember: bool = True,
) -> None:
    """Clear pre-existing session state (anti-fixation) and establish a versioned login."""
    target_sess = flask_session if sess is None else sess
    if has_app_context():
        current_app.config.setdefault("SESSION_VERSION_AUTH", True)
    target_sess.clear()
    login_user(user, remember=remember)
    bind_session_identity(user, target_sess)


def bump_user_session_version(
    user_or_id: Any,
    db_session: Any,
    user_model: Any = None,
) -> Optional[int]:
    """Increment a user's ``session_version`` and clear stored DB session/remember tokens."""
    user = user_or_id
    if isinstance(user_or_id, int) or (user_model is not None and not hasattr(user_or_id, "session_version")):
        if user_model is None:
            return None
        user = db_session.get(user_model, int(user_or_id))
    if user is None:
        return None
    new_version = get_user_session_version(user) + 1
    user.session_version = new_version
    if hasattr(user, "session_token"):
        user.session_token = None
    if hasattr(user, "remember_token"):
        user.remember_token = None
    return new_version


def _session_claims_conflict(uid: int, expected_sv: int) -> bool:
    if not has_request_context():
        return False
    sess_sv = flask_session.get("session_version")
    if sess_sv is not None:
        try:
            if int(sess_sv) != expected_sv:
                return True
        except (TypeError, ValueError):
            return True
    sess_uid = flask_session.get("user_id")
    if sess_uid is not None:
        try:
            if int(sess_uid) != uid:
                return True
        except (TypeError, ValueError):
            return True
    return False


def load_authenticated_user(
    raw_user_id: Any,
    db_session: Any,
    user_model: Any,
    *,
    use_g_cache: bool = False,
) -> Any:
    """Flask-Login user loader requiring matching ``<id>:<session_version>``."""
    parsed = parse_session_user_id(raw_user_id)
    if parsed is None:
        if has_request_context():
            _mark_stale_auth_cleanup()
        return None

    uid, expected_sv = parsed
    if use_g_cache and has_request_context():
        cached = getattr(g, "user_cache", None)
        cached_sv = getattr(g, "_user_cache_sv", None)
        if cached is not None and getattr(cached, "id", None) == uid and cached_sv == expected_sv:
            if _session_claims_conflict(uid, expected_sv):
                _mark_stale_auth_cleanup()
                return None
            return cached

    user = db_session.get(user_model, uid)
    if user is None or bool(getattr(user, "is_deleted", False)):
        if has_request_context():
            _mark_stale_auth_cleanup()
        return None

    actual_sv = get_user_session_version(user)
    if actual_sv != expected_sv or _session_claims_conflict(uid, expected_sv):
        if has_request_context():
            _mark_stale_auth_cleanup()
        return None

    if use_g_cache and has_request_context():
        g.user_cache = user
        g._user_cache_sv = actual_sv
    return user


def resolve_verified_session_user_id(
    flask_sess: Any,
    db_session: Any,
    user_model: Any,
) -> Optional[int]:
    """Resolve user ID only from a verified ``current_user`` or version-matched session."""
    if getattr(current_user, "is_authenticated", False) and not getattr(current_user, "is_deleted", False):
        uid = int(current_user.id)
        if flask_sess and _session_claims_conflict(uid, get_user_session_version(current_user)):
            return None
        return uid

    if not flask_sess:
        return None
    raw_uid = flask_sess.get("user_id")
    raw_sv = flask_sess.get("session_version")
    if raw_uid is None or raw_sv is None:
        return None
    try:
        uid = int(raw_uid)
        sv = int(raw_sv)
    except (TypeError, ValueError):
        return None

    user = db_session.get(user_model, uid)
    if user is None or bool(getattr(user, "is_deleted", False)):
        return None
    if get_user_session_version(user) != sv:
        return None
    return uid


def enforce_active_session_guard(db_session: Any = None, user_model: Any = None) -> None:
    """Reject and clean up stale/legacy auth state on every request."""
    is_auth = bool(getattr(current_user, "is_authenticated", False))
    if not is_auth:
        remember_name = (
            current_app.config.get("REMEMBER_COOKIE_NAME", "remember_token")
            if has_app_context()
            else "remember_token"
        )
        has_stale_keys = any(k in flask_session for k in AUTH_SESSION_KEYS)
        has_remember_cookie = bool(request.cookies.get(remember_name)) if has_request_context() else False
        if has_stale_keys or has_remember_cookie:
            _mark_stale_auth_cleanup()
        return

    uid = int(current_user.id)
    sv = get_user_session_version(current_user)
    if _session_claims_conflict(uid, sv) or bool(getattr(current_user, "is_deleted", False)):
        logout_user()
        _mark_stale_auth_cleanup()


def cleanup_rejected_cookies_after_request(response: Any) -> Any:
    """Delete stale remember cookie when session-version verification fails."""
    if has_request_context():
        if getattr(g, "_clear_stale_auth_cookies", False):
            remember_name = current_app.config.get("REMEMBER_COOKIE_NAME", "remember_token")
            if remember_name in request.cookies:
                path = current_app.config.get("REMEMBER_COOKIE_PATH", "/")
                domain = current_app.config.get("REMEMBER_COOKIE_DOMAIN")
                response.delete_cookie(remember_name, path=path, domain=domain)
                response.delete_cookie(remember_name, path="/")
        elif bool(getattr(current_user, "is_authenticated", False)):
            ua = request.headers.get("User-Agent") or ""
            if (
                "MusicChaini3AppWebView" in ua
                or request.args.get("app_embed") == "1"
                or request.args.get("mobile_app") == "1"
            ):
                flask_session.modified = True
    return response


def _issue_versioned_token(
    user_id: int,
    secret_key: str,
    db_session: Any = None,
    user_model: Any = None,
    *,
    session_version: Optional[int] = None,
    salt: Optional[str] = None,
) -> str:
    sv = session_version
    if sv is None and db_session is not None and user_model is not None:
        user = db_session.get(user_model, int(user_id))
        sv = get_user_session_version(user) if user is not None else 0
    serializer = URLSafeTimedSerializer(secret_key, salt=salt) if salt else URLSafeTimedSerializer(secret_key)
    return serializer.dumps({"user_id": int(user_id), "sv": int(sv or 0)})


def _verify_versioned_token(
    token: str,
    secret_key: str,
    db_session: Any = None,
    user_model: Any = None,
    *,
    max_age: int = 1800,
    salt: Optional[str] = None,
    return_user: bool = False,
) -> Any:
    if not token or not secret_key:
        return None
    serializer = URLSafeTimedSerializer(secret_key, salt=salt) if salt else URLSafeTimedSerializer(secret_key)
    try:
        data = serializer.loads(token, max_age=max_age)
    except Exception:
        return None
    if not isinstance(data, dict) or "user_id" not in data or "sv" not in data:
        return None
    try:
        uid = int(data["user_id"])
        token_sv = int(data["sv"])
    except (TypeError, ValueError):
        return None
    if uid <= 0 or token_sv < 0:
        return None
    user = None
    if db_session is not None and user_model is not None:
        user = db_session.get(user_model, uid)
        if user is None or bool(getattr(user, "is_deleted", False)):
            return None
        if get_user_session_version(user) != token_sv:
            return None
    return user if return_user else uid


def issue_password_reset_token(
    user_id: int,
    secret_key: str,
    db_session: Any = None,
    user_model: Any = None,
    *,
    session_version: Optional[int] = None,
) -> str:
    """Create a timed password reset token bound to ``user_id`` and ``session_version``."""
    return _issue_versioned_token(
        user_id,
        secret_key,
        db_session,
        user_model,
        session_version=session_version,
    )


def verify_password_reset_token(
    token: str,
    secret_key: str,
    db_session: Any = None,
    user_model: Any = None,
    *,
    max_age: int = 1800,
) -> Optional[int]:
    """Validate a password reset token including its bound ``session_version``."""
    return _verify_versioned_token(
        token,
        secret_key,
        db_session,
        user_model,
        max_age=max_age,
    )


def issue_webview_sync_token(
    user_id: int,
    secret_key: str,
    db_session: Any = None,
    user_model: Any = None,
    *,
    session_version: Optional[int] = None,
) -> str:
    """Create a short-lived signed token to hydrate Android/iOS WebView CookieManager."""
    return _issue_versioned_token(
        user_id,
        secret_key,
        db_session,
        user_model,
        session_version=session_version,
        salt="mc-webview-sync",
    )


def verify_webview_sync_token(
    token: str,
    secret_key: str,
    db_session: Any,
    user_model: Any,
    *,
    max_age: int = 180,
) -> Any:
    """Verify a short-lived WebView session-sync token and return the active User."""
    return _verify_versioned_token(
        token,
        secret_key,
        db_session,
        user_model,
        max_age=max_age,
        salt="mc-webview-sync",
        return_user=True,
    )


def install_session_security(
    app: Any,
    login_manager: Any,
    db_session: Any,
    user_model: Any,
    *,
    use_g_cache: bool = True,
) -> Callable[[Any], Any]:
    """Enable session-version authentication, loader, before/after-request guards."""
    app.config["SESSION_VERSION_AUTH"] = True

    @login_manager.user_loader
    def _versioned_load_user(raw_user_id: Any):
        return load_authenticated_user(
            raw_user_id,
            db_session,
            user_model,
            use_g_cache=use_g_cache,
        )

    @app.before_request
    def _enforce_session_version():
        enforce_active_session_guard(db_session, user_model)

    @app.after_request
    def _cleanup_stale_auth_cookies(response):
        return cleanup_rejected_cookies_after_request(response)

    return _versioned_load_user
