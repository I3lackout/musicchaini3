"""Outbound mail with SMTP timeout and non-blocking dispatch for web forms."""

from __future__ import annotations

import logging
import os
from threading import Thread

from flask_mail import Message

from routes.helpers.mail_resend import resend_api_configured, send_via_resend

logger = logging.getLogger(__name__)

DEFAULT_MAIL_TIMEOUT_SEC = 15


def mail_timeout_seconds() -> int:
    raw = os.getenv("MAIL_TIMEOUT", str(DEFAULT_MAIL_TIMEOUT_SEC))
    try:
        return max(3, int(raw))
    except (TypeError, ValueError):
        return DEFAULT_MAIL_TIMEOUT_SEC


def apply_mail_timeout(flask_app) -> None:
    """Ensure Flask-Mail passes a timeout to smtplib (avoids hung HTTP requests)."""
    timeout = mail_timeout_seconds()
    flask_app.config.setdefault("MAIL_TIMEOUT", timeout)
    flask_app.config.setdefault("MAIL_SUPPRESS_SEND", False)


def formatted_mail_sender(raw: str | None) -> str:
    """Display name + noreply address for inbox trust."""
    addr = (raw or os.getenv("MAIL_DEFAULT_SENDER") or "noreply@musicchaini3.com").strip()
    if "<" in addr and ">" in addr:
        return addr
    return f"MusicChain <{addr}>"


def deliver_message(
    mail_ext,
    msg: Message,
    *,
    kind: str | None = None,
    sent_by_user_id: int | None = None,
) -> str | None:
    """
    Send one message. Resend API wins when RESEND_API_KEY is set (best Gmail delivery).
    Otherwise Flask-Mail → local Postfix or remote SMTP from MAIL_*.
    Returns external provider id when available.
    """
    external_id = None
    provider = "resend" if resend_api_configured() else "smtp"
    if resend_api_configured():
        external_id = send_via_resend(msg)
    else:
        mail_ext.send(msg)

    try:
        from routes.helpers.mailbox_log import log_outbound_message

        log_outbound_message(
            msg,
            provider=provider,
            external_id=external_id,
            status="sent",
            kind=kind,
            sent_by_user_id=sent_by_user_id,
        )
    except Exception:
        logger.debug("admin mailbox outbound log skipped", exc_info=True)
    return external_id


def dispatch_email(app, mail_ext, msg: Message, *, recipient: str, kind: str, sync: bool = False) -> bool:
    """
    Send mail. Web forms should use sync=False so the HTTP response returns immediately.
    Background sends still use MAIL_TIMEOUT so worker threads do not hang forever.
    """

    def _send() -> bool:
        via = "resend" if resend_api_configured() else "smtp"
        try:
            with app.app_context():
                logger.info(
                    "mail[%s] STEP 4a: worker started -> %s via %s (timeout=%ss)",
                    kind,
                    recipient,
                    via,
                    app.config.get("MAIL_TIMEOUT", DEFAULT_MAIL_TIMEOUT_SEC),
                )
                try:
                    deliver_message(mail_ext, msg, kind=kind)
                except Exception:
                    logger.exception(
                        "mail[%s] STEP 4b: %s send FAILED -> %s",
                        kind,
                        via,
                        recipient,
                    )
                    return False
                logger.info(
                    "mail[%s] STEP 4b: %s send OK -> %s",
                    kind,
                    via,
                    recipient,
                )
                return True
        except Exception:
            logger.exception(
                "mail[%s] STEP 4a: worker crashed before/during send -> %s",
                kind,
                recipient,
            )
            return False

    if sync:
        return _send()

    try:
        thread = Thread(
            target=_send,
            daemon=True,
            name=f"mail-{kind}",
        )
        thread.start()
        logger.info("mail[%s] STEP 4: queued background send -> %s", kind, recipient)
        return True
    except Exception:
        logger.exception("mail[%s] failed to start send thread -> %s", kind, recipient)
        return False
