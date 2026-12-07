"""Telegram account verification routes."""

import hashlib
import os
import secrets
from datetime import datetime, timedelta

import requests
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required

from blockchain_models import User
from extensions import csrf, db

telegram_verification_bp = Blueprint("telegram_verification", __name__)

LINK_TTL_MINUTES = 15
TELEGRAM_API_BASE = "https://api.telegram.org"


def _bot_token():
    return (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()


def _bot_username():
    return (os.getenv("TELEGRAM_BOT_USERNAME") or "").strip().lstrip("@")


def _webhook_secret():
    return (os.getenv("TELEGRAM_WEBHOOK_SECRET") or "").strip()


def telegram_configured():
    return bool(_bot_token() and _bot_username())


def _hash_token(raw_token):
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def _deep_link(raw_token):
    username = _bot_username()
    if not username:
        return None
    return f"https://t.me/{username}?start={raw_token}"


def _telegram_api(method, payload):
    token = _bot_token()
    if not token:
        return False, "Telegram bot token is not configured."
    try:
        response = requests.post(
            f"{TELEGRAM_API_BASE}/bot{token}/{method}",
            json=payload,
            timeout=10,
        )
        data = response.json()
    except Exception as exc:
        current_app.logger.warning("Telegram API %s failed: %s", method, exc)
        return False, str(exc)
    if not data.get("ok"):
        description = data.get("description") or "Telegram API error."
        current_app.logger.warning("Telegram API %s rejected: %s", method, description)
        return False, description
    return True, data.get("result")


def _send_message(chat_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return _telegram_api("sendMessage", payload)


def _answer_callback(callback_id, text=""):
    return _telegram_api(
        "answerCallbackQuery",
        {"callback_query_id": callback_id, "text": text},
    )


def _clear_link(user):
    user.telegram_link_token_hash = None
    user.telegram_link_expires_at = None
    user.telegram_pending_user_id = None


def _linked_elsewhere(telegram_user_id, user_id):
    return User.query.filter(
        User.telegram_user_id == telegram_user_id,
        User.telegram_verified.is_(True),
        User.id != user_id,
    ).first()


def _commit():
    try:
        db.session.commit()
        return True
    except Exception as exc:
        db.session.rollback()
        current_app.logger.warning("Telegram verification commit failed: %s", exc)
        return False


@telegram_verification_bp.route("/settings/telegram", methods=["GET"], strict_slashes=False)
@login_required
def telegram_settings():
    user = current_user
    deep_link = session.pop("telegram_deep_link", None)
    return render_template(
        "telegram_verification.html",
        title="Telegram Verification",
        user=user,
        configured=telegram_configured(),
        bot_username=_bot_username(),
        deep_link=deep_link,
        link_ttl_minutes=LINK_TTL_MINUTES,
    )


@telegram_verification_bp.route("/settings/telegram/link", methods=["POST"], strict_slashes=False)
@login_required
def create_telegram_link():
    user = current_user

    if not telegram_configured():
        flash(
            "Telegram verification is not configured yet. Add TELEGRAM_BOT_TOKEN and TELEGRAM_BOT_USERNAME.",
            "warning",
        )
        return redirect(url_for("telegram_verification.telegram_settings"))

    if user.telegram_verified:
        flash("Your Telegram account is already verified.", "info")
        return redirect(url_for("telegram_verification.telegram_settings"))

    raw_token = secrets.token_urlsafe(32)
    user.telegram_link_token_hash = _hash_token(raw_token)
    user.telegram_link_expires_at = datetime.utcnow() + timedelta(minutes=LINK_TTL_MINUTES)
    user.telegram_pending_user_id = None

    if not _commit():
        flash("Could not create a Telegram verification link. Please try again.", "error")
        return redirect(url_for("telegram_verification.telegram_settings"))

    session["telegram_deep_link"] = _deep_link(raw_token)
    flash("Open Telegram and press Start in the MusicChain bot to continue.", "info")
    return redirect(url_for("telegram_verification.telegram_settings"))


@telegram_verification_bp.route("/settings/telegram/unlink", methods=["POST"], strict_slashes=False)
@login_required
def unlink_telegram():
    user = current_user
    user.telegram_user_id = None
    user.telegram_username = None
    user.telegram_verified = False
    user.telegram_verified_at = None
    _clear_link(user)

    if not _commit():
        flash("Could not disconnect Telegram. Please try again.", "error")
        return redirect(url_for("telegram_verification.telegram_settings"))

    flash("Telegram account disconnected.", "success")
    return redirect(url_for("telegram_verification.telegram_settings"))


@telegram_verification_bp.route("/telegram/webhook/<secret>", methods=["POST"])
@csrf.exempt
def telegram_webhook(secret):
    expected_secret = _webhook_secret()
    if not expected_secret or not secrets.compare_digest(secret, expected_secret):
        abort(404)
    if not _bot_token():
        return jsonify({"ok": False, "error": "Telegram bot token is not configured."}), 503

    update = request.get_json(silent=True) or {}
    if "message" in update:
        _handle_message(update["message"])
    elif "callback_query" in update:
        _handle_callback(update["callback_query"])

    return jsonify({"ok": True})


def _handle_message(message):
    text = (message.get("text") or "").strip()
    chat = message.get("chat") or {}
    from_user = message.get("from") or {}
    chat_id = chat.get("id")
    telegram_user_id = str(from_user.get("id") or "")

    if not chat_id or not telegram_user_id:
        return

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        raw_token = parts[1].strip() if len(parts) > 1 else ""
        if not raw_token:
            _send_message(
                chat_id,
                "Open MusicChain Settings and choose Telegram Verification to generate a personal verification link.",
            )
            return

        user = User.query.filter_by(
            telegram_link_token_hash=_hash_token(raw_token)
        ).first()
        if (
            not user
            or not user.telegram_link_expires_at
            or user.telegram_link_expires_at < datetime.utcnow()
        ):
            _send_message(
                chat_id,
                "This MusicChain verification link is invalid or has expired. Generate a new link in Settings.",
            )
            return

        if user.telegram_verified and user.telegram_user_id and user.telegram_user_id != telegram_user_id:
            _send_message(
                chat_id,
                "This MusicChain account is already linked to a different Telegram account.",
            )
            return

        if _linked_elsewhere(telegram_user_id, user.id):
            _send_message(
                chat_id,
                "This Telegram account is already linked to another MusicChain account.",
            )
            return

        user.telegram_pending_user_id = telegram_user_id
        if not _commit():
            _send_message(chat_id, "Could not start verification. Please try again.")
            return

        display_name = (
            from_user.get("username")
            or from_user.get("first_name")
            or "your Telegram account"
        )
        keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": "Confirm MusicChain verification",
                        "callback_data": f"confirm:{raw_token}",
                    }
                ]
            ]
        }
        _send_message(
            chat_id,
            f"MusicChain verification for {display_name}\n\n"
            "Press the button below to link this Telegram account to your MusicChain profile.",
            keyboard,
        )
        return

    if text.startswith("/unlink"):
        user = User.query.filter_by(
            telegram_user_id=telegram_user_id,
            telegram_verified=True,
        ).first()
        if not user:
            _send_message(chat_id, "This Telegram account is not linked to MusicChain.")
            return
        user.telegram_user_id = None
        user.telegram_username = None
        user.telegram_verified = False
        user.telegram_verified_at = None
        _clear_link(user)
        _commit()
        _send_message(chat_id, "Your Telegram account has been disconnected from MusicChain.")
        return

    _send_message(
        chat_id,
        "Open MusicChain Settings and choose Telegram Verification to link your account.",
    )


