"""Admin mailbox — inbox + outbox for @musicchaini3.com addresses."""

from __future__ import annotations

import logging
import os

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required
from flask_mail import Message

from extensions import db
from musicchain.mail.mailboxes import configured_mailboxes
from musicchain.models.admin_mail_store import AdminMailMessage
from routes.admin.admin_routes import admin_required
from routes.helpers.mail_delivery import deliver_message, formatted_mail_sender
from routes.helpers.mail_imap import imap_configured, sync_imap_inbox
from routes.helpers.mail_resend_inbound import ingest_resend_inbound

logger = logging.getLogger(__name__)

admin_mailbox_bp = Blueprint("admin_mailbox", __name__, url_prefix="/admin/mailbox")


def _ensure_table() -> None:
    try:
        AdminMailMessage.__table__.create(db.engine, checkfirst=True)
    except Exception as exc:
        logger.debug("admin_mail_message create: %s", exc)


@admin_mailbox_bp.route("/", methods=["GET"])
@login_required
@admin_required
def mailbox_page():
    _ensure_table()
    return render_template(
        "admin/mailbox.html",
        title="Admin Mailbox",
        mailboxes=configured_mailboxes(),
        imap_configured=imap_configured(),
        active_panel="mailbox",
    )


@admin_mailbox_bp.route("/api/messages", methods=["GET"])
@login_required
@admin_required
def list_messages():
    _ensure_table()
    direction = (request.args.get("direction") or "inbound").strip().lower()
    mailbox = (request.args.get("mailbox") or "").strip().lower()
    limit = min(int(request.args.get("limit", 50)), 200)
    offset = max(int(request.args.get("offset", 0)), 0)

    q = AdminMailMessage.query
    if direction in ("inbound", "outbound"):
        q = q.filter(AdminMailMessage.direction == direction)
    if mailbox:
        q = q.filter(AdminMailMessage.mailbox_key == mailbox)
    total = q.count()
    rows = (
        q.order_by(AdminMailMessage.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    unread = (
        AdminMailMessage.query.filter_by(direction="inbound", is_read=False).count()
        if direction != "outbound"
        else 0
    )
    return jsonify(
        {
            "messages": [r.to_dict(include_body=False) for r in rows],
            "total": total,
            "unread_inbound": unread,
            "mailboxes": configured_mailboxes(),
        }
    )


@admin_mailbox_bp.route("/api/messages/<int:message_id>", methods=["GET"])
@login_required
@admin_required
def get_message(message_id: int):
    _ensure_table()
    row = AdminMailMessage.query.get_or_404(message_id)
    if row.direction == "inbound" and not row.is_read:
        row.is_read = True
        db.session.commit()
    return jsonify(row.to_dict(include_body=True))


@admin_mailbox_bp.route("/api/messages/<int:message_id>/read", methods=["POST"])
@login_required
@admin_required
def mark_read(message_id: int):
    row = AdminMailMessage.query.get_or_404(message_id)
    row.is_read = True
    db.session.commit()
    return jsonify({"ok": True})


@admin_mailbox_bp.route("/api/send", methods=["POST"])
@login_required
@admin_required
def send_message():
    _ensure_table()
    data = request.get_json(silent=True) or {}
    mailbox_key = (data.get("mailbox") or "support").strip().lower()
    boxes = configured_mailboxes()
    if mailbox_key not in boxes:
        return jsonify({"success": False, "error": "Unknown mailbox"}), 400
    meta = boxes[mailbox_key]
    if not meta.get("can_send"):
        return jsonify({"success": False, "error": "Mailbox cannot send"}), 400

    to_addr = (data.get("to") or "").strip()
    subject = (data.get("subject") or "").strip()
    body = (data.get("body") or "").strip()
    if not to_addr or not subject or not body:
        return jsonify({"success": False, "error": "to, subject, and body are required"}), 400

    sender_addr = meta["address"]
    sender = formatted_mail_sender(sender_addr)
    in_reply_to = data.get("in_reply_to")
    reply_row = None
    if data.get("reply_to_id"):
        reply_row = AdminMailMessage.query.get(int(data["reply_to_id"]))

    msg = Message(
        subject=subject,
        sender=sender,
        recipients=[to_addr],
        body=body,
        reply_to=sender_addr,
    )
    if reply_row and reply_row.message_id:
        msg.extra_headers = {"In-Reply-To": reply_row.message_id}

    mail_ext = getattr(current_app, "extensions", {}).get("mail") or getattr(current_app, "mail", None)
    if mail_ext is None:
        return jsonify({"success": False, "error": "Mail extension not configured"}), 500

    try:
        external_id = deliver_message(
            mail_ext,
            msg,
            kind=f"admin-compose-{mailbox_key}",
            sent_by_user_id=int(current_user.id),
        )
        return jsonify({"success": True, "external_id": external_id})
    except Exception as exc:
        logger.exception("admin mailbox send failed")
        return jsonify({"success": False, "error": str(exc)}), 500


@admin_mailbox_bp.route("/api/sync-imap", methods=["POST"])
@login_required
@admin_required
def sync_imap():
    result = sync_imap_inbox()
    code = 200 if result.get("success") else 400
    return jsonify(result), code


@admin_mailbox_bp.route("/api/newsletter/stats", methods=["GET"])
@login_required
@admin_required
def newsletter_stats_api():
    from musicchain.mail.newsletter import newsletter_stats

    return jsonify(newsletter_stats())


@admin_mailbox_bp.route("/api/newsletter/send", methods=["POST"])
@login_required
@admin_required
def newsletter_send_api():
    data = request.get_json(silent=True) or {}
    from musicchain.mail.newsletter import send_newsletter_campaign

    result = send_newsletter_campaign(
        subject=(data.get("subject") or "").strip(),
        body=(data.get("body") or "").strip(),
        html=(data.get("html") or None),
        test_to=(data.get("test_to") or None),
        sent_by_user_id=int(current_user.id),
        async_send=not bool(data.get("sync")),
    )
    code = 200 if result.get("success") else 400
    return jsonify(result), code


@admin_mailbox_bp.route("/webhook/resend-inbound", methods=["POST"])
def resend_inbound_webhook():
    """Public webhook — verify RESEND_WEBHOOK_SECRET if set."""
    secret = (os.getenv("RESEND_WEBHOOK_SECRET") or "").strip()
    if secret:
        provided = (
            request.headers.get("Resend-Signature")
            or request.headers.get("X-Resend-Signature")
            or request.args.get("secret")
            or ""
        )
        import hmac as _hmac

        if not _hmac.compare_digest(provided, secret):
            return jsonify({"error": "unauthorized"}), 401

    payload = request.get_json(silent=True) or {}
    _ensure_table()
    result = ingest_resend_inbound(payload)
    return jsonify(result)


def register_admin_mailbox_routes(app):
    if admin_mailbox_bp.name in app.blueprints:
        return
    app.register_blueprint(admin_mailbox_bp)
