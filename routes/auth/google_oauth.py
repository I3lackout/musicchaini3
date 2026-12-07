"""Google (Gmail) OAuth for web + mobile app sign-in / sign-up."""

from __future__ import annotations

import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlencode, urlparse

from flask import (
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_user
try:
    from google_auth_oauthlib.flow import Flow
    from google.oauth2 import id_token
    from google.auth.transport import requests as google_requests
except ImportError:
    Flow = None  # type: ignore[assignment]
    id_token = None  # type: ignore[assignment]
    google_requests = None  # type: ignore[assignment]
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField
from wtforms.validators import DataRequired, Length, Regexp

from extensions import db
from blockchain_models import User
from routes.auth.auth_routes import auth_bp, safe_commit, utc_now_naive

GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]
MOBILE_APP_SCHEME = os.getenv("MOBILE_APP_SCHEME", "musicchaini3mobile")
HANDOFF_TTL_SEC = 300

_handoff_lock = threading.Lock()
_handoff_tokens: Dict[str, Dict[str, Any]] = {}
_pkce_verifiers: Dict[str, tuple[str, float]] = {}


def _store_pkce_verifier(code_verifier: str | None) -> str:
    if not code_verifier:
        return ""
    nonce = secrets.token_urlsafe(16)
    now = time.time()
    with _handoff_lock:
        expired = [k for k, (_, exp) in _pkce_verifiers.items() if exp < now]
        for k in expired:
            _pkce_verifiers.pop(k, None)
        _pkce_verifiers[nonce] = (code_verifier, now + 600)
    return nonce


def _pop_pkce_verifier(nonce: str | None) -> str | None:
    if not nonce:
        return None
    with _handoff_lock:
        entry = _pkce_verifiers.pop(nonce, None)
    if not entry:
        return None
    val, exp = entry
    return val if exp >= time.time() else None


class GoogleChooseUsernameForm(FlaskForm):
    username = StringField(
        "Nickname / username",
        validators=[
            DataRequired(),
            Length(min=3, max=25),
            Regexp(
                r"^[a-zA-Z0-9_]+$",
                message="Use letters, numbers, and underscores only.",
            ),
        ],
    )
    submit = SubmitField("Create account")


def _google_configured() -> bool:
    return bool(
        os.getenv("GOOGLE_CLIENT_ID", "").strip()
        and os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    )


def _oauth_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="google-oauth-state")


def _callback_redirect_uri() -> str:
    override = os.getenv("GOOGLE_OAUTH_REDIRECT_URI", "").strip()
    if override:
        return override
    return url_for("auth.google_callback", _external=True)


def _google_flow() -> Flow:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            }
        },
        scopes=GOOGLE_SCOPES,
        redirect_uri=_callback_redirect_uri(),
    )
    return flow


def _encode_state(payload: dict) -> str:
    return _oauth_serializer().dumps(payload)


def _decode_state(token: str) -> Optional[dict]:
    try:
        data = _oauth_serializer().loads(token, max_age=900)
        return data if isinstance(data, dict) else None
    except (SignatureExpired, BadSignature):
        return None


def _purge_handoffs() -> None:
    now = time.time()
    with _handoff_lock:
        expired = [k for k, v in _handoff_tokens.items() if v.get("expires", 0) <= now]
        for key in expired:
            _handoff_tokens.pop(key, None)


def _issue_handoff(
    user_id: int,
    session_version: Optional[int] = None,
    *,
    twofa_verified: bool = False,
) -> str:
    _purge_handoffs()
    sv = session_version
    if sv is None:
        from musicchain.security.session_security import get_user_session_version

        user = db.session.get(User, int(user_id))
        sv = get_user_session_version(user) if user is not None else 0
    token = secrets.token_urlsafe(32)
    with _handoff_lock:
        _handoff_tokens[token] = {
            "user_id": int(user_id),
            "session_version": int(sv),
            "twofa_verified": bool(twofa_verified),
            "expires": time.time() + HANDOFF_TTL_SEC,
        }
    return token


