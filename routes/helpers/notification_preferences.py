"""I³ Radio notification preferences — category taxonomy, curated defaults, delivery gates."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# Curated default: My Music + Economy on; Community / dev digests off.
CURATED_DEFAULTS: Dict[str, bool] = {
    "likes": True,
    "comments": True,
    "followers": True,
    "downloads": True,
    "boosts": True,
    "live_sessions": False,
    "economy": True,
    "matrix_313": False,
    "friend_activity": False,
    "beta_features": False,
    "musicchain_news": False,
    "feature_releases": False,
    "weekly_summary": False,
    "monthly_report": False,
    "system_alerts": True,
}

# Cash claim readiness — always create inbox + email/push side effects even if
# the user muted the broader "economy" category (money alerts must not go silent).
CRITICAL_MONEY_ALERT_TYPES = frozenset({"claim_eligible", "cash_claim"})

PREF_SECTIONS = (
    {
        "id": "my_music",
        "title": "🎵 My Music",
        "description": "Activity on your tracks — likes, comments, followers, downloads, boosts.",
        "pref_keys": ("likes", "comments", "followers", "downloads", "boosts"),
    },
    {
        "id": "economy",
        "title": "🏦 Economy",
        "description": "McCC, ITC, Fuel, Gas, playtime rewards, trades, treasury events.",
        "pref_keys": ("economy", "matrix_313"),
    },
    {
        "id": "community",
        "title": "👥 Community",
        "description": "Creators you follow — new tracks, live sessions, ads, track updates.",
        "pref_keys": ("friend_activity", "live_sessions"),
    },
    {
        "id": "development",
        "title": "💡 Development",
        "description": "Beta tests, platform news, feature releases, system maintenance.",
        "pref_keys": ("beta_features", "musicchain_news", "feature_releases", "system_alerts"),
    },
    {
        "id": "digests",
        "title": "📰 Digests",
        "description": "Roll-ups instead of individual pings.",
        "pref_keys": ("weekly_summary", "monthly_report"),
    },
)

PREF_LABELS: Dict[str, str] = {
    "likes": "Likes",
    "comments": "Comments",
    "followers": "Followers",
    "downloads": "Downloads",
    "boosts": "Boosts received",
    "live_sessions": "Live Sessions",
    "economy": "Economy & playtime",
    "matrix_313": "Matrix 313",
    "friend_activity": "Friend activity",
    "beta_features": "Beta features",
    "musicchain_news": "MusicChain news",
    "feature_releases": "Feature releases",
    "weekly_summary": "Weekly summary",
    "monthly_report": "Monthly report",
    "system_alerts": "System alerts",
}

NOTIF_TYPE_TO_PREF: Dict[str, str] = {
    "liked": "likes",
    "commented": "comments",
    "follow": "followers",
    "t-followed": "followers",
    "downloaded": "downloads",
    "boosted": "boosts",
    "track.favourited": "likes",
    "mindblown": "likes",
    "collabwish": "comments",
    "playtime": "economy",
    "playtime_own": "economy",
    "ad_view": "economy",
    "advertising_spend": "economy",
    "ad_playtime_own": "economy",
    "ad_rated": "comments",
    "ad_rated_own": "comments",
    "aia_exchange": "economy",
    "live_watch": "economy",
    "live_playtime_own": "economy",
    "live_love": "likes",
    "live_love_own": "likes",
    "live_boost": "boosts",
    "live_boost_own": "boosts",
    "live_tip": "economy",
    "live_tip_own": "economy",
    "sia_love": "likes",
    "sia_love_own": "likes",
    "sia_boost": "boosts",
    "sia_boost_own": "boosts",
    "sia_tip": "economy",
    "sia_tip_own": "economy",
    "trade_accept": "economy",
    "cash_claim": "economy",
    "claim_eligible": "economy",
    "itc_main_mint": "economy",
    "trade_offer": "economy",
    "earnings_13d": "economy",
    "membership_upgrade": "system_alerts",
    "new_user": "system_alerts",
    "creator.new_track": "friend_activity",
    "creator.live": "live_sessions",
    "creator.live_scheduled": "live_sessions",
    "creator.new_ad": "friend_activity",
    "creator.membership_upgrade": "friend_activity",
    "track.followed_update": "friend_activity",
    "system": "system_alerts",
    "system_alert": "system_alerts",
    "maintenance": "system_alerts",
    "security": "system_alerts",
    "announcement": "musicchain_news",
    "campaign": "musicchain_news",
    "test_pilot": "beta_features",
    "seed_node": "system_alerts",
    "testimonial": "system_alerts",
    "user.account_deleted": "system_alerts",
}


def notif_type_pref_key(notif_type: str | None) -> Optional[str]:
    raw = (notif_type or "").strip().lower()
    if not raw:
        return None
    if raw in NOTIF_TYPE_TO_PREF:
        return NOTIF_TYPE_TO_PREF[raw]
    if raw.endswith("_own") and raw[:-4] in NOTIF_TYPE_TO_PREF:
        return NOTIF_TYPE_TO_PREF[raw[:-4]]
    if raw.startswith("creator."):
        if "live" in raw:
            return "live_sessions"
        return "friend_activity"
    if raw.startswith("system.") or raw.startswith("test_pilot."):
        return "beta_features"
    if raw.startswith("economy.") or raw.startswith("i3ank."):
        return "economy"
    return None


def merged_category_prefs(stored: Optional[Dict[str, Any]]) -> Dict[str, bool]:
    out = dict(CURATED_DEFAULTS)
    if stored:
        for key in CURATED_DEFAULTS:
            if key in stored:
                out[key] = bool(stored[key])
    return out


def pref_sections_for_template():
    """Flatten sections for Jinja (avoid dict `.keys` name clash)."""
    out = []
    for section in PREF_SECTIONS:
        keys = section.get("pref_keys") or section.get("keys") or ()
        out.append(
            {
                "id": section.get("id", ""),
                "title": section.get("title", ""),
                "description": section.get("description", ""),
                "pref_keys": list(keys),
            }
        )
    return out


def notification_preferences_payload(row) -> Dict[str, Any]:
    """JSON payload for web + mobile settings clients."""
    payload = serialize_prefs_row(row)
    payload["sections"] = pref_sections_for_template()
    payload["labels"] = dict(PREF_LABELS)
    payload["curated_defaults"] = dict(CURATED_DEFAULTS)
    return payload


def serialize_prefs_row(row) -> Dict[str, Any]:
    cats = merged_category_prefs(getattr(row, "category_prefs", None) or {})
    return {
        "categories": cats,
        "browser_notifications": bool(getattr(row, "browser_notifications", False)),
        "push_notifications": bool(getattr(row, "push_notifications", False)),
        "email_newsletter": bool(getattr(row, "email_newsletter", False)),
        "onboarding_completed": bool(getattr(row, "onboarding_completed", False)),
        "updated_at": (
            row.updated_at.isoformat() if getattr(row, "updated_at", None) else None
        ),
    }


def _ensure_prefs_table() -> bool:
    """Create user_notification_preferences table if missing (SQLite/MySQL safe)."""
    try:
        from sqlalchemy import inspect, text

        from extensions import db
        from blockchain_models import UserNotificationPreference

        inspector = inspect(db.engine)
        names = set(inspector.get_table_names())
        if UserNotificationPreference.__tablename__ in names:
            return True

        try:
            UserNotificationPreference.__table__.create(db.engine, checkfirst=True)
            db.session.commit()
            return True
        except Exception:
            db.session.rollback()

        dialect = db.engine.dialect.name
        if dialect == "sqlite":
            db.session.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS user_notification_preferences (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id BIGINT NOT NULL UNIQUE,
                        category_prefs JSON NOT NULL,
                        browser_notifications BOOLEAN NOT NULL DEFAULT 0,
                        push_notifications BOOLEAN NOT NULL DEFAULT 0,
                        email_newsletter BOOLEAN NOT NULL DEFAULT 0,
                        onboarding_completed BOOLEAN NOT NULL DEFAULT 0,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
            )
        else:
            db.session.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS user_notification_preferences (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        user_id BIGINT NOT NULL UNIQUE,
                        category_prefs JSON NOT NULL,
                        browser_notifications TINYINT(1) NOT NULL DEFAULT 0,
                        push_notifications TINYINT(1) NOT NULL DEFAULT 0,
                        email_newsletter TINYINT(1) NOT NULL DEFAULT 0,
                        onboarding_completed TINYINT(1) NOT NULL DEFAULT 0,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        INDEX ix_user_notification_preferences_user_id (user_id)
                    )
                    """
                )
            )
        db.session.commit()
        return True
    except Exception as exc:
        logger.warning("ensure prefs table failed: %s", exc)
        try:
            db.session.rollback()
        except Exception:
            pass
        return False


