"""Online presence: last_seen updates and active user counts for dashboard."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from flask import g
from flask_login import current_user
from sqlalchemy import func, or_

from blockchain_models import db

logger = logging.getLogger(__name__)

# Match Live-313 matrix active-listener window.
DEFAULT_PRESENCE_WINDOW_MINUTES = 15

# Throttle DB writes: at most one last_seen commit per user per interval.
_TOUCH_INTERVAL_SEC = 60
_last_touch_at: dict[int, datetime] = {}


def _listening_activity_at():
    """Best-effort last activity timestamp for a user_listening row."""
    from blockchain_models import UserListening

    return func.coalesce(
        UserListening.last_listen_at,
        UserListening.last_committed_at,
        UserListening.listened_at,
        UserListening.timestamp,
    )


def count_active_listeners(minutes: int = DEFAULT_PRESENCE_WINDOW_MINUTES) -> int:
    """Distinct users with recent listening activity (same signal as Live-313 matrix)."""
    from blockchain_models import UserListening

    threshold = datetime.utcnow() - timedelta(minutes=minutes)
    activity_at = _listening_activity_at()
    try:
        active = (
            db.session.query(func.count(func.distinct(UserListening.user_id)))
            .filter(activity_at >= threshold)
            .scalar()
        )
        return int(active or 0)
    except Exception as exc:
        logger.debug("active listener count failed: %s", exc)
        return 0


def touch_user_presence(user=None, *, commit: bool = True) -> None:
    """Persist last_seen for an authenticated user (throttled)."""
    user = user or current_user
    if user is None or not getattr(user, "is_authenticated", False):
        return
    if getattr(g, "_presence_touched", False):
        return
    g._presence_touched = True

    uid = int(user.id)
    now = datetime.utcnow()
    prev = _last_touch_at.get(uid)
    if prev and (now - prev).total_seconds() < _TOUCH_INTERVAL_SEC:
        return

    try:
        from blockchain_models import User

        user.last_seen = now
        if commit:
            db.session.commit()
        _last_touch_at[uid] = now
    except Exception as exc:
        db.session.rollback()
        logger.debug("presence touch failed for user %s: %s", uid, exc)


def get_online_users_count(minutes: int = DEFAULT_PRESENCE_WINDOW_MINUTES) -> int:
    """
    Distinct users active within the window.

    Signals: last_seen, active play sessions, recent listening commits,
    and recent user_listening activity (Live-313 matrix parity).
    """
    from blockchain_models import User, UserListening

    threshold = datetime.utcnow() - timedelta(minutes=minutes)
    active_ids: set[int] = set()

    try:
        for (uid,) in (
            db.session.query(User.id)
            .filter(
                User.is_deleted == False,
                User.last_seen.isnot(None),
                User.last_seen >= threshold,
            )
            .all()
        ):
            active_ids.add(int(uid))
    except Exception as exc:
        logger.debug("last_seen presence query failed: %s", exc)

    try:
        from blockchain_models import PlaySessionModel, User

        for (uid,) in (
            db.session.query(PlaySessionModel.user_id)
            .join(User, PlaySessionModel.user_id == User.id)
            .filter(
                User.is_deleted == False,
                PlaySessionModel.is_active == True,
                PlaySessionModel.finished == False,
                PlaySessionModel.last_update >= threshold,
            )
            .distinct()
            .all()
        ):
            active_ids.add(int(uid))
    except Exception as exc:
        logger.debug("play session presence query failed: %s", exc)

    try:
        from blockchain_models import BlockModel, User

        for (uid,) in (
            db.session.query(BlockModel.creator_id)
            .join(User, BlockModel.creator_id == User.id)
            .filter(
                User.is_deleted == False,
                BlockModel.block_type == "listenings",
                BlockModel.timestamp >= threshold,
                BlockModel.creator_id.isnot(None),
            )
            .distinct()
            .all()
        ):
            if uid:
                active_ids.add(int(uid))
    except Exception as exc:
        logger.debug("listening block presence query failed: %s", exc)

    try:
        activity_at = _listening_activity_at()
        for (uid,) in (
            db.session.query(UserListening.user_id)
            .join(User, UserListening.user_id == User.id)
            .filter(User.is_deleted == False, activity_at >= threshold)
            .distinct()
            .all()
        ):
            if uid:
                active_ids.add(int(uid))
    except Exception as exc:
        logger.debug("user_listening presence query failed: %s", exc)

    return len(active_ids)


def presence_snapshot(minutes: int = DEFAULT_PRESENCE_WINDOW_MINUTES) -> dict:
    """JSON-friendly presence stats for dashboard polling."""
    online = get_online_users_count(minutes=minutes)
    active_listeners = count_active_listeners(minutes=minutes)
    from blockchain_models import User

    total_users = (
        db.session.query(func.count(User.id))
        .filter(or_(User.is_deleted == False, User.is_deleted.is_(None)))
        .scalar()
        or 0
    )
    return {
        "online_users": online,
        "active_listeners": active_listeners,
        "total_users": int(total_users),
        "window_minutes": minutes,
        "as_of": datetime.utcnow().isoformat() + "Z",
    }
