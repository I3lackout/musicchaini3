"""Helpers for MusicChain mobile JSON clients (Expo / React Native)."""

from __future__ import annotations

from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

from flask import current_app, jsonify, make_response, request, session


MOBILE_API_PREFIXES = (
    "/api/",
    "/api/identity/",
    "/wallet/api/",
    "/cash/api/",
    "/cash/claim",
    "/membership/api/",
    "/on_chain/api/",
    "/i3/api/",
    "/ix3_sc_tunnel/state",
)

IX3_HTML_GET_PATHS = frozenset({
    "/ix3_sc_tunnel",
    "/ix3_sc_tunnel/",
    "/ix3_sc_tunnel/flow",
    "/ix3_sc_tunnel/contracts",
    "/ix3_sc_tunnel/ascend",
    "/ix3_sc_tunnel/musicchain-trade",
})


def is_ix3_json_api_path(path: str) -> bool:
    """JSON/API ix3 routes — HTML tunnel pages should redirect to login when anonymous."""
    if not path.startswith("/ix3_sc_tunnel"):
        return False
    normalized = path.rstrip("/") or "/ix3_sc_tunnel"
    if normalized in IX3_HTML_GET_PATHS:
        return False
    if path == "/ix3_sc_tunnel/state" or path.startswith("/ix3_sc_tunnel/state/"):
        return True
    return True


def is_native_mobile_client(req=None) -> bool:
    """Return True for native mobile app clients (not browser fetches)."""
    req = req or request
    ua = req.headers.get("User-Agent") or ""
    if "MusicChainMobile" in ua or "MusicChaini3Mobile" in ua:
        return True
    if req.headers.get("X-Mobile-App"):
        return True
    return False


def is_mobile_api_request(req=None) -> bool:
    req = req or request
    if is_native_mobile_client(req):
        return True
    if req.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accept = (req.headers.get("Accept") or "").lower()
    if "application/json" in accept and "text/html" not in accept.split(",")[0]:
        return True
    if req.is_json:
        return True
    return False


def is_protected_api_path(path: str) -> bool:
    if is_ix3_json_api_path(path):
        return True
    for prefix in MOBILE_API_PREFIXES:
        if prefix.endswith("/state"):
            if path == prefix or path.startswith(prefix + "/"):
                return True
            continue
        if path.startswith(prefix):
            return True
    return False


def mobile_unauthorized_response():
    """Return JSON 401 for mobile/API clients instead of an HTML login redirect."""
    if is_mobile_api_request() or is_protected_api_path(request.path):
        return jsonify(
            {
                "success": False,
                "error": "authentication_required",
                "message": "Session expired. Please sign in again.",
                "authenticated": False,
            }
        ), 401
    return None


def json_with_session(payload: dict, status: int = 200):
    """JSON response; include session_cookie for native clients when authenticated."""
    from flask_login import current_user

    if current_user.is_authenticated and (
        is_mobile_api_request() or is_protected_api_path(request.path)
    ):
        return attach_session_cookie_to_json(payload, status)
    return jsonify(payload), status


def _cookie_pairs_from_response(resp) -> str:
    headers = []
    if hasattr(resp.headers, "getlist"):
        headers = resp.headers.getlist("Set-Cookie")
    if not headers:
        single = resp.headers.get("Set-Cookie")
        if single:
            headers = [single]
    pairs = [h.split(";", 1)[0].strip() for h in headers if h]
    return "; ".join(p for p in pairs if p)


def attach_session_cookie_to_json(payload: dict, status: int = 200):
    """Serialize Flask session + remember cookies into JSON for native clients."""
    app = current_app._get_current_object()
    if app.config.get("WTF_CSRF_ENABLED", True):
        # Login clears the session before calling us; ensure csrf_token stays
        # populated in the serialized session_cookie so follow-up CSRF POSTs pass.
        try:
            from flask_wtf.csrf import generate_csrf

            generate_csrf()
        except Exception:
            pass
    session.modified = True
    resp = make_response(jsonify(payload), status)
    try:
        app.session_interface.save_session(app, session, resp)
    except Exception:
        pass
    try:
        login_manager = getattr(current_app, "login_manager", None)
        if login_manager is not None and hasattr(login_manager, "_update_remember_cookie"):
            login_manager._update_remember_cookie(resp)
    except Exception:
        pass
    cookie_header = _cookie_pairs_from_response(resp)
    if cookie_header:
        enriched = dict(payload)
        enriched["session_cookie"] = cookie_header
        resp = make_response(jsonify(enriched), status)
        try:
            app.session_interface.save_session(app, session, resp)
        except Exception:
            pass
        try:
            login_manager = getattr(current_app, "login_manager", None)
            if login_manager is not None and hasattr(login_manager, "_update_remember_cookie"):
                login_manager._update_remember_cookie(resp)
        except Exception:
            pass
    return resp