def _fallback_prefs_row(user_id: int):
    """In-memory prefs when DB is unavailable."""

    class _Row:
        category_prefs = dict(CURATED_DEFAULTS)
        browser_notifications = False
        push_notifications = False
        email_newsletter = False
        onboarding_completed = True
        updated_at = None
        user_id = int(user_id)

    return _Row()


def default_prefs_payload() -> Dict[str, Any]:
    return serialize_prefs_row(_fallback_prefs_row(0))


def get_or_create_prefs(user_id: int):
    from extensions import db
    from blockchain_models import Notification, UserNotificationPreference

    uid = int(user_id)
    _ensure_prefs_table()

    try:
        row = UserNotificationPreference.query.filter_by(user_id=uid).first()
        if row is None:
            skip_onboard = (
                Notification.query.filter_by(user_id=uid).limit(1).first() is not None
            )
            row = UserNotificationPreference(
                user_id=uid,
                category_prefs=dict(CURATED_DEFAULTS),
                browser_notifications=False,
                push_notifications=False,
                email_newsletter=False,
                onboarding_completed=skip_onboard,
            )
            db.session.add(row)
            db.session.commit()
        return row
    except Exception as exc:
        logger.warning("notification prefs load failed user=%s: %s", uid, exc)
        try:
            db.session.rollback()
        except Exception:
            pass
        try:
            row = UserNotificationPreference.query.filter_by(user_id=uid).first()
            if row is not None:
                return row
        except Exception:
            pass
        return _fallback_prefs_row(uid)