def _consume_handoff(token: str) -> Optional[Tuple[int, int, bool]]:
    if not token:
        return None
    _purge_handoffs()
    with _handoff_lock:
        row = _handoff_tokens.pop(token, None)
    if not row:
        return None
    if row.get("expires", 0) <= time.time():
        return None
    uid = int(row.get("user_id") or 0)
    if uid <= 0:
        return None
    return uid, int(row.get("session_version", 0)), bool(row.get("twofa_verified", False))


def _mobile_return_url(
    state: dict,
    handoff_token: str = "",
    *,
    error: str = "",
) -> str:
    app_redirect = (state.get("app_redirect") or "").strip()
    if not app_redirect:
        app_redirect = f"{MOBILE_APP_SCHEME}://auth/google"
    parsed = urlparse(app_redirect)
    if not parsed.scheme:
        app_redirect = f"{MOBILE_APP_SCHEME}://auth/google"
    params = {}
    if handoff_token:
        params["token"] = handoff_token
    if error:
        params["error"] = error
    if not params:
        return app_redirect
    joiner = "&" if "?" in app_redirect else "?"
    return f"{app_redirect}{joiner}{urlencode(params)}"


def _login_google_user(user: User) -> None:
    from musicchain.security.session_security import start_clean_authenticated_session

    start_clean_authenticated_session(user, session, remember=True)
    try:
        from musicchain.i18n.site_locale import mark_lang_login_toast

        mark_lang_login_toast(session)
    except Exception:
        pass
    now = utc_now_naive()
    user.last_login = now
    user.last_seen = now
    safe_commit(db.session)


def _finish_authenticated(user: User, state: dict):
    if getattr(user, "twofa_enabled", False) and getattr(user, "twofa_secret", None):
        pending_payload = {
            "user_id": int(user.id),
            "state": state,
            "created_at": time.time(),
        }
        session["google_2fa_pending"] = pending_payload
        session.modified = True
        pt = _oauth_serializer().dumps(pending_payload)
        return redirect(url_for("auth.google_2fa", pt=pt))

    _login_google_user(user)

    if state.get("mobile"):
        from musicchain.security.session_security import get_user_session_version

        handoff = _issue_handoff(int(user.id), session_version=get_user_session_version(user))
        return redirect(_mobile_return_url(state, handoff))

    return redirect(url_for("main.dashboard"))


@auth_bp.route("/auth/google/2fa", methods=["GET", "POST"])
def google_2fa():
    pt = (request.values.get("pt") or "").strip()
    pending = session.get("google_2fa_pending")
    if not isinstance(pending, dict) and pt:
        try:
            loaded = _oauth_serializer().loads(pt, max_age=300)
            if isinstance(loaded, dict):
                pending = loaded
        except Exception:
            pending = None
    if not isinstance(pending, dict):
        return redirect(url_for("auth.login"))
    if time.time() - float(pending.get("created_at") or 0) > 300:
        session.pop("google_2fa_pending", None)
        return redirect(url_for("auth.login"))

    if not pt:
        pt = _oauth_serializer().dumps(pending)

    user = db.session.get(User, int(pending.get("user_id") or 0))
    if not user or user.is_deleted:
        session.pop("google_2fa_pending", None)
        return redirect(url_for("auth.login"))

    error = None
    if request.method == "POST":
        code = (request.form.get("code") or "").strip()
        if not code:
            error = "Please enter your 2FA or recovery code."
        else:
            from musicchain.security.twofa_service import verify_login_second_factor

            res = verify_login_second_factor(
                db.session,
                user,
                otp=code,
                recovery_code=code,
            )
            if res.ok:
                session.pop("google_2fa_pending", None)
                state = pending.get("state") or {}
                _login_google_user(user)
                if state.get("mobile"):
                    from musicchain.security.session_security import get_user_session_version

                    handoff = _issue_handoff(
                        int(user.id),
                        session_version=get_user_session_version(user),
                        twofa_verified=True,
                    )
                    return render_template(
                        "auth/google_mobile_return.html",
                        return_url=_mobile_return_url(state, handoff),
                    )
                return redirect(url_for("main.dashboard"))
            error = res.error or "Invalid 2FA code."

    from flask_wtf.csrf import generate_csrf

    return render_template(
        "auth/google_2fa.html",
        username=user.username,
        error=error,
        csrf_token_value=generate_csrf(),
        pt=pt,
    )


