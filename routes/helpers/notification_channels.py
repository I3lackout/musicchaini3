"""Notification channel classification — system alerts vs messages."""

from __future__ import annotations

import re
from urllib.parse import quote
from markupsafe import Markup, escape

SYSTEM_NOTIF_TYPES = frozenset(
    {
        "system",
        "system_alert",
        "test_pilot",
        "seed_node",
        "testimonial",
        "campaign",
        "security",
        "maintenance",
        "cash_claim",
        "announcement",
        "claim_eligible",
        "new_user",
        "itc_main_mint",
        "trade_offer",
        "membership_upgrade",
        "earnings_13d",
    }
)

NOTIF_TYPE_TITLES = {
    "creator.new_track": "New track",
    "creator.live": "Live now",
    "creator.live_scheduled": "Live session",
    "creator.new_ad": "New ad",
    "creator.membership_upgrade": "Membership upgrade",
    "track.followed_update": "Track update",
    "playtime": "Track play",
    "playtime_own": "Your track play",
    "ad_view": "Ad view",
    "advertising_spend": "Ad view",
    "ad_playtime_own": "Your ad play",
    "ad_rated": "Ad rating",
    "ad_rated_own": "Your ad rating",
    "aia_exchange": "AIA exchange",
    "live_watch": "Live watch",
    "live_playtime_own": "Your live play",
    "live_love": "Live love",
    "live_love_own": "Your live love",
    "live_boost": "Live boost",
    "live_boost_own": "Your live boost",
    "live_tip": "Live tip",
    "live_tip_own": "Your live tip",
    "sia_love": "Session love",
    "sia_love_own": "Your session love",
    "sia_boost": "Session boost",
    "sia_boost_own": "Your session boost",
    "sia_tip": "Session tip",
    "sia_tip_own": "Your session tip",
    "follow": "New follower",
    "t-followed": "Track follow",
    "seed_node": "Seed a Node",
    "claim_eligible": "Eligible claim",
    "new_user": "New user",
    "itc_main_mint": "ITC Main Block",
    "trade_offer": "Trading offer",
    "membership_upgrade": "Membership upgrade",
    "earnings_13d": "13-day earnings",
    "system_alert": "System alert",
    "test_pilot": "Test Pilot",
    "testimonial": "Testimonial",
    "maintenance": "Maintenance",
    "security": "Security",
    "announcement": "Announcement",
}


def notification_channel(notif_type: str | None) -> str:
    """Return ``system`` or ``messages`` for inbox filtering."""
    raw = (notif_type or "").strip().lower()
    if not raw:
        return "messages"
    if raw in SYSTEM_NOTIF_TYPES:
        return "system"
    if raw.startswith("system.") or raw.startswith("test_pilot."):
        return "system"
    if raw.startswith("seed_node") or raw.startswith("testimonial"):
        return "system"
    return "messages"


OUTPUT_NOTIF_TYPES = frozenset(
    {
        "playtime_own",
        "ad_playtime_own",
        "live_playtime_own",
        "aia_exchange",
        "playlist_stream_fee",
    }
)


def notification_direction(notif_type: str | None) -> str | None:
    """Return ``input`` or ``output`` for ``messages`` notifications, else ``None``."""
    raw = (notif_type or "").strip().lower()
    if notification_channel(raw) != "messages":
        return None
    if raw in OUTPUT_NOTIF_TYPES or raw.endswith("_own"):
        return "output"
    return "input"


_IGNORED_LINK_USERNAMES = frozenset({"you", "someone", "a", "an", "the"})
_ACTOR_PREFIX_RE = re.compile(
    r"^(?P<prefix>(?:[^\w@]+\s*)?)"
    r"(?P<user>[A-Za-z0-9_.-]{2,64})"
    r"(?P<rest>\s+(?:is now following you|sent you the\b|watched your\b|rated your\b|"
    r"sent (?:love|boost|tip)\b|played your\b|liked\b|boosted\b|commented\b|"
    r"downloaded\b|followed\b|subscribed\b|greeted\b|poked\b|stalked\b|"
    r"favourited\b|favorited\b|replied\b))"
)
_TO_TARGET_RE = re.compile(
    r"(?P<prefix>\bPInteraction to\s+)(?P<user>[A-Za-z0-9_.-]{2,64})(?P<rest>[!.\s]|$)"
)
_MENTION_RE = re.compile(r"(?P<prefix>@)(?P<user>[A-Za-z0-9_.-]{2,64})")


def _user_profile_anchor(username: str, prefix: str = "") -> str:
    safe_user = escape(username)
    href = f"/user/{quote(username, safe='')}"
    return (
        f'{prefix}<a href="{href}" class="notif-user-link" '
        f'onclick="event.stopPropagation();">{safe_user}</a>'
    )


def linkify_notification_usernames(message: str | None) -> Markup:
    """Escape notification text and linkify recognized usernames to /user/<username>."""
    if not message:
        return Markup("")
    escaped = str(escape(message))
    matched_actor = False

    def _repl_actor(match: re.Match) -> str:
        nonlocal matched_actor
        user = match.group("user")
        if user.lower() in _IGNORED_LINK_USERNAMES:
            return match.group(0)
        matched_actor = True
        return f"{_user_profile_anchor(user, match.group('prefix'))}{match.group('rest')}"

    out = _ACTOR_PREFIX_RE.sub(_repl_actor, escaped, count=1)
    if not matched_actor:
        out = _TO_TARGET_RE.sub(
            lambda m: (
                m.group(0)
                if m.group("user").lower() in _IGNORED_LINK_USERNAMES
                else f"{_user_profile_anchor(m.group('user'), m.group('prefix'))}{m.group('rest')}"
            ),
            out,
            count=1,
        )
    if "<a " not in out:
        out = _MENTION_RE.sub(
            lambda m: _user_profile_anchor(m.group("user"), m.group("prefix")),
            out,
        )
    return Markup(out)


def serialize_notification(row) -> dict:
    channel = notification_channel(getattr(row, "notif_type", None))
    notif_type = getattr(row, "notif_type", None) or ""
    direction = notification_direction(notif_type)
    title = NOTIF_TYPE_TITLES.get(notif_type)
    if not title and notif_type.endswith("_own"):
        base_type = notif_type[:-4]
        base_title = NOTIF_TYPE_TITLES.get(base_type) or base_type.replace("_", " ").capitalize()
        title = f"Your {base_title}"
    title = title or notif_type or "Notification"
    pentablock_hash = getattr(row, "pentablock_hash", None) or getattr(row, "resolved_pentablock_hash", None)
    is_claim = (
        notif_type in ("claim_eligible", "cash_claim")
        or "claim" in notif_type.lower()
        or "claim" in (getattr(row, "message", "") or "").lower()
        or "claim" in (getattr(row, "message2", "") or "").lower()
    )
    action_url = "/cash" if is_claim else None
    return {
        "id": row.id,
        "title": title,
        "message": row.message,
        "message2": getattr(row, "message2", None),
        "read": bool(getattr(row, "is_read", False)),
        "created_at": row.timestamp.isoformat() if row.timestamp else None,
        "track_id": getattr(row, "track_id", None),
        "count": getattr(row, "count", None) or 1,
        "notif_type": getattr(row, "notif_type", None),
        "channel": channel,
        "direction": direction,
        "pentablock_hash": pentablock_hash,
        "action_url": action_url,
    }