def should_deliver_inbox(user_id: int, notif_type: str | None) -> bool:
    """Return False when the user muted this notification category."""
    if notif_type in CRITICAL_MONEY_ALERT_TYPES:
        return True
    pref_key = notif_type_pref_key(notif_type)
    if pref_key is None:
        return True
    try:
        row = get_or_create_prefs(int(user_id))
        cats = merged_category_prefs(getattr(row, "category_prefs", None) or {})
        return bool(cats.get(pref_key, CURATED_DEFAULTS.get(pref_key, True)))
    except Exception as exc:
        logger.debug("should_deliver_inbox fallback user=%s: %s", user_id, exc)
        return True


def update_user_prefs(user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
    from extensions import db

    row = get_or_create_prefs(int(user_id))
    if not hasattr(row, "_sa_instance_state"):
        logger.warning("notification prefs save skipped — no DB row user=%s", user_id)
        return default_prefs_payload()

    cats = merged_category_prefs(getattr(row, "category_prefs", None) or {})

    incoming = payload.get("categories") or {}
    if isinstance(incoming, dict):
        for key in CURATED_DEFAULTS:
            if key in incoming:
                cats[key] = bool(incoming[key])
    row.category_prefs = cats

    for field in ("browser_notifications", "push_notifications", "email_newsletter"):
        if field in payload:
            setattr(row, field, bool(payload[field]))

    if payload.get("complete_onboarding"):
        row.onboarding_completed = True

    row.updated_at = datetime.utcnow()
    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning("notification prefs save failed user=%s: %s", user_id, exc)
        return default_prefs_payload()
    return serialize_prefs_row(row)
