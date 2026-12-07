"""Helpers for rendering membership tier, triad role, and EventChain badges next to usernames."""

from __future__ import annotations

from collections.abc import Mapping

from flask import g, has_app_context, has_request_context, request
from markupsafe import Markup, escape

from blockchain_models import TIER_ICONS, User
from routes.tier.tier_functions import resolve_tier

MEMBERSHIP_TIER_ICONS = {
    **TIER_ICONS,
    "Pearl": "🦪",
}

_ROLE_BADGE_META = {
    "creator": ("🎨", "Creator"),
    "contributor": ("🤝", "Contributor"),
    "activist": ("🎧", "Activist"),
}

_IGNORED_USERNAMES = ("unknown", "n/a", "system", "musicchain")


def membership_display_tier(user):
    """Resolve the effective membership tier for template lookups."""
    if isinstance(user, Mapping):
        user = user.get("user_obj") or user
    tier = resolve_tier(user)
    return tier if tier in MEMBERSHIP_TIER_ICONS else "Iron"


def _lookup_user_by_username(username: str):
    return User.query.filter_by(username=username).first()


def _request_cache(attr: str) -> dict | None:
    if not has_request_context():
        return None
    req = request._get_current_object()
    cache = getattr(req, attr, None)
    if cache is None:
        cache = {}
        setattr(req, attr, cache)
    return cache


def _resolve_user(user_or_username):
    """Resolve a User object, user mapping, or username string using a per-request cache."""
    if not user_or_username:
        return None, None
    user_cache = _request_cache("_mc_user_badge_user_cache")

    if isinstance(user_or_username, Mapping):
        nested = user_or_username.get("user_obj") or user_or_username.get("user")
        if nested is not None and nested is not user_or_username:
            return _resolve_user(nested)
        username = user_or_username.get("username")
        if username:
            return _resolve_user(str(username))
        return None, None

    if isinstance(user_or_username, str):
        username = user_or_username.strip()
        if not username or username.lower() in _IGNORED_USERNAMES:
            return None, None
        cache_key = username.lower()
        if user_cache is not None and cache_key in user_cache:
            return user_cache[cache_key], cache_key
        user = _lookup_user_by_username(username)
        if user_cache is not None:
            user_cache[cache_key] = user
        return user, cache_key

    uname = getattr(user_or_username, "username", None)
    cache_key = str(uname).strip().lower() if uname else None
    if user_cache is not None and cache_key and cache_key not in user_cache:
        user_cache[cache_key] = user_or_username
    return user_or_username, cache_key


def _resolve_badge_surface(surface: str | None = None) -> str:
    if surface in ("musicchain", "stream", "all"):
        return surface
    if has_request_context():
        path = (getattr(request, "path", "") or "").lower()
        if path.startswith("/stream"):
            return "stream"
    return "musicchain"


def _query_user_eventchain_badges(user_id: int, surface: str) -> list[dict]:
    if not has_app_context():
        return []
    try:
        from extensions import db
        from musicchain.events.event_chain_foundation import (
            MAX_FEATURED_BADGES,
            EventBadgeAward,
        )

        query = db.session.query(EventBadgeAward).filter(
            EventBadgeAward.user_id == int(user_id)
        )
        if surface == "stream":
            query = query.filter(EventBadgeAward.show_in_stream == True)  # noqa: E712
        elif surface == "musicchain":
            query = query.filter(EventBadgeAward.show_in_musicchain == True)  # noqa: E712

        rows = (
            query.order_by(
                EventBadgeAward.is_featured.desc(),
                EventBadgeAward.serial_number.asc(),
                EventBadgeAward.id.asc(),
            )
            .limit(MAX_FEATURED_BADGES * 4)
            .all()
        )
        if not rows:
            return []
        featured = [r for r in rows if bool(r.is_featured)]
        chosen = (featured if featured else rows)[:MAX_FEATURED_BADGES]
        return [
            {
                "id": int(r.id),
                "badge_code": str(r.badge_code),
                "collection_slug": str(r.collection_slug),
                "serial_number": int(r.serial_number),
                "is_featured": bool(r.is_featured),
            }
            for r in chosen
        ]
    except Exception:
        return []


