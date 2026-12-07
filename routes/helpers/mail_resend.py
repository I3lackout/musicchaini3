"""Optional Resend HTTP API — reliable noreply@musicchaini3.com without VPS port 25."""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_RESEND_API = "https://api.resend.com/emails"
_SENDER_RE = re.compile(r"^(.+?)\s*<([^>]+)>$")


def resend_api_configured() -> bool:
    return bool((os.getenv("RESEND_API_KEY") or "").strip())


def _parse_sender(sender: str) -> str:
    """Resend expects 'Name <email@domain>' or bare email."""
    raw = (sender or "").strip()
    if not raw:
        return os.getenv("MAIL_DEFAULT_SENDER", "noreply@musicchaini3.com")
    if "<" in raw:
        return raw
    return f"MusicChain <{raw}>"


def _message_payload(msg: Any) -> Dict[str, Any]:
    recipients: List[str] = list(msg.recipients or [])
    if not recipients:
        raise ValueError("email has no recipients")

    payload: Dict[str, Any] = {
        "from": _parse_sender(msg.sender or ""),
        "to": recipients,
        "subject": msg.subject or "(no subject)",
    }
    if msg.body:
        payload["text"] = msg.body
    if getattr(msg, "html", None):
        payload["html"] = msg.html
    reply_to = getattr(msg, "reply_to", None)
    if reply_to:
        payload["reply_to"] = reply_to if isinstance(reply_to, list) else [reply_to]
    return payload


def send_via_resend(msg: Any, *, api_key: Optional[str] = None) -> str:
    """
    Send using Resend. Returns Resend email id on success.
    Domain musicchaini3.com must be verified at https://resend.com/domains
    """
    key = (api_key or os.getenv("RESEND_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("RESEND_API_KEY is not set")

    payload = _message_payload(msg)
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        _RESEND_API,
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "MusicChain/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read(32_000).decode("utf-8", errors="ignore"))
    except urllib.error.HTTPError as exc:
        detail = exc.read(8_000).decode("utf-8", errors="ignore")
        raise RuntimeError(f"Resend HTTP {exc.code}: {detail}") from exc

    email_id = (data.get("id") or "").strip()
    logger.info("Resend accepted message id=%s to=%s", email_id or "?", payload.get("to"))
    return email_id
