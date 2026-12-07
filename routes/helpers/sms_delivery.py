"""Outbound SMS delivery through a configurable HTTP gateway."""

from __future__ import annotations

import base64
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = 15
_SUPPORTED_PROVIDERS = {"twilio", "seven", "webhook"}


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _timeout_seconds() -> int:
    try:
        return max(3, int(_env("SMS_TIMEOUT", str(_DEFAULT_TIMEOUT))))
    except (TypeError, ValueError):
        return _DEFAULT_TIMEOUT


def mask_phone(phone: str) -> str:
    raw = (phone or "").strip()
    if len(raw) <= 6:
        return "***"
    return f"{raw[:4]}***{raw[-2:]}"


def sms_provider() -> str:
    provider = _env("SMS_PROVIDER").lower()
    if provider:
        return provider
    if _env("SMS_WEBHOOK_URL"):
        return "webhook"
    if _env("TWILIO_ACCOUNT_SID") and _env("TWILIO_AUTH_TOKEN"):
        return "twilio"
    if _env("SEVEN_API_KEY"):
        return "seven"
    return ""


def sms_configured() -> bool:
    provider = sms_provider()
    if provider == "webhook":
        return bool(_env("SMS_WEBHOOK_URL"))
    if provider == "twilio":
        sender = _env("TWILIO_FROM_NUMBER") or _env("SMS_FROM")
        service = _env("TWILIO_MESSAGING_SERVICE_SID")
        return bool(
            _env("TWILIO_ACCOUNT_SID")
            and _env("TWILIO_AUTH_TOKEN")
            and (sender or service)
        )
    if provider == "seven":
        return bool(_env("SEVEN_API_KEY") and _env("SMS_FROM"))
    return False


def _post(
    url: str,
    data: bytes,
    headers: dict[str, str],
) -> tuple[int, str]:
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=_timeout_seconds()) as response:
            body = response.read(16_000).decode("utf-8", errors="ignore")
            return int(getattr(response, "status", 200)), body
    except urllib.error.HTTPError as exc:
        detail = exc.read(8_000).decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(str(exc)) from exc


def _send_twilio(to_number: str, message: str) -> str:
    account_sid = _env("TWILIO_ACCOUNT_SID")
    auth_token = _env("TWILIO_AUTH_TOKEN")
    sender = _env("TWILIO_FROM_NUMBER") or _env("SMS_FROM")
    service_sid = _env("TWILIO_MESSAGING_SERVICE_SID")
    if not account_sid or not auth_token:
        raise RuntimeError("Twilio credentials are incomplete")
    if service_sid:
        form: dict[str, str] = {
            "To": to_number,
            "Body": message,
            "MessagingServiceSid": service_sid,
        }
    elif sender:
        form = {"To": to_number, "Body": message, "From": sender}
    else:
        raise RuntimeError("Twilio sender or Messaging Service SID is missing")

    url = (
        "https://api.twilio.com/2010-04-01/Accounts/"
        f"{urllib.parse.quote(account_sid, safe='')}/Messages.json"
    )
    auth = base64.b64encode(f"{account_sid}:{auth_token}".encode("utf-8")).decode("ascii")
    status, body = _post(
        url,
        urllib.parse.urlencode(form).encode("utf-8"),
        {
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": "MusicChain/1.0",
        },
    )
    if status >= 300:
        raise RuntimeError(f"Twilio HTTP {status}: {body[:500]}")
    try:
        payload: Any = json.loads(body or "{}")
    except json.JSONDecodeError:
        payload = {}
    return str(payload.get("sid") or "sent")


def _send_seven(to_number: str, message: str) -> str:
    api_key = _env("SEVEN_API_KEY")
    sender = _env("SMS_FROM")
    if not api_key or not sender:
        raise RuntimeError("seven.io API key or sender is missing")

    status, body = _post(
        "https://gateway.seven.io/api/sms",
        urllib.parse.urlencode(
            {
                "to": to_number,
                "from": sender,
                "text": message,
                "json": "1",
            }
        ).encode("utf-8"),
        {
            "X-Api-Key": api_key,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": "MusicChain/1.0",
        },
    )
    if status >= 300:
        raise RuntimeError(f"seven.io HTTP {status}: {body[:500]}")
    try:
        payload: Any = json.loads(body or "{}")
    except json.JSONDecodeError:
        payload = {}
    if isinstance(payload, dict):
        if payload.get("success") is False:
            raise RuntimeError(f"seven.io rejected SMS: {str(payload)[:500]}")
        code = payload.get("code")
        if code not in (None, 100, "100"):
            raise RuntimeError(f"seven.io rejected SMS: {str(payload)[:500]}")
        return str(payload.get("id") or "sent")
    return "sent"


