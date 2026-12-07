"""Optional IMAP sync for support@ / inbound mail."""

from __future__ import annotations

import email
import imaplib
import logging
import os
from email.header import decode_header
from typing import Any

from routes.helpers.mailbox_log import log_inbound_message

logger = logging.getLogger(__name__)


def _decode_header_value(raw: str | bytes | None) -> str:
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    parts = decode_header(raw)
    out: list[str] = []
    for chunk, enc in parts:
        if isinstance(chunk, bytes):
            out.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            out.append(str(chunk))
    return "".join(out)


def _extract_body(msg: email.message.Message) -> tuple[str, str | None]:
    text_parts: list[str] = []
    html_parts: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if "attachment" in disp.lower():
                continue
            try:
                payload = part.get_payload(decode=True)
                if payload is None:
                    continue
                charset = part.get_content_charset() or "utf-8"
                decoded = payload.decode(charset, errors="replace")
            except Exception:
                continue
            if ctype == "text/plain":
                text_parts.append(decoded)
            elif ctype == "text/html":
                html_parts.append(decoded)
    else:
        try:
            payload = msg.get_payload(decode=True)
            if payload:
                charset = msg.get_content_charset() or "utf-8"
                decoded = payload.decode(charset, errors="replace")
                if msg.get_content_type() == "text/html":
                    html_parts.append(decoded)
                else:
                    text_parts.append(decoded)
        except Exception:
            pass
    return ("\n\n".join(text_parts).strip(), "\n\n".join(html_parts).strip() or None)


def imap_configured() -> bool:
    return bool(
        (os.getenv("MAIL_IMAP_HOST") or "").strip()
        and (os.getenv("MAIL_IMAP_USER") or "").strip()
        and (os.getenv("MAIL_IMAP_PASSWORD") or "").strip()
    )


def sync_imap_inbox(*, limit: int = 40) -> dict[str, Any]:
    if not imap_configured():
        return {"success": False, "error": "MAIL_IMAP_HOST/USER/PASSWORD not configured", "imported": 0}

    host = os.getenv("MAIL_IMAP_HOST", "").strip()
    user = os.getenv("MAIL_IMAP_USER", "").strip()
    password = os.getenv("MAIL_IMAP_PASSWORD", "").strip()
    mailbox = (os.getenv("MAIL_IMAP_MAILBOX") or "INBOX").strip()
    port = int(os.getenv("MAIL_IMAP_PORT", "993"))
    use_ssl = (os.getenv("MAIL_IMAP_SSL", "1").strip().lower() not in ("0", "false", "no"))

    imported = 0
    try:
        conn = imaplib.IMAP4_SSL(host, port) if use_ssl else imaplib.IMAP4(host, port)
        conn.login(user, password)
        conn.select(mailbox)
        typ, data = conn.search(None, "UNSEEN")
        if typ != "OK":
            conn.logout()
            return {"success": False, "error": "IMAP search failed", "imported": 0}
        ids = (data[0] or b"").split()
        ids = ids[-limit:]
        for num in ids:
            typ, msg_data = conn.fetch(num, "(RFC822)")
            if typ != "OK" or not msg_data or not msg_data[0]:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            subject = _decode_header_value(msg.get("Subject"))
            from_addr = _decode_header_value(msg.get("From"))
            to_addrs = [ _decode_header_value(msg.get("To")) ]
            cc = _decode_header_value(msg.get("Cc"))
            cc_addrs = [a.strip() for a in cc.split(",") if a.strip()] if cc else []
            body_text, body_html = _extract_body(msg)
            external_id = f"imap-{num.decode()}-{msg.get('Message-ID', '')}"[:120]
            row_id = log_inbound_message(
                from_address=from_addr,
                to_addresses=to_addrs,
                cc_addresses=cc_addrs,
                subject=subject,
                body_text=body_text,
                body_html=body_html,
                provider="imap",
                external_id=external_id,
                message_id=msg.get("Message-ID"),
                in_reply_to=msg.get("In-Reply-To"),
            )
            if row_id:
                imported += 1
                conn.store(num, "+FLAGS", "\\Seen")
        conn.logout()
        return {"success": True, "imported": imported}
    except Exception as exc:
        logger.exception("IMAP sync failed")
        return {"success": False, "error": str(exc), "imported": imported}
