"""Persist outbound/inbound messages for the admin mailbox."""

from __future__ import annotations

import hashlib
import logging
import re
from email.utils import parseaddr
from typing import Any, Iterable, Optional

from extensions import db

logger = logging.getLogger(__name__)

_SUBJECT_RE = re.compile(r"^(re|fwd?):\s*", re.I)


def _parse_addr(raw: str) -> str:
    _, addr = parseaddr(raw or "")
    return (addr or raw or "").strip()


def _thread_key(subject: str, in_reply_to: str | None = None) -> str:
    base = (subject or "").strip()
    while _SUBJECT_RE.match(base):
        base = _SUBJECT_RE.sub("", base, count=1).strip()
    seed = (in_reply_to or base or "thread").lower()
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]


def _resolve_mailbox_from_sender(sender: str) -> tuple[str, str]:
    from musicchain.mail.mailboxes import configured_mailboxes, mailbox_for_address, normalize_email_address

    addr = normalize_email_address(_parse_addr(sender))
    key = mailbox_for_address(addr)
    if key:
        boxes = configured_mailboxes()
        return key, boxes[key]["address"]
    boxes = configured_mailboxes()
    default = boxes.get("noreply", {})
    return "noreply", default.get("address", addr or "noreply@musicchaini3.com")


def _resolve_mailbox_inbound(to_addrs: Iterable[str]) -> tuple[str, str]:
    from musicchain.mail.mailboxes import configured_mailboxes, mailbox_for_address, normalize_email_address

    boxes = configured_mailboxes()
    for raw in to_addrs:
        key = mailbox_for_address(normalize_email_address(_parse_addr(str(raw))))
        if key:
            return key, boxes[key]["address"]
    support = boxes.get("support", {})
    return "support", support.get("address", "support@musicchaini3.com")


def log_outbound_message(
    msg: Any,
    *,
    provider: str = "smtp",
    external_id: str | None = None,
    status: str = "sent",
    sent_by_user_id: int | None = None,
    kind: str | None = None,
) -> Optional[int]:
    try:
        from musicchain.models.admin_mail_store import AdminMailMessage

        sender = _parse_addr(getattr(msg, "sender", "") or "")
        mailbox_key, mailbox_address = _resolve_mailbox_from_sender(sender)
        recipients = [str(r) for r in (getattr(msg, "recipients", None) or []) if r]
        row = AdminMailMessage(
            direction="outbound",
            mailbox_key=mailbox_key,
            mailbox_address=mailbox_address,
            from_address=sender or mailbox_address,
            to_addresses=recipients,
            cc_addresses=[],
            subject=(getattr(msg, "subject", None) or "")[:512],
            body_text=getattr(msg, "body", None) or "",
            body_html=getattr(msg, "html", None),
            provider=provider,
            external_id=external_id,
            thread_key=_thread_key(getattr(msg, "subject", "") or ""),
            status=status,
            is_read=True,
            sent_by_user_id=sent_by_user_id,
            meta_json={"kind": kind} if kind else {},
        )
        db.session.add(row)
        db.session.commit()
        return int(row.id)
    except Exception as exc:
        db.session.rollback()
        logger.warning("mailbox outbound log failed: %s", exc)
        return None


def log_inbound_message(
    *,
    from_address: str,
    to_addresses: list[str],
    subject: str,
    body_text: str = "",
    body_html: str | None = None,
    cc_addresses: list[str] | None = None,
    provider: str = "imap",
    external_id: str | None = None,
    message_id: str | None = None,
    in_reply_to: str | None = None,
    meta: dict | None = None,
) -> Optional[int]:
    try:
        from musicchain.models.admin_mail_store import AdminMailMessage

        if external_id:
            existing = AdminMailMessage.query.filter_by(external_id=external_id).first()
            if existing:
                return int(existing.id)

        mailbox_key, mailbox_address = _resolve_mailbox_inbound(to_addresses or [])
        row = AdminMailMessage(
            direction="inbound",
            mailbox_key=mailbox_key,
            mailbox_address=mailbox_address,
            from_address=_parse_addr(from_address),
            to_addresses=to_addresses or [],
            cc_addresses=cc_addresses or [],
            subject=(subject or "")[:512],
            body_text=body_text or "",
            body_html=body_html,
            provider=provider,
            external_id=external_id,
            message_id=message_id,
            in_reply_to=in_reply_to,
            thread_key=_thread_key(subject or "", in_reply_to),
            status="received",
            is_read=False,
            meta_json=meta or {},
        )
        db.session.add(row)
        db.session.commit()
        return int(row.id)
    except Exception as exc:
        db.session.rollback()
        logger.warning("mailbox inbound log failed: %s", exc)
        return None
