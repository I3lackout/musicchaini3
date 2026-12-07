"""Configured MusicChain mailboxes for admin inbox / outbox."""

from __future__ import annotations

import os
from typing import Any

DEFAULT_MAILBOXES: dict[str, dict[str, Any]] = {
    "noreply": {
        "label": "No Reply",
        "address": "noreply@musicchaini3.com",
        "can_send": True,
        "can_receive": False,
        "description": "Automated outbound (signup, resets, notifications)",
    },
    "support": {
        "label": "Support",
        "address": "support@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "User support — inbox + replies",
    },
    "newsletter": {
        "label": "Newsletter",
        "address": "newsletter@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "Platform newsletter — broadcasts & blog digests",
    },
    "testpilot": {
        "label": "Test Pilot",
        "address": "testpilot@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "Test Pilot program — invites, surveys, rewards",
    },
    "node_seed": {
        "label": "Seed a Node",
        "address": "node.seed@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "Seed-a-Node program — activation, validation, node mail",
    },
    "mobile": {
        "label": "Mobile App",
        "address": "mobile@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "Mobile app updates, push companion mail, app notices",
    },
    "desktop": {
        "label": "Desktop Web",
        "address": "desktop@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "Desktop / web app notices and onboarding",
    },
    "language": {
        "label": "Language & Translation",
        "address": "language@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "In-app translation program — locale updates, feedback, and copy notices",
    },
    "test": {
        "label": "Test",
        "address": "test@musicchaini3.com",
        "can_send": True,
        "can_receive": True,
        "description": "Staging and delivery tests (admin / internal)",
    },
}

# Env override per mailbox key, e.g. MAILBOX_TESTPILOT_ADDRESS=...
_MAILBOX_ENV_OVERRIDES: dict[str, str] = {
    "support": "MAILBOX_SUPPORT_ADDRESS",
    "newsletter": "MAILBOX_NEWSLETTER_ADDRESS",
    "testpilot": "MAILBOX_TESTPILOT_ADDRESS",
    "node_seed": "MAILBOX_NODE_SEED_ADDRESS",
    "mobile": "MAILBOX_MOBILE_ADDRESS",
    "desktop": "MAILBOX_DESKTOP_ADDRESS",
    "language": "MAILBOX_LANGUAGE_ADDRESS",
    "test": "MAILBOX_TEST_ADDRESS",
}


def configured_mailboxes() -> dict[str, dict[str, Any]]:
    boxes = {k: dict(v) for k, v in DEFAULT_MAILBOXES.items()}

    noreply_addr = (os.getenv("MAIL_DEFAULT_SENDER") or os.getenv("MAILBOX_NOREPLY_ADDRESS") or "").strip()
    if noreply_addr and "<" in noreply_addr:
        noreply_addr = noreply_addr.split("<")[1].split(">")[0].strip()
    if noreply_addr:
        boxes["noreply"]["address"] = noreply_addr

    for key, env_name in _MAILBOX_ENV_OVERRIDES.items():
        override = (os.getenv(env_name) or "").strip()
        if override and key in boxes:
            boxes[key]["address"] = override

    return boxes


def mailbox_for_address(address: str) -> str | None:
    raw = (address or "").strip().lower()
    if not raw:
        return None
    if "<" in raw and ">" in raw:
        raw = raw.split("<")[1].split(">")[0].strip().lower()
    for key, meta in configured_mailboxes().items():
        if (meta.get("address") or "").lower() == raw:
            return key
    return None


def normalize_email_address(raw: str) -> str:
    text = (raw or "").strip()
    if "<" in text and ">" in text:
        return text.split("<")[1].split(">")[0].strip().lower()
    return text.lower()
