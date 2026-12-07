# security.py
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Blueprint, current_app, session, request, redirect, url_for,
    flash, after_this_request
)
from flask_login import current_user, logout_user

try:
    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address
except ImportError:  # pragma: no cover - production should install Flask-Limiter
    Limiter = None  # type: ignore[misc, assignment]

    def get_remote_address():  # type: ignore[misc]
        from flask import request

        return request.remote_addr or "0.0.0.0"


class _NoopLimiter:
    """Fallback when Flask-Limiter is not installed."""

    def __init__(self, *_args, **_kwargs):
        pass

    def limit(self, *_args, **_kwargs):
        def decorator(fn):
            return fn

        return decorator

bp = Blueprint("security", __name__)

DEFAULT_TIMEOUT_MINUTES = 13


def init_security(app, limiter: Limiter = None, session_timeout_minutes: int = None):
    """
    Initialize security defaults on the Flask app.
    - configures cookie/session options
    - attaches before_request and after_request hooks
    - optionally sets up a Limiter (if not provided, will create one)
    """
    # sensible defaults (override from app.config if desired)
    app.config.setdefault("SECRET_KEY", app.config.get("SECRET_KEY", "change-me"))
    app.config.setdefault("PERMANENT_SESSION_LIFETIME",
                          timedelta(minutes=session_timeout_minutes or DEFAULT_TIMEOUT_MINUTES))
    # cookie hardening
    app.config.setdefault("SESSION_COOKIE_SECURE", True)      # only over HTTPS
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)    # no JS access
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")   # mitigate CSRF
    # make session cookie session-only on browser close if desired:
    # app.config.setdefault("SESSION_COOKIE_EXPIRES", False)

    # Limiter: prefer an app-provided limiter, otherwise create local with sane defaults
    if limiter is None:
        if Limiter is not None:
            limiter = Limiter(
                app,
                key_func=get_remote_address,
                default_limits=[]
            )
        else:
            app.logger.warning(
                "Flask-Limiter not installed — rate limits disabled (pip install Flask-Limiter)"
            )
            limiter = _NoopLimiter()
    app.extensions = getattr(app, "extensions", {})
    app.extensions["security_limiter"] = limiter

    # register the blueprint handlers
    app.register_blueprint(bp)

    # we attach hooks directly to the app
    @app.before_request
    def _refresh_and_check_session_timeout():
        # Always treat sessions as permanent so PERMANENT_SESSION_LIFETIME applies
        session.permanent = True

        if current_app.config.get("SECURITY_DISABLE_IDLE_TIMEOUT"):
            session["last_activity_utc"] = datetime.utcnow().isoformat()
            return

        # skip for static routes, health checks, API tokens, etc.
        if request.endpoint and request.endpoint.startswith("static"):
            return

        now = datetime.utcnow()
        last = session.get("last_activity_utc")
        timeout = app.config["PERMANENT_SESSION_LIFETIME"]
        if last:
            try:
                last_dt = datetime.fromisoformat(last)
            except Exception:
                last_dt = now
            if now - last_dt > timeout:
                # expire session and log out
                session.clear()
                # if user is logged in, log out via flask-login
                try:
                    logout_user()
                except Exception:
                    pass
                flash("⚠️ Session expired due to inactivity.", "warning")
                return redirect(url_for("login"))
        # update activity stamp
        session["last_activity_utc"] = now.isoformat()

        # (Optional) simple UA/IP binding to detect hijack attempts
        if current_app.config.get("SECURITY_BIND_IP_UA", False) and current_user.is_authenticated:
            ip = request.remote_addr
            ua = request.headers.get("User-Agent", "")[:512]
            bind = session.get("_bind")
            if not bind:
                session["_bind"] = {"ip": ip, "ua": ua}
            else:
                # small tolerance for IP changes (e.g., proxies) - strict mode optional
                if bind.get("ip") != ip and current_app.config.get("SECURITY_STRICT_IP_BIND", False):
                    session.clear()
                    logout_user()
                    flash("⚠️ Session invalid (IP changed).", "warning")
                    return redirect(url_for("login"))
                if bind.get("ua") != ua:
                    # UA change often benign, just clear to be safe:
                    session.clear()
                    logout_user()
                    flash("⚠️ Session invalid (browser changed).", "warning")
                    return redirect(url_for("login"))

    @app.after_request
    def _set_security_headers(response):
        """
        Set common security headers: HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy
        Tweak CSP to match your needs (inline styles/scripts may require nonce or 'unsafe-inline').
        """
        # HSTS (only enable in production on HTTPS)
        if app.config.get("SECURE_HSTS", True):
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains; preload"
            )
        # Basic CSP - adapt for your asset sources if using CDNs, inline scripts etc.
        if "Content-Security-Policy" not in response.headers:
            csp = app.config.get("SECURITY_CSP",
                                 "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:;")
            response.headers["Content-Security-Policy"] = csp

        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        # optionally: Permissions-Policy header to disable sensors
        if app.config.get("SECURITY_PERMISSIONS_POLICY"):
            response.headers.setdefault("Permissions-Policy", app.config["SECURITY_PERMISSIONS_POLICY"])

        return response


