"""Resolve and persist visitor language preference."""

from __future__ import annotations

import copy
import json
from typing import Any

DEFAULT_LOCALE = "en"
LANG_COOKIE = "mc_lang"
SESSION_KEY = "mc_locale"
LANG_LOGIN_TOAST_KEY = "mc_lang_login_toast"

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "de": "Deutsch",
    "es": "Español",
    "fr": "Français",
    "pt": "Português",
}

_ACCEPT_FALLBACKS = {
    "de": "de",
    "de-de": "de",
    "de-at": "de",
    "de-ch": "de",
    "es": "es",
    "es-es": "es",
    "es-mx": "es",
    "fr": "fr",
    "fr-fr": "fr",
    "fr-ca": "fr",
    "pt": "pt",
    "pt-pt": "pt",
    "pt-br": "pt",
    "en": "en",
    "en-us": "en",
    "en-gb": "en",
}


def _normalize_locale(raw: str | None) -> str | None:
    code = (raw or "").strip().lower().replace("_", "-")
    if not code:
        return None
    if code in SUPPORTED_LANGUAGES:
        return code
    short = code.split("-", 1)[0]
    if short in SUPPORTED_LANGUAGES:
        return short
    return _ACCEPT_FALLBACKS.get(code) or _ACCEPT_FALLBACKS.get(short)


def _user_meta(user) -> dict[str, Any]:
    raw = getattr(user, "role_in_music_industry", None)
    if isinstance(raw, dict):
        return copy.deepcopy(raw)
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return {}


def _user_saved_locale(user) -> str | None:
    if not user or not getattr(user, "is_authenticated", False):
        return None
    meta = _user_meta(user)
    return _normalize_locale(meta.get("preferred_language"))


def _accept_language_locale() -> str | None:
    from flask import request

    header = (request.headers.get("Accept-Language") or "").strip()
    if not header:
        return None
    parts: list[tuple[str, float]] = []
    for chunk in header.split(","):
        bit = chunk.strip()
        if not bit:
            continue
        if ";q=" in bit:
            lang, _, q_raw = bit.partition(";q=")
            try:
                q = float(q_raw.strip())
            except ValueError:
                q = 1.0
        else:
            lang, q = bit, 1.0
        parts.append((lang.strip().lower(), q))
    parts.sort(key=lambda item: item[1], reverse=True)
    for lang, _q in parts:
        resolved = _normalize_locale(lang)
        if resolved:
            return resolved
    return None


def resolve_content_locale(*, user=None) -> str:
    """User-facing page content + JS popups (not nav/menus)."""
    from flask import g, has_request_context, request, session

    if has_request_context():
        cached = getattr(g, "content_locale", None)
        if cached:
            return str(cached)

    query_locale = _normalize_locale(request.args.get("lang")) if has_request_context() else None
    if query_locale:
        if has_request_context():
            session[SESSION_KEY] = query_locale
            g._locale_persist = query_locale
            g.content_locale = query_locale
        return query_locale

    if has_request_context():
        cookie_locale = _normalize_locale(request.cookies.get(LANG_COOKIE))
        if cookie_locale:
            g.content_locale = cookie_locale
            return cookie_locale

        session_locale = _normalize_locale(session.get(SESSION_KEY))
        if session_locale:
            g.content_locale = session_locale
            return session_locale

    if user is None and has_request_context():
        try:
            from flask_login import current_user

            if current_user.is_authenticated:
                user = current_user
        except Exception:
            user = None

    saved = _user_saved_locale(user)
    if saved:
        if has_request_context():
            from flask import g

            g.content_locale = saved
        return saved

    accepted = _accept_language_locale()
    if accepted:
        result = accepted
    else:
        result = DEFAULT_LOCALE

    if has_request_context():
        from flask import g

        g.content_locale = result
    return result


def resolve_chrome_locale() -> str:
    """Navigation, footer, and settings chrome — follows content language."""
    return resolve_content_locale()


def resolve_locale(*, user=None) -> str:
    """Backward-compatible alias for content locale."""
    return resolve_content_locale(user=user)


def locale_persist_hint() -> str | None:
    from flask import g

    return getattr(g, "_locale_persist", None)


def save_user_locale(user, locale: str) -> None:
    locale = _normalize_locale(locale) or DEFAULT_LOCALE
    meta = _user_meta(user)
    meta["preferred_language"] = locale
    user.role_in_music_industry = meta


def apply_locale_cookie(response, locale: str):
    response.set_cookie(
        LANG_COOKIE,
        locale,
        max_age=60 * 60 * 24 * 400,
        samesite="Lax",
        secure=False,
        httponly=False,
    )
    return response


def mark_lang_login_toast(session) -> None:
    """Show desktop language toast once on the next page after sign-in."""
    session[LANG_LOGIN_TOAST_KEY] = True


def consume_lang_login_toast(session, *, mobile: bool) -> bool:
    if mobile:
        session.pop(LANG_LOGIN_TOAST_KEY, None)
        return False
    return bool(session.pop(LANG_LOGIN_TOAST_KEY, False))