def _send_webhook(to_number: str, message: str) -> str:
    url = _env("SMS_WEBHOOK_URL")
    if not url:
        raise RuntimeError("SMS_WEBHOOK_URL is missing")

    token = _env("SMS_WEBHOOK_TOKEN")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "MusicChain/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    payload = {
        "to": to_number,
        "from": _env("SMS_FROM") or "MusicChaini3",
        "message": message,
    }
    status, body = _post(
        url,
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers,
    )
    if status >= 300:
        raise RuntimeError(f"SMS webhook HTTP {status}: {body[:500]}")
    return "sent"


def send_sms(to_number: str, message: str) -> tuple[bool, str]:
    phone = (to_number or "").strip()
    text = (message or "").strip()
    if not phone or not text:
        return False, "phone number or message is empty"

    provider = sms_provider()
    if provider not in _SUPPORTED_PROVIDERS or not sms_configured():
        logger.warning("SMS provider is not configured; skipped send to %s", mask_phone(phone))
        return False, "SMS provider is not configured"

    try:
        if provider == "twilio":
            reference = _send_twilio(phone, text)
        elif provider == "seven":
            reference = _send_seven(phone, text)
        else:
            reference = _send_webhook(phone, text)
    except Exception as exc:
        logger.error("SMS send failed provider=%s to=%s: %s", provider, mask_phone(phone), exc)
        return False, str(exc)

    logger.info(
        "SMS accepted provider=%s to=%s reference=%s",
        provider,
        mask_phone(phone),
        reference,
    )
    return True, reference


def send_verification_sms(phone_number: str, code: str) -> tuple[bool, str]:
    prefix = _env("SMS_MESSAGE_PREFIX", "MusicChaini3")
    message = f"{prefix} verification code: {code}. Valid for 15 minutes."
    return send_sms(phone_number, message)


def send_telegram_otp(chat_id: int | str, code: str, phone_number: str) -> tuple[bool, str]:
    """Send verification OTP directly to a Telegram chat/user."""
    token = _env("TELEGRAM_BOT_TOKEN") or _env("TG_BOT_TOKEN")
    if not token:
        return False, "Telegram bot token is not configured"
    if not chat_id:
        return False, "Telegram chat ID is empty"

    prefix = _env("SMS_MESSAGE_PREFIX", "MusicChaini3")
    text = (
        f"🔐 *{prefix} Phone Verification*\n\n"
        f"Your verification code for `{phone_number}` is:\n\n"
        f"👉 *{code}* 👈\n\n"
        f"⏰ This code expires in 15 minutes.\n"
        f"Please enter this code on the MusicChain website to verify your mobile phone."
    )
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "MusicChain/1.0",
        }
        status, body = _post(url, data, headers)
        if status >= 300:
            return False, f"Telegram API HTTP {status}: {body[:200]}"
        res = json.loads(body or "{}")
        if res.get("ok"):
            logger.info("Telegram OTP sent successfully to chat %s", chat_id)
            return True, "Telegram OTP sent"
        return False, res.get("description", "Telegram rejected message")
    except Exception as exc:
        logger.error("Telegram OTP failed for chat %s: %s", chat_id, exc)
        return False, str(exc)


def send_phone_verification_code(user, phone_number: str, code: str) -> dict[str, Any]:
    """Unified phone verification delivery dispatcher.

    Tries configured SMS delivery (Twilio / seven.io / Webhook) AND
    delivers via Telegram (@iThreeVerifyBot) if the user has a linked Telegram account.
    """
    results: dict[str, Any] = {
        "sms_sent": False,
        "sms_detail": "",
        "telegram_sent": False,
        "telegram_detail": "",
        "channels": [],
        "dev_mode": False,
        "code": code,
        "phone_number": phone_number,
    }

    # 1. Attempt SMS if configured
    if sms_configured():
        ok, detail = send_verification_sms(phone_number, code)
        results["sms_sent"] = ok
        results["sms_detail"] = detail
        if ok:
            results["channels"].append("SMS")
    else:
        results["sms_detail"] = "SMS gateway not configured"

    # 2. Attempt Telegram delivery if user has linked Telegram
    tg_chat_id = None
    if user:
        if getattr(user, "telegram_verified", False) and getattr(user, "telegram_user_id", None):
            tg_chat_id = user.telegram_user_id
        elif getattr(user, "tg_chat_ids", None):
            try:
                chats = json.loads(user.tg_chat_ids)
                if chats:
                    tg_chat_id = chats[0]
            except Exception:
                pass

    if tg_chat_id:
        tg_ok, tg_detail = send_telegram_otp(tg_chat_id, code, phone_number)
        results["telegram_sent"] = tg_ok
        results["telegram_detail"] = tg_detail
        if tg_ok:
            results["channels"].append("Telegram (@iThreeVerifyBot)")

    # 3. If neither channel succeeded, flag dev_mode
    if not results["channels"]:
        results["dev_mode"] = True
        logger.warning(
            "Phone verification for %s in DEV MODE (no SMS/TG channels active). Code: %s",
            mask_phone(phone_number),
            code,
        )

    return results