def get_user_eventchain_badges(user_or_username, *, surface: str | None = None) -> list[dict]:
    """Return visible EventChain badges (e.g. GC-0001) for a user on the requested surface."""
    user, _ = _resolve_user(user_or_username)
    if not user:
        return []
    user_id = getattr(user, "id", None)
    if user_id is None:
        return []
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return []

    resolved_surface = _resolve_badge_surface(surface)
    cache = _request_cache("_mc_user_eventchain_badges_cache")
    cache_key = (uid, resolved_surface)
    if cache is not None and cache_key in cache:
        return cache[cache_key]

    badges = _query_user_eventchain_badges(uid, resolved_surface)
    if cache is not None:
        cache[cache_key] = badges
    return badges


def get_user_badge_and_role(user_or_username):
    """Return (tier_name, tier_icon, triad_role) for a User or username string."""
    if not user_or_username:
        return None

    cache = None
    if has_request_context():
        cache = getattr(g, "_user_badge_role_cache", None)
        if cache is None:
            cache = {}
            g._user_badge_role_cache = cache

    user, cache_key = _resolve_user(user_or_username)
    if cache is not None and cache_key and cache_key in cache:
        return cache[cache_key]
    if not user:
        if cache is not None and cache_key:
            cache[cache_key] = None
        return None

    tier = membership_display_tier(user)
    icon = MEMBERSHIP_TIER_ICONS.get(tier, "🛠️")

    triad_role = "activist"
    try:
        from routes.helpers.helpers_complete import build_user_status_payload

        status = build_user_status_payload(user)
        primary = str(status.get("primary") or "").lower()
        roles = {
            str(r.get("id") if isinstance(r, dict) else r or "").lower()
            for r in (status.get("roles") or [])
        }
        if primary in ("contributor", "creator", "activist"):
            triad_role = primary
        elif "contributor" in roles:
            triad_role = "contributor"
        elif "creator" in roles:
            triad_role = "creator"
        else:
            triad_role = "activist"
    except Exception:
        triad_role = "activist"

    result = (tier, icon, triad_role)
    if cache is not None and cache_key:
        cache[cache_key] = result
    return result


def render_user_badges(user_or_username, *, surface: str | None = None):
    """Render compact membership tier, triad role, and EventChain badges."""
    info = get_user_badge_and_role(user_or_username)
    if not info:
        return Markup("")
    tier, icon, triad_role = info
    role_icon, role_label = _ROLE_BADGE_META.get(triad_role, ("🎧", "Activist"))

    ec_badges = get_user_eventchain_badges(user_or_username, surface=surface)
    ec_html = ""
    if ec_badges:
        ec_parts = []
        for b in ec_badges:
            code = escape(str(b.get("badge_code") or ""))
            col = escape(str(b.get("collection_slug") or "eventchain"))
            featured_cls = " is-featured" if b.get("is_featured") else ""
            ec_parts.append(
                f'<span class="mc-user-event-badge{featured_cls}" '
                f'title="EventChain: {code} ({col})">⛓️&nbsp;{code}</span>'
            )
        ec_html = "".join(ec_parts)

    return Markup(
        f'<span class="mc-user-meta-badges">'
        f'<span class="mc-user-badge mc-tier-{escape(tier.lower())}" title="Membership: {escape(tier)}">{icon}&nbsp;{escape(tier)}</span>'
        f'<span class="mc-user-role mc-role-{escape(triad_role)}" title="Role: {escape(role_label)}">{role_icon}&nbsp;{escape(role_label)}</span>'
        f'{ec_html}'
        f'</span>'
    )