def csrf_token_json_response(token: str, status: int = 200):
    """Return a CSRF token JSON response, including session_cookie for native mobile clients."""
    payload = {"csrf_token": token}
    if is_native_mobile_client():
        return attach_session_cookie_to_json(payload, status)
    return jsonify(payload), status


def is_webview_embed_request(req=None) -> bool:
    """Return True for embedded WebView or Android/PWA web shell requests."""
    req = req or request
    ua = req.headers.get("User-Agent") or ""
    if "MusicChaini3AppWebView" in ua:
        return True
    if req.args.get("app_embed") == "1" or req.args.get("mobile_app") == "1":
        return True
    return False


_PRESERVED_MOBILE_PARAMS = ("app_embed", "mobile_app", "pwa", "desktop", "lang")


def preserve_mobile_query_url(target_url: str, *, req=None, include_embed_defaults: bool = True) -> str:
    """Preserve mobile/embed query flags onto target_url without clobbering existing params."""
    req = req or request
    parts = urlsplit(target_url or "/dashboard")
    existing = parse_qsl(parts.query, keep_blank_values=True)
    keys = {k for k, _ in existing}

    for param in _PRESERVED_MOBILE_PARAMS:
        val = (req.args.get(param) or "").strip()
        if val and param not in keys:
            existing.append((param, val))
            keys.add(param)

    ua = req.headers.get("User-Agent") or ""
    if include_embed_defaults and ("MusicChaini3AppWebView" in ua or req.args.get("app_embed") == "1"):
        for param, default_val in (("app_embed", "1"), ("mobile_app", "1"), ("pwa", "1")):
            if param not in keys:
                existing.append((param, default_val))
                keys.add(param)

    return urlunsplit(("", "", parts.path or "/", urlencode(existing), parts.fragment))


def safe_internal_next_url(raw_next: str | None, default: str = "/dashboard", *, req=None) -> str:
    """Validate an internal relative next URL and preserve mobile/embed query parameters."""
    req = req or request
    raw = (raw_next or "").strip()
    path = unquote(raw.split("?", 1)[0].split("#", 1)[0])
    blocked_prefixes = ("/login", "/signup", "/register", "/logout")
    if (
        not raw
        or not path.startswith("/")
        or path.startswith("//")
        or "\\" in raw
        or any(ord(ch) < 32 for ch in raw)
        or any(part in (".", "..") for part in path.split("/"))
        or any(path.rstrip("/") == b or path.startswith(b + "/") for b in blocked_prefixes)
    ):
        return preserve_mobile_query_url(default, req=req)
    return preserve_mobile_query_url(raw, req=req)


def _extract_cookie_values(raw_cookie_header: str, cookie_name: str) -> list[str]:
    values: list[str] = []
    if not raw_cookie_header or not cookie_name:
        return values
    prefix = f"{cookie_name}="
    for part in raw_cookie_header.split(";"):
        stripped = part.strip()
        if stripped.startswith(prefix):
            val = stripped[len(prefix) :].strip()
            if val.startswith('"') and val.endswith('"') and len(val) >= 2:
                val = val[1:-1]
            if val:
                values.append(val)
    return values


def hydrate_webview_session_before_request(app, db_session, user_model) -> bool:
    """Hydrate Flask-Login session on embedded WebView requests when cookies clash or sync header is sent."""
    if not is_webview_embed_request():
        return False

    from flask_login import current_user

    if getattr(current_user, "is_authenticated", False):
        return False

    from musicchain.security.session_security import (
        load_authenticated_user,
        start_clean_authenticated_session,
        verify_webview_sync_token,
    )

    sync_token = (
        request.headers.get("X-MC-WebView-Sync")
        or request.headers.get("X-WebView-Sync")
        or ""
    ).strip()
    if sync_token:
        user = verify_webview_sync_token(
            sync_token,
            app.config["SECRET_KEY"],
            db_session,
            user_model,
            max_age=180,
        )
        if user is not None:
            start_clean_authenticated_session(user, session, remember=True)
            return True

    raw_cookie = request.headers.get("Cookie") or ""
    session_cookie_name = app.config.get("SESSION_COOKIE_NAME", "session")
    candidates = _extract_cookie_values(raw_cookie, session_cookie_name)
    if len(candidates) > 1:
        serializer = app.session_interface.get_signing_serializer(app)
        if serializer is not None:
            max_age = int(app.permanent_session_lifetime.total_seconds())
            for candidate in reversed(candidates):
                try:
                    data = serializer.loads(candidate, max_age=max_age)
                except Exception:
                    continue
                if not isinstance(data, dict):
                    continue
                raw_uid = data.get("_user_id")
                if not raw_uid:
                    continue
                user = load_authenticated_user(
                    raw_uid, db_session, user_model, use_g_cache=True
                )
                if user is not None:
                    start_clean_authenticated_session(user, session, remember=True)
                    return True
    return False