def _handle_callback(callback_query):
    callback_id = callback_query.get("id") or ""
    data = callback_query.get("data") or ""
    from_user = callback_query.get("from") or {}
    message = callback_query.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    telegram_user_id = str(from_user.get("id") or "")

    if not data.startswith("confirm:") or not telegram_user_id:
        _answer_callback(callback_id, "Unknown verification action.")
        return

    raw_token = data.split(":", 1)[1]
    user = User.query.filter_by(
        telegram_link_token_hash=_hash_token(raw_token)
    ).first()

    if (
        not user
        or not user.telegram_link_expires_at
        or user.telegram_link_expires_at < datetime.utcnow()
    ):
        _answer_callback(callback_id, "This link has expired.")
        if chat_id:
            _send_message(chat_id, "This MusicChain verification link has expired. Generate a new link in Settings.")
        return

    if user.telegram_pending_user_id != telegram_user_id:
        _answer_callback(callback_id, "This confirmation belongs to a different Telegram account.")
        return

    if _linked_elsewhere(telegram_user_id, user.id):
        _answer_callback(callback_id, "This Telegram account is already linked elsewhere.")
        return

    user.telegram_user_id = telegram_user_id
    user.telegram_username = (from_user.get("username") or "")[:255] or None
    user.telegram_verified = True
    user.telegram_verified_at = datetime.utcnow()
    _clear_link(user)

    if not _commit():
        _answer_callback(callback_id, "Verification failed. Please try again.")
        return

    _answer_callback(callback_id, "Verified")
    if chat_id:
        _send_message(
            chat_id,
            "Telegram verification complete. Your MusicChain account is now linked.",
        )
