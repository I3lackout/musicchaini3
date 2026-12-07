from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
import logging

from extensions import csrf, db
from blockchain_models import Notification
from routes.helpers.notification_channels import NOTIF_TYPE_TITLES, notification_channel, serialize_notification
from routes.helpers.notification_preferences import (
    CURATED_DEFAULTS,
    PREF_LABELS,
    PREF_SECTIONS,
    get_or_create_prefs,
    notification_preferences_payload,
    pref_sections_for_template,
    serialize_prefs_row,
    update_user_prefs,
)

logger = logging.getLogger(__name__)
notifications_bp = Blueprint("notifications", __name__)


def _safe_commit():
    try:
        db.session.commit()
        return True
    except Exception:
        db.session.rollback()
        return False


def _sync_claim_alerts_for_current_user() -> None:
    """Queue claim-ready inbox + push rows before inbox polls (any page / mobile app)."""
    try:
        from routes.helpers.system_alerts import sync_claim_eligible_alert_for_user

        sync_claim_eligible_alert_for_user(current_user)
    except Exception as exc:
        logger.debug("claim alert sync skipped: %s", exc)


def _inbox_rows(notifications):
    """Enrich ORM rows for template channel tabs + titles."""
    rows = []
    for n in notifications:
        notif_type = getattr(n, "notif_type", None) or ""
        rows.append(
            {
                "id": n.id,
                "message": n.message,
                "message2": getattr(n, "message2", None),
                "timestamp": n.timestamp,
                "is_read": bool(n.is_read),
                "notif_type": notif_type,
                "track_id": getattr(n, "track_id", None),
                "channel": notification_channel(notif_type),
                "title": NOTIF_TYPE_TITLES.get(notif_type) or notif_type or "Notification",
                "pentablock_hash": getattr(n, "pentablock_hash", None)
                or getattr(n, "resolved_pentablock_hash", None),
            }
        )
    return rows


@notifications_bp.route("/notifications/")
@login_required
def notifications():
    title = "MusicChain - Notifications"

    # Visiting the inbox clears the unread bell (legacy monolith behaviour).
    Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False,
    ).update({"is_read": True}, synchronize_session=False)
    _safe_commit()

    user_notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.timestamp.desc())
        .limit(200)
        .all()
    )
    from blockchain_models import prefetch_resolved_pentablock_hashes
    prefetch_resolved_pentablock_hashes(user_notifications)

    return render_template(
        "notifications.html",
        notifications=_inbox_rows(user_notifications),
        title=title,
        user=current_user,
    )


@notifications_bp.route("/notifications/mark_all_read", methods=["POST"])
@csrf.exempt
@login_required
def mark_all_notifications_read():
    updated = (
        Notification.query.filter_by(
            user_id=current_user.id,
            is_read=False,
        )
        .update({"is_read": True}, synchronize_session=False)
    )
    _safe_commit()
    return jsonify({"ok": True, "updated": int(updated or 0)})


@notifications_bp.route("/notification/<int:notif_id>/read", methods=["POST"])
@csrf.exempt
@login_required
def mark_notification_read(notif_id: int):
    notif = Notification.query.filter_by(id=notif_id, user_id=current_user.id).first()
    if notif is None:
        return jsonify({"ok": False, "error": "not found"}), 404
    notif.is_read = True
    _safe_commit()
    return jsonify({"ok": True})


@notifications_bp.route("/notifications/unread_count")
@login_required
def unread_notif_count():
    count = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()
    return jsonify({"count": count})


@notifications_bp.route("/settings/notifications/")
@notifications_bp.route("/notifications/settings/")
@login_required
def notification_settings():
    try:
        row = get_or_create_prefs(current_user.id)
        prefs = serialize_prefs_row(row)
    except Exception as exc:
        logger.exception("notification_settings failed: %s", exc)
        from routes.helpers.notification_preferences import default_prefs_payload

        prefs = default_prefs_payload()
    return render_template(
        "notification_settings.html",
        title="MusicChain — Notification Settings",
        prefs=prefs,
        pref_sections=pref_sections_for_template(),
        pref_labels=PREF_LABELS,
        curated_defaults=CURATED_DEFAULTS,
    )