# ---------------------------
# Helper utilities
# ---------------------------

def rotate_session():
    """
    Call this after successful login to avoid session fixation:
        session.clear()
        rotate_session()
    """
    session.clear()
    # mark new session creation time
    session["created_at_utc"] = datetime.utcnow().isoformat()
    session["last_activity_utc"] = datetime.utcnow().isoformat()


def require_recent_login(max_age_seconds=300):
    """
    Decorator to require recent re-authentication for sensitive actions.
    Use: @require_recent_login(600) on view functions.
    This stores 'reauthenticated_at' in session when the user re-entered password.
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            ra = session.get("reauthenticated_at")
            if ra:
                try:
                    ra_dt = datetime.fromisoformat(ra)
                    if (datetime.utcnow() - ra_dt).total_seconds() <= max_age_seconds:
                        return f(*args, **kwargs)
                except Exception:
                    pass
            flash("⚠️ Please re-enter your password to continue.", "warning")
            return redirect(url_for("reauthenticate", next=request.url))
        return wrapped
    return decorator


# ---------------------------
# Password policy helpers
# ---------------------------
import re

PWD_POLICY = {
    "min_length": 10,
    "require_digit": True,
    "require_upper": True,
    "require_lower": True,
    "require_symbol": True
}


def password_meets_policy(password: str, policy: dict = None):
    policy = policy or PWD_POLICY
    if len(password) < policy["min_length"]:
        return False, f"Password must be at least {policy['min_length']} characters"
    if policy["require_digit"] and not re.search(r"\d", password):
        return False, "Password must include at least one digit"
    if policy["require_upper"] and not re.search(r"[A-Z]", password):
        return False, "Password must include an uppercase letter"
    if policy["require_lower"] and not re.search(r"[a-z]", password):
        return False, "Password must include a lowercase letter"
    if policy["require_symbol"] and not re.search(r"[^\w\s]", password):
        return False, "Password must include a symbol"
    return True, "OK"


# ---------------------------
# Login-rate-limit helper (example usage)
# ---------------------------
def limit_login_route(app, route, key_func=get_remote_address, limits="5 per minute"):
    """
    Example helper to attach a limiter to a login route:
        limiter = app.extensions['security_limiter']
        limiter.limit("5/minute")(your_login_view)
    Or use helper:
        limit_login_route(app, 'login', limits="5 per minute")
    """
    limiter = app.extensions.get("security_limiter")
    if limiter is None:
        raise RuntimeError("Limiter not initialized. Call init_security(app) first.")

    view = app.view_functions.get(route)
    if view is None:
        raise RuntimeError(f"No view named {route}")

    limiter.limit(limits, key_func=key_func)(view)


# ---------------------------
# Account lockout helpers (DB-backed recommended)
# ---------------------------
def register_failed_login(user):
    """
    Increment failed login counter on the user object and optionally lock account.
    This function assumes your User model has fields:
        .failed_login_attempts (int)
        .locked_until (datetime or None)
    Adapt to your schema: if not present, implement locking in a cache (Redis).
    """
    try:
        if not user:
            return
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        max_attempts = current_app.config.get("SECURITY_MAX_LOGIN_ATTEMPTS", 5)
        lock_minutes = current_app.config.get("SECURITY_LOCK_MINUTES", 15)
        if user.failed_login_attempts >= max_attempts:
            user.locked_until = datetime.utcnow() + timedelta(minutes=lock_minutes)
            current_app.logger.info(f"User {user.id} locked until {user.locked_until}")
        # save must be done by the caller (db.session.commit())
    except Exception:
        current_app.logger.exception("register_failed_login could not update user")


def reset_failed_login(user):
    try:
        if not user:
            return
        user.failed_login_attempts = 0
        user.locked_until = None
        # save must be done by the caller (db.session.commit())
    except Exception:
        current_app.logger.exception("reset_failed_login could not update user")
