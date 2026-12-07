from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
import logging

from extensions import csrf, db
from blockchain_models import Notification
from routes.helpers.notification_channels import NOTIF_TYPE_TITLES, notification_channel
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

    return render_template(
        "notifications.html",
        notifications=_inbox_rows(user_notifications),
        title=title,
        user=current_user,
    )


@notifications_bp.route("/notifications/mark_all_read", methods=["POST"])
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