def _username_available(username: str) -> tuple[bool, str]:
    cleaned = (username or "").strip()
    if len(cleaned) < 3 or len(cleaned) > 25:
        return False, "Username must be 3–25 characters."
    if not re.match(r"^[a-zA-Z0-9_]+$", cleaned):
        return False, "Use letters, numbers, and underscores only."
    existing = User.query.filter_by(username=cleaned).first()
    if existing and not existing.is_deleted:
        return False, "Username already taken — pick another nickname."
    if existing and existing.is_deleted:
        return False, "This username belonged to a deleted account and cannot be reused."
    return True, cleaned


@auth_bp.route("/auth/google/start")
def google_start():
    if not _google_configured():
        return jsonify(
            {
                "error": "google_oauth_not_configured",
                "message": "Google sign-in is not configured on this server yet.",
            }
        ), 503

    flow = _google_flow()
    mobile = request.args.get("mobile") in ("1", "true", "yes")
    app_redirect = (request.args.get("app_redirect") or "").strip()

    # Generate authorization URL first so Flow populates flow.code_verifier (PKCE)
    placeholder_state = secrets.token_urlsafe(8)
    authorization_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="select_account",
        state=placeholder_state,
    )
    cv = getattr(flow, "code_verifier", None)
    cv_nonce = _store_pkce_verifier(cv)
    if cv:
        session["google_oauth_cv"] = cv
    state = _encode_state(
        {
            "mobile": mobile,
            "app_redirect": app_redirect or f"{MOBILE_APP_SCHEME}://auth/google",
            "cv_nonce": cv_nonce,
        }
    )
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    parts = urlsplit(authorization_url)
    q = [(k, state if k == "state" else v) for k, v in parse_qsl(parts.query, keep_blank_values=True)]
    authorization_url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(q), parts.fragment))
    return redirect(authorization_url)


@auth_bp.route("/auth/google/callback")
def google_callback():
    if not _google_configured():
        return redirect(url_for("auth.login"))

    state_raw = request.args.get("state", "")
    state = _decode_state(state_raw) or {}

    if request.args.get("error"):
        if state.get("mobile"):
            return redirect(_mobile_return_url(state, error="access_denied"))
        return redirect(url_for("auth.login"))

    flow = _google_flow()
    cv = _pop_pkce_verifier(state.get("cv_nonce")) or session.pop("google_oauth_cv", None)
    if cv:
        flow.code_verifier = cv
    auth_resp = request.url
    if auth_resp.startswith("http://") and (
        request.headers.get("X-Forwarded-Proto", "").lower() == "https"
        or "musicchaini3.com" in (request.host or "").lower()
    ):
        auth_resp = "https://" + auth_resp[len("http://"):]
    flow.fetch_token(authorization_response=auth_resp)

    credentials = flow.credentials
    idinfo = id_token.verify_oauth2_token(
        credentials.id_token,
        google_requests.Request(),
        os.getenv("GOOGLE_CLIENT_ID", "").strip(),
    )

    email = (idinfo.get("email") or "").strip().lower()
    google_sub = str(idinfo.get("sub") or "")
    if not email or not idinfo.get("email_verified"):
        return redirect(url_for("auth.login"))

    user = User.query.filter_by(email=email).first()
    if user and not user.is_deleted:
        if not user.is_verified:
            user.is_verified = True
            safe_commit(db.session)
        return _finish_authenticated(user, state)

    session["google_signup"] = {
        "email": email,
        "google_sub": google_sub,
        "name": idinfo.get("name") or "",
        "picture": idinfo.get("picture") or "",
        "mobile": bool(state.get("mobile")),
        "app_redirect": state.get("app_redirect") or f"{MOBILE_APP_SCHEME}://auth/google",
        "state": state_raw,
    }
    return redirect(
        url_for(
            "auth.google_choose_username",
            mobile=1 if state.get("mobile") else 0,
        )
    )


