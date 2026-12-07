"""Resend inbound webhook → admin mailbox."""

from __future__ import annotations

import logging
from typing import Any

from routes.helpers.mailbox_log import log_inbound_message

logger = logging.getLogger(__name__)


def ingest_resend_inbound(payload: dict[str, Any]) -> dict[str, Any]:
    """
  Handle Resend ``email.received`` (or compatible) webhook payloads.
  https://resend.com/docs/dashboard/webhooks/introduction
    """
    event_type = (payload.get("type") or "").strip()
    data = payload.get("data") or payload

    if event_type and event_type not in ("email.received", "inbound.email.received"):
        return {"ignored": True, "reason": event_type}

    from_addr = data.get("from") or data.get("sender") or ""
    to_raw = data.get("to") or data.get("recipients") or []
    if isinstance(to_raw, str):
        to_addrs = [to_raw]
    else:
        to_addrs = [str(x) for x in to_raw]

    subject = data.get("subject") or "(no subject)"
    body_text = data.get("text") or data.get("body") or ""
    body_html = data.get("html")
    external_id = (data.get("email_id") or data.get("id") or payload.get("id") or "")[:128]

    row_id = log_inbound_message(
        from_address=str(from_addr),
        to_addresses=to_addrs,
        subject=str(subject),
        body_text=str(body_text),
        body_html=str(body_html) if body_html else None,
        provider="resend",
        external_id=external_id or None,
        message_id=data.get("message_id"),
        in_reply_to=data.get("in_reply_to"),
        meta={"webhook_type": event_type or "inbound"},
    )
    return {"success": bool(row_id), "id": row_id}