@notifications_bp.route("/api/notifications")
@login_required
def notifications_api_list():
    """Mobile + SPA inbox — optional ?channel=system|messages."""
    _sync_claim_alerts_for_current_user()
    channel = (request.args.get("channel") or "all").strip().lower()
    limit = min(int(request.args.get("limit") or 80), 200)

    rows = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.timestamp.desc())
        .limit(limit * 3)
        .all()
    )
    from blockchain_models import prefetch_resolved_pentablock_hashes
    prefetch_resolved_pentablock_hashes(rows)

    serialized = []
    for row in rows:
        item = serialize_notification(row)
        if channel in ("system", "messages") and item.get("channel") != channel:
            continue
        serialized.append(item)
        if len(serialized) >= limit:
            break

    unread_groups = (
        db.session.query(Notification.notif_type, db.func.count(Notification.id))
        .filter_by(user_id=current_user.id, is_read=False)
        .group_by(Notification.notif_type)
        .all()
    )
    system_unread = 0
    messages_unread = 0
    for ntype, cnt in unread_groups:
        ch = notification_channel(ntype)
        if ch == "system":
            system_unread += int(cnt or 0)
        else:
            messages_unread += int(cnt or 0)
    unread = system_unread + messages_unread

    return jsonify(
        {
            "notifications": serialized,
            "unread_count": int(unread),
            "system_unread_count": int(system_unread),
            "messages_unread_count": int(messages_unread),
            "total": len(serialized),
        }
    )


@notifications_bp.route("/api/notifications/recent")
@login_required
def notifications_api_recent():
    """Desktop toast poll — unread system alerts since ?after_id=."""
    _sync_claim_alerts_for_current_user()
    channel = (request.args.get("channel") or "system").strip().lower()
    after_id = int(request.args.get("after_id") or 0)
    limit = min(int(request.args.get("limit") or 5), 20)

    query = Notification.query.filter_by(user_id=current_user.id, is_read=False)
    if after_id > 0:
        query = query.filter(Notification.id > after_id)
    rows = query.order_by(Notification.id.asc()).limit(limit * 4).all()
    from blockchain_models import prefetch_resolved_pentablock_hashes
    prefetch_resolved_pentablock_hashes(rows)

    out = []
    for row in rows:
        item = serialize_notification(row)
        if channel != "all" and item.get("channel") != channel:
            continue
        out.append(item)
        if len(out) >= limit:
            break

    return jsonify({"notifications": out, "latest_id": out[-1]["id"] if out else after_id})


@notifications_bp.route("/api/notifications/<int:notif_id>/read", methods=["POST"])
@csrf.exempt
@login_required
def notifications_api_mark_read(notif_id: int):
    notif = Notification.query.filter_by(id=notif_id, user_id=current_user.id).first()
    if notif is None:
        return jsonify({"ok": False, "error": "not found"}), 404
    notif.is_read = True
    _safe_commit()
    return jsonify({"ok": True})


@notifications_bp.route("/api/notifications/preferences", methods=["GET"])
@login_required
def notification_preferences_api():
    row = get_or_create_prefs(current_user.id)
    return jsonify(notification_preferences_payload(row))


@notifications_bp.route("/api/notifications/preferences", methods=["POST"])
@login_required
@csrf.exempt
def notification_preferences_save():
    payload = request.get_json(silent=True) or {}
    try:
        saved = update_user_prefs(current_user.id, payload)
        return jsonify({"ok": True, "preferences": notification_preferences_payload(get_or_create_prefs(current_user.id))})
    except Exception as exc:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(exc)}), 500


@notifications_bp.route("/api/notifications/push-token", methods=["POST"])
@login_required
@csrf.exempt
def notification_push_token_register():
    payload = request.get_json(silent=True) or {}
    token = (payload.get("expo_push_token") or payload.get("token") or "").strip()
    if not token:
        return jsonify({"ok": False, "error": "expo_push_token required"}), 400
    try:
        from routes.helpers.push_notifications import register_push_token

        result = register_push_token(
            current_user.id,
            token,
            platform=(payload.get("platform") or "")[:16] or None,
            device_label=(payload.get("device_label") or payload.get("device_name") or "")[:128] or None,
        )
        prefs = get_or_create_prefs(current_user.id)
        # Any successful device registration opts the user into OS push delivery.
        # (Previously only the *first* token flipped the flag, so reinstalls /
        # returning devices kept push_notifications=False and never got offline claims.)
        if not prefs.push_notifications:
            update_user_prefs(current_user.id, {"push_notifications": True})
        _sync_claim_alerts_for_current_user()
        return jsonify({"ok": True, **result, "push_notifications": True})
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        db.session.rollback()
        logger.exception("push token register failed: %s", exc)
        return jsonify({"ok": False, "error": str(exc)}), 500


@notifications_bp.route("/api/notifications/push-token", methods=["DELETE"])
@login_required
@csrf.exempt
def notification_push_token_unregister():
    payload = request.get_json(silent=True) or {}
    token = (payload.get("expo_push_token") or payload.get("token") or "").strip() or None
    try:
        from routes.helpers.push_notifications import unregister_push_token

        count = unregister_push_token(current_user.id, token)
        return jsonify({"ok": True, "removed": count})
    except Exception as exc:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(exc)}), 500