@auth_bp.route("/auth/google/choose-username", methods=["GET", "POST"])
def google_choose_username():
    pending = session.get("google_signup")
    if not pending:
        return redirect(url_for("auth.login"))

    form = GoogleChooseUsernameForm()
    error = None

    if form.validate_on_submit():
        ok, result = _username_available(form.username.data)
        if not ok:
            error = result
        else:
            username = result
            email = pending["email"]
            if User.query.filter_by(email=email).filter(User.is_deleted == False).first():
                session.pop("google_signup", None)
                user = User.query.filter_by(email=email).first()
                if user:
                    return _finish_authenticated(
                        user,
                        {
                            "mobile": pending.get("mobile"),
                            "app_redirect": pending.get("app_redirect"),
                        },
                    )
                return redirect(url_for("auth.login"))

            new_user = User(
                username=username,
                email=email,
                profile_picture_path=None,
                is_verified=True,
                role_in_music_industry={"signup_via": "google", "google_sub": pending.get("google_sub")},
            )
            new_user.set_password(secrets.token_urlsafe(32))
            db.session.add(new_user)
            if not safe_commit(db.session):
                db.session.rollback()
                error = "Could not create account. Please try again."
            else:
                session.pop("google_signup", None)
                return _finish_authenticated(
                    new_user,
                    {
                        "mobile": pending.get("mobile"),
                        "app_redirect": pending.get("app_redirect"),
                    },
                )

    suggested = (pending.get("name") or "").replace(" ", "_").lower()
    suggested = re.sub(r"[^a-z0-9_]", "", suggested)[:25] or "listener"
    if len(suggested) < 3:
        suggested = f"mc_{secrets.token_hex(2)}"

    return render_template(
        "auth/google_choose_username.html",
        title="Choose your nickname",
        form=form,
        email=pending.get("email"),
        suggested_username=suggested,
        error=error,
        mobile=bool(pending.get("mobile")),
    )


@auth_bp.route("/api/auth/google/handoff", methods=["GET"])
def google_handoff_api():
    """Exchange a one-time OAuth handoff token for a mobile session cookie."""
    from musicchain.security.session_security import get_user_session_version
    from routes.utils.mobile_api import attach_session_cookie_to_json

    token = (request.args.get("token") or "").strip()
    consumed = _consume_handoff(token)
    if not consumed:
        return jsonify(
            {
                "success": False,
                "error": "invalid_handoff",
                "message": "Sign-in link expired. Please try Google sign-in again.",
            }
        ), 401

    user_id, expected_sv, twofa_verified = consumed
    user = db.session.get(User, user_id)
    if user is None or user.is_deleted or get_user_session_version(user) != expected_sv:
        return jsonify({"success": False, "error": "user_not_found"}), 404

    if getattr(user, "twofa_enabled", False) and getattr(user, "twofa_secret", None) and not twofa_verified:
        return jsonify(
            {
                "success": False,
                "error": "twofa_required",
                "message": "2FA is enabled — use email and password sign-in.",
            }
        ), 403

    _login_google_user(user)
    payload = {
        "success": True,
        "message": "Google sign-in complete",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "profile_picture_path": getattr(user, "profile_picture_path", None),
        },
    }
    return attach_session_cookie_to_json(payload, 200)
