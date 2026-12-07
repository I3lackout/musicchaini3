"""
Mobile web app helpers — template pick + curated in-app search index.
"""

from __future__ import annotations

from typing import Any

_MOBILE_UA_MARKERS = (
    "mobile",
    "android",
    "iphone",
    "ipod",
    "webos",
    "blackberry",
    "opera mini",
    "iemobile",
    "windows phone",
    "ipad",
    "crios",
    "fxios",
    "samsungbrowser",
    "kindle",
    "silk/",
    "musicchaini3mobile",
)

# Curated mobile shell search — no I3lockchain, no “all links” index dump.
MOBILE_WEB_SEARCH_ENTRIES: list[dict[str, Any]] = [
    {
        "label": "🚀 Frontpage",
        "endpoint": "frontpage",
        "keywords": ["frontpage", "front", "welcome", "start", "overview", "news", "instagram"],
    },
    {
        "label": "👋 Welcome",
        "endpoint": "welcome",
        "keywords": ["welcome", "hello", "intro", "home"],
    },
    {
        "label": "⚙️ Settings",
        "label_key": "nav.settings",
        "endpoint": "settings",
        "keywords": ["settings", "account", "language", "sprache", "profile", "security", "password", "email", "avatar"],
        "auth": True,
    },
    {
        "label": "⚠️ Disclaimer",
        "endpoint": "disclaimer",
        "keywords": ["disclaimer", "legal", "policy", "terms", "notice", "liability"],
    },
    {
        "label": "🖼️ Profile picture",
        "endpoint": "upload_profile_picture_page",
        "keywords": ["profile picture", "avatar", "photo", "image", "upload"],
        "auth": True,
    },
    {
        "label_key": "settings.language",
        "endpoint": "settings",
        "keywords": ["language", "translate", "translation", "idioma", "langue", "locale"],
        "auth": True,
    },
    {
        "label": "📊 Dashboard",
        "endpoint": "dashboard",
        "keywords": ["dashboard", "dash", "stats", "overview", "metrics"],
    },
    {
        "label": "🎧 MusicChain",
        "endpoint": "musicchain",
        "keywords": ["musicchain", "chain", "player", "listen"],
    },
    {
        "label": "🌊 Stream",
        "endpoint": "stream",
        "keywords": ["stream", "radio", "live stream"],
    },
    {
        "label": "📚 Library",
        "endpoint": "library",
        "keywords": ["library", "tracks", "collection"],
    },
    {
        "label": "🎫 Membership",
        "endpoint": "membership",
        "keywords": ["membership", "tier", "upgrade", "badge"],
    },
    {
        "label": "💰 Cash",
        "endpoint": "cash",
        "keywords": ["cash", "claim", "rewards", "mccc", "fuel", "gas"],
    },
    {
        "label": "👛 Wallet",
        "endpoint": "wallet",
        "keywords": ["wallet", "balance", "tokens"],
    },
    {
        "label": "🛒 Shop",
        "endpoint": "shop",
        "keywords": ["shop", "store", "buy"],
    },
    {
        "label": "🔴 Live",
        "endpoint": "live_session",
        "keywords": ["live", "session", "broadcast"],
    },
    {
        "label": "📢 Advertising",
        "endpoint": "advertising_discovery",
        "keywords": ["advertising", "ads", "campaign"],
    },
    {
        "label": "📰 Feed",
        "endpoint": "feed",
        "keywords": ["feed", "activity", "timeline"],
    },
    {
        "label": "⚖️ Trading",
        "endpoint": "trading_market",
        "keywords": ["trading", "trade", "market", "exchange"],
    },
    {
        "label": "📈 Analytics",
        "endpoint": "start",
        "endpoint_kwargs": {"username": "__self__"},
        "keywords": ["analytics", "stats", "charts", "insights"],
        "auth": True,
    },
    {
        "label": "🔑 Login",
        "endpoint": "login",
        "keywords": ["login", "sign in", "signin"],
        "guest_only": True,
    },
    {
        "label": "📝 Sign up",
        "endpoint": "signup",
        "keywords": ["signup", "register", "join"],
        "guest_only": True,
    },
]


def is_mobile_web_request() -> bool:
    from flask import request
    from flask_login import current_user

    if request.args.get("desktop") == "1":
        return False
    if request.args.get("pwa") or request.args.get("mobile_app"):
        return True
    ua = (request.user_agent.string or "").lower()
    if any(marker in ua for marker in _MOBILE_UA_MARKERS):
        return True
    return False


def mobile_template(desktop_path: str, mobile_path: str) -> str:
    """Pick ``templates/mobile/…`` on mobile web, desktop template otherwise."""
    if is_mobile_web_request():
        return mobile_path
    return desktop_path


def build_mobile_web_search_index() -> list[dict[str, str]]:
    from flask import url_for
    from flask_login import current_user

    from application.legacy_routing import legacy_url_for
    from musicchain.i18n.catalog import translate
    from musicchain.i18n.site_locale import resolve_content_locale

    try:
        locale = resolve_content_locale()
    except Exception:
        locale = "en"
    out: list[dict[str, str]] = []
    for entry in MOBILE_WEB_SEARCH_ENTRIES:
        if entry.get("auth") and not current_user.is_authenticated:
            continue
        if entry.get("guest_only") and current_user.is_authenticated:
            continue
        kwargs = dict(entry.get("endpoint_kwargs") or {})
        if kwargs.get("username") == "__self__":
            if not current_user.is_authenticated:
                continue
            kwargs["username"] = current_user.username
        try:
            if entry.get("endpoint"):
                path = legacy_url_for(entry["endpoint"], **kwargs)
            else:
                continue
        except Exception:
            try:
                path = url_for(entry["endpoint"], **kwargs)
            except Exception:
                continue
        out.append(
            {
                "label": translate(entry["label_key"], locale)
                if entry.get("label_key")
                else str(entry["label"]),
                "path": path,
                "keywords": " ".join(entry.get("keywords") or []),
            }
        )
    return out
