"""Unified inbox delivery — DB row, push, email, and post-commit hooks."""

from __future__ import annotations

import logging
from typing import Any, List, Optional

logger = logging.getLogger(__name__)

PENDING_DISPATCH_KEY = "pending_notification_dispatch"


def stage_notification(
    session,
    user_id: int,
    track_id,
    notif_type: str,
    message: str,
    message2: str | None = None,
    group_key: str | None = None,
    pentablock_hash: str | None = None,
) -> Any | None:
    """Add a notification to an open SQLAlchemy session (no commit)."""
    from blockchain_models import Notification
    from routes.helpers.notification_preferences import should_deliver_inbox

    if not should_deliver_inbox(int(user_id), notif_type):
        return None

    notification = Notification(
        user_id=int(user_id),
        track_id=track_id,
        notif_type=notif_type,
        message=message,
        message2=message2,
        is_read=False,
        group_key=group_key,
        pentablock_hash=pentablock_hash,
    )
    session.add(notification)
    try:
        session.flush()
    except Exception as exc:
        logger.warning(
            "notification flush failed type=%s user=%s: %s",
            notif_type,
            user_id,
            exc,
            exc_info=True,
        )
        try:
            from routes.helpers.notification_schema import ensure_notification_columns

            ensure_notification_columns()
            session.flush()
        except Exception:
            logger.warning(
                "notification flush retry failed type=%s user=%s",
                notif_type,
                user_id,
                exc_info=True,
            )
            try:
                session.expunge(notification)
            except Exception:
                pass
            return None

    pending: List[int] = session.info.setdefault(PENDING_DISPATCH_KEY, [])
    if getattr(notification, "id", None):
        pending.append(int(notification.id))
    else:
        pending.append(notification)
    return notification


def dispatch_notification_side_effects(notification) -> None:
    """Push + optional email after the inbox row exists."""
    if notification is None:
        return
    try:
        from routes.helpers.push_notifications import dispatch_push_for_notification

        dispatch_push_for_notification(notification)
    except Exception:
        logger.debug("push dispatch skipped", exc_info=True)
    try:
        from routes.helpers.notification_email import dispatch_notification_email

        dispatch_notification_email(notification)
    except Exception:
        logger.debug("email dispatch skipped", exc_info=True)


def flush_pending_notification_dispatch(session) -> int:
    """Run side effects for notifications staged on this session."""
    from extensions import db
    from blockchain_models import Notification

    pending = session.info.pop(PENDING_DISPATCH_KEY, [])
    if not pending:
        return 0

    sent = 0
    for item in pending:
        row = item if hasattr(item, "message") else None
        if row is None:
            try:
                row = db.session.get(Notification, int(item))
            except Exception:
                row = Notification.query.get(int(item))
        if row is not None:
            dispatch_notification_side_effects(row)
            sent += 1
    return sent


def _pending_notification_ids(pending) -> list[int]:
    ids: list[int] = []
    for item in pending or []:
        if hasattr(item, "id") and getattr(item, "id", None):
            ids.append(int(item.id))
            continue
        try:
            ids.append(int(item))
        except Exception:
            continue
    return ids


def dispatch_notification_ids(notification_ids: list[int]) -> int:
    """Reload notification rows and run push/email side effects."""
    if not notification_ids:
        return 0
    from blockchain_models import Notification

    sent = 0
    for nid in notification_ids:
        try:
            row = Notification.query.get(int(nid))
        except Exception:
            row = None
        if row is None:
            continue
        dispatch_notification_side_effects(row)
        sent += 1
    return sent


def register_notification_commit_hooks(db) -> None:
    """Fire push/email after successful transaction commit."""
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    if getattr(db, "_notification_hooks_registered", False):
        return

    @event.listens_for(Session, "after_commit")
    def _dispatch_after_commit(session) -> None:
        # Pop IDs before any ORM reload — the committing session is expired/unusable
        # for reliable loads; always re-query via the app scoped session.
        pending = session.info.pop(PENDING_DISPATCH_KEY, None)
        ids = _pending_notification_ids(pending)
        if not ids:
            return
        try:
            dispatch_notification_ids(ids)
        except Exception:
            logger.warning("post-commit notification dispatch failed", exc_info=True)

    db._notification_hooks_registered = True
