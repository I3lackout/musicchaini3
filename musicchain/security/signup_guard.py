"""Block junk-bot signups before accounts are created or verification mail is sent."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from musicchain.continuity.filters import is_junk_username

JS_CHALLENGE_COOKIE = "mc_js_ok"
SIGNUP_OPENED_SESSION_KEY = "mc_signup_opened_at"

# Per-IP signup attempts (in-process; resets on worker restart).
_ip_signup_hits: dict[str, tuple[int, datetime]] = {}

HOURLY_SIGNUP_LIMIT = 5
MIN_FORM_SECONDS = 2.5
MAX_FORM_SECONDS = 60 * 60 * 4


@dataclass(frozen=True)
class SignupGuardVerdict:
    allowed: bool
    silent_ok: bool = False
    reason: str = ""
    log_level: str = "warning"

    @classmethod
    def ok(cls) -> SignupGuardVerdict:
        return cls(allowed=True)

    @classmethod
    def block_silent(cls, reason: str) -> SignupGuardVerdict:
        """Pretend success to the client — no account, no outbound mail."""
        return cls(allowed=False, silent_ok=True, reason=reason)

    @classmethod
    def block_visible(cls, reason: str, *, message: str | None = None) -> SignupGuardVerdict:
        return cls(allowed=False, reason=message or reason)


def _client_ip() -> str:
    from flask import request

    for header in ("CF-Connecting-IP", "X-Real-IP", "X-Forwarded-For"):
        raw = (request.headers.get(header) or "").strip()
        if not raw:
            continue
        if header == "X-Forwarded-For":
            return raw.split(",")[0].strip()
        return raw
    return request.remote_addr or "0.0.0.0"


def _signup_rate_limited(ip: str) -> bool:
    now = datetime.utcnow()
    count, first = _ip_signup_hits.get(ip, (0, now))
    if (now - first).total_seconds() > 3600:
        _ip_signup_hits[ip] = (1, now)
        return False
    if count >= HOURLY_SIGNUP_LIMIT:
        return True
    _ip_signup_hits[ip] = (count + 1, first)
    return False


def _honeypot_filled(form: dict[str, Any] | None) -> bool:
    if not form:
        return False
    for key in ("mc_hp_url", "website", "company", "url"):
        if (form.get(key) or "").strip():
            return True
    return False


def _form_timing_ok(session: dict[str, Any] | None) -> bool:
    if not session:
        return True
    opened = session.get(SIGNUP_OPENED_SESSION_KEY)
    if opened is None:
        return False
    try:
        elapsed = time.time() - float(opened)
    except (TypeError, ValueError):
        return False
    return MIN_FORM_SECONDS <= elapsed <= MAX_FORM_SECONDS


def mark_signup_form_opened(session) -> None:
    session[SIGNUP_OPENED_SESSION_KEY] = time.time()
    if hasattr(session, "modified"):
        session.modified = True


def assess_signup_attempt(
    *,
    username: str,
    email: str,
    signup_via: str | None = None,
    form: dict[str, Any] | None = None,
    session: dict[str, Any] | None = None,
    require_js_cookie: bool = False,
    cookies: dict[str, str] | None = None,
    client_ip: str | None = None,
) -> SignupGuardVerdict:
    """Return whether signup may proceed. Junk bots get silent_ok (no mail harassment)."""
    name = (username or "").strip()
    if is_junk_username(name):
        return SignupGuardVerdict.block_silent("junk_username")

    if _honeypot_filled(form):
        return SignupGuardVerdict.block_silent("honeypot")

    ip = client_ip
    if not ip:
        try:
            from flask import has_request_context

            if has_request_context():
                ip = _client_ip()
        except Exception:
            ip = None
    if not ip:
        ip = "0.0.0.0"

    if _signup_rate_limited(ip):
        return SignupGuardVerdict.block_silent("signup_rate_limited")

    via = (signup_via or "").strip().lower()
    if via == "web":
        if require_js_cookie and not (cookies or {}).get(JS_CHALLENGE_COOKIE):
            return SignupGuardVerdict.block_silent("missing_js_challenge")
        if not _form_timing_ok(session):
            return SignupGuardVerdict.block_silent("signup_timing")

    return SignupGuardVerdict.ok()


def should_send_verification_email(user) -> bool:
    """False for junk-bot accounts — never mail victims of forged signups."""
    return not is_junk_username((getattr(user, "username", "") or "").strip())


def log_blocked_signup(verdict: SignupGuardVerdict, *, email: str = "", username: str = "") -> None:
    if verdict.allowed or not verdict.reason:
        return
    try:
        from flask import current_app, request

        from security_waf import record_security_event

        record_security_event(
            f"Signup blocked ({verdict.reason}) user={username!r} email={email!r} "
            f"path={request.path}",
            severity="medium",
            status_code=200 if verdict.silent_ok else 400,
        )
    except Exception:
        try:
            from flask import current_app

            current_app.logger.warning(
                "Signup blocked (%s) user=%r email=%r silent=%s",
                verdict.reason,
                username,
                email,
                verdict.silent_ok,
            )
        except Exception:
            pass
