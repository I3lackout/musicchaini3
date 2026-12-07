"""Expo push delivery for I³ Radio mobile notifications."""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_PUSH_CHUNK = 100

_pending_push_rows: List[Any] = []


def _expo_access_token() -> Optional[str]:
    token = (os.getenv("EXPO_ACCESS_TOKEN") or "").strip()
    return token or None


def register_push_token(
    user_id: int,
    expo_push_token: str,
    *,
    platform: Optional[str] = None,
    device_label: Optional[str] = None,
) -> Dict[str, Any]:
    from extensions import db
    from blockchain_models import UserPushToken

    token = (expo_push_token or "").strip()
    if not token or not token.startswith("ExponentPushToken["):
        raise ValueError("Invalid Expo push token")

    uid = int(user_id)
    row = UserPushToken.query.filter_by(expo_push_token=token).first()
    if row is None:
        row = UserPushToken(
            user_id=uid,
            expo_push_token=token,
            platform=(platform or "unknown")[:16],
            device_label=(device_label or "")[:128] or None,
            is_active=True,
        )
        db.session.add(row)
    else:
        row.user_id = uid
        row.platform = (platform or row.platform or "unknown")[:16]
        if device_label:
            row.device_label = device_label[:128]
        row.is_active = True
        row.updated_at = datetime.utcnow()
    db.session.commit()
    return {"ok": True, "token_id": row.id}


def unregister_push_token(user_id: int, expo_push_token: Optional[str] = None) -> int:
    from extensions import db
    from blockchain_models import UserPushToken

    query = UserPushToken.query.filter_by(user_id=int(user_id), is_active=True)
    if expo_push_token:
        query = query.filter_by(expo_push_token=expo_push_token.strip())
    updated = query.update({"is_active": False, "updated_at": datetime.utcnow()}, synchronize_session=False)
    db.session.commit()
    return int(updated or 0)


def active_push_tokens(user_id: int) -> List[str]:
    from blockchain_models import UserPushToken

    return [
        row.expo_push_token
        for row in UserPushToken.query.filter_by(
            user_id=int(user_id),
            is_active=True,
        ).all()
        if row.expo_push_token
    ]


def user_push_enabled(user_id: int) -> bool:
    try:
        from routes.helpers.notification_preferences import get_or_create_prefs

        row = get_or_create_prefs(int(user_id))
        return bool(getattr(row, "push_notifications", False))
    except Exception as exc:
        logger.debug("user_push_enabled fallback user=%s: %s", user_id, exc)
        return False


def _notification_title(notif_type: Optional[str]) -> str:
    from routes.helpers.notification_channels import NOTIF_TYPE_TITLES, notification_channel

    raw = (notif_type or "").strip()
    if raw in NOTIF_TYPE_TITLES:
        return NOTIF_TYPE_TITLES[raw]
    if raw.startswith("creator."):
        return "MusicChain creator update"
    if raw == "playtime":
        return "Economy · playtime"
    if notification_channel(raw) == "system":
        return "MusicChain system alert"
    return "MusicChain I³ Radio"


def queue_push_for_notification(notification) -> None:
    """Stage push until batch flush (creator_alerts) or send immediately."""
    if notification is not None:
        _pending_push_rows.append(notification)


def flush_pending_push_notifications() -> int:
    rows = list(_pending_push_rows)
    _pending_push_rows.clear()
    sent = 0
    for row in rows:
        if dispatch_push_for_notification(row):
            sent += 1
    return sent


def clear_pending_push_notifications() -> None:
    _pending_push_rows.clear()


def dispatch_push_for_notification(notification) -> bool:
    if notification is None:
        return False
    user_id = getattr(notification, "user_id", None)
    if not user_id:
        return False

    from routes.helpers.notification_preferences import CRITICAL_MONEY_ALERT_TYPES

    notif_type = getattr(notification, "notif_type", None)
    tokens = active_push_tokens(int(user_id))
    if not tokens:
        return False

    # Cash-claim eligibility is a critical offline alert: if the app registered a
    # push token, deliver to the OS notification tray.
    if notif_type not in CRITICAL_MONEY_ALERT_TYPES and not user_push_enabled(int(user_id)):
        return False

    title = _notification_title(notif_type)
    body = getattr(notification, "message", None) or title
    message2 = getattr(notification, "message2", None)
    if message2:
        body = f"{body}\n{message2}"

    data = {
        "notification_id": getattr(notification, "id", None),
        "notif_type": notif_type,
        "track_id": getattr(notification, "track_id", None),
        "channel": "messages",
    }
    channel_id = "i3-radio"
    if notif_type in CRITICAL_MONEY_ALERT_TYPES:
        data["screen"] = "Cash"
        data["channel"] = "system"
        channel_id = "cash-claim"
    else:
        try:
            from routes.helpers.notification_channels import notification_channel

            data["channel"] = notification_channel(notif_type)
        except Exception:
            pass

    return _send_expo_push(
        tokens,
        title=title[:120],
        body=body[:240],
        data=data,
        channel_id=channel_id,
    )


def _send_expo_push(
    tokens: List[str],
    *,
    title: str,
    body: str,
    data: Optional[Dict[str, Any]] = None,
    channel_id: str = "i3-radio",
) -> bool:
    if not tokens:
        return False

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    access = _expo_access_token()
    if access:
        headers["Authorization"] = f"Bearer {access}"

    android_channel = (channel_id or "i3-radio").strip() or "i3-radio"
    ok_any = False
    for i in range(0, len(tokens), EXPO_PUSH_CHUNK):
        chunk = tokens[i : i + EXPO_PUSH_CHUNK]
        messages = [
            {
                "to": token,
                "title": title,
                "body": body,
                "sound": "default",
                "priority": "high",
                "channelId": android_channel,
                # Keep the alert visible in the OS tray even if the app is backgrounded.
                "ttl": 60 * 60 * 12,
                "_displayInForeground": True,
                "data": data or {},
            }
            for token in chunk
        ]
        payload = json.dumps(messages).encode("utf-8")
        req = urllib.request.Request(
            EXPO_PUSH_URL,
            data=payload,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = resp.read().decode("utf-8")
            result = json.loads(raw)
            tickets = result.get("data") if isinstance(result, dict) else result
            if isinstance(tickets, list):
                for ticket, token in zip(tickets, chunk):
                    if isinstance(ticket, dict) and ticket.get("status") == "ok":
                        ok_any = True
                    elif isinstance(ticket, dict):
                        details = ticket.get("details") or {}
                        if details.get("error") == "DeviceNotRegistered":
                            _deactivate_token(token)
            elif result.get("status") == "ok":
                ok_any = True
        except urllib.error.HTTPError as exc:
            logger.warning("Expo push HTTP error: %s", exc)
        except Exception as exc:
            logger.warning("Expo push failed: %s", exc)
    return ok_any


def _deactivate_token(expo_push_token: str) -> None:
    try:
        from extensions import db
        from blockchain_models import UserPushToken

        UserPushToken.query.filter_by(expo_push_token=expo_push_token).update(
            {"is_active": False, "updated_at": datetime.utcnow()},
            synchronize_session=False,
        )
        db.session.commit()
    except Exception as exc:
        logger.debug("deactivate push token failed: %s", exc)
        try:
            db.session.rollback()
        except Exception:
            pass
