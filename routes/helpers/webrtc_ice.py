"""WebRTC ICE/TURN configuration for live sessions."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Any

logger = logging.getLogger(__name__)

_METERED_CACHE: dict[str, Any] = {"expires": 0.0, "servers": None}
_COTURN_CACHE: dict[str, Any] = {"expires": 0.0, "servers": None}

_DEFAULT_STUN = [
    {"urls": "stun:stun.l.google.com:19302"},
    {"urls": "stun:stun1.l.google.com:19302"},
]


def _split_urls(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = []
    for chunk in raw.replace(";", ",").split(","):
        url = chunk.strip()
        if url:
            parts.append(url)
    return parts


def _env_turn_servers() -> list[dict[str, Any]]:
    """Static TURN credentials from env (manual or legacy setup)."""
    urls = _split_urls(os.getenv("TURN_URLS"))
    username = (os.getenv("TURN_USERNAME") or "").strip()
    credential = (os.getenv("TURN_CREDENTIAL") or "").strip()
    if not urls or not username or not credential:
        return []
    return [{"urls": urls, "username": username, "credential": credential}]


def _coturn_secret_servers() -> list[dict[str, Any]]:
    """
    Time-limited coturn credentials (use-auth-secret).
    Set TURN_STATIC_SECRET + TURN_URLS in .env — credentials auto-refresh.
    """
    secret = (os.getenv("TURN_STATIC_SECRET") or "").strip()
    urls = _split_urls(os.getenv("TURN_URLS"))
    if not secret or not urls:
        return []

    now = time.time()
    if _COTURN_CACHE.get("servers") and now < float(_COTURN_CACHE.get("expires") or 0):
        return list(_COTURN_CACHE["servers"])

    ttl = int(os.getenv("TURN_CREDENTIAL_TTL", "86400") or 86400)
    user_label = (os.getenv("TURN_USER_LABEL") or "musicchain").strip() or "musicchain"
    expiry = int(now) + max(3600, ttl)
    username = f"{expiry}:{user_label}"
    digest = hmac.new(secret.encode("utf-8"), username.encode("utf-8"), hashlib.sha1).digest()
    credential = base64.b64encode(digest).decode("ascii")

    servers = [{"urls": urls, "username": username, "credential": credential}]
    _COTURN_CACHE["servers"] = servers
    _COTURN_CACHE["expires"] = now + min(3600, ttl / 2)
    return servers


def _metered_turn_servers() -> list[dict[str, Any]]:
    """Optional Metered.ca ephemeral credentials (METERED_TURN_API_KEY)."""
    api_key = (os.getenv("METERED_TURN_API_KEY") or "").strip()
    if not api_key:
        return []

    now = time.time()
    if _METERED_CACHE.get("servers") and now < float(_METERED_CACHE.get("expires") or 0):
        return list(_METERED_CACHE["servers"])

    api_base = (os.getenv("METERED_TURN_API_BASE") or "https://musicchaini3.metered.live").rstrip("/")
    url = f"{api_base}/api/v1/turn/credentials?apiKey={api_key}"
    try:
        import urllib.request

        with urllib.request.urlopen(url, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        logger.warning("Metered TURN credential fetch failed: %s", exc)
        return []

    username = payload.get("username") or payload.get("userName")
    credential = payload.get("credential") or payload.get("password")
    if not username or not credential:
        return []

    servers = [
        {"urls": "stun:stun.relay.metered.ca:80"},
        {
            "urls": [
                "turn:global.relay.metered.ca:80",
                "turn:global.relay.metered.ca:80?transport=tcp",
                "turn:global.relay.metered.ca:443",
                "turns:global.relay.metered.ca:443?transport=tcp",
            ],
            "username": username,
            "credential": credential,
        },
    ]
    _METERED_CACHE["servers"] = servers
    _METERED_CACHE["expires"] = now + 300
    return servers


def _fallback_turn_servers() -> list[dict[str, Any]]:
    """Public fallbacks — often rate-limited (Chrome error 701). Last resort only."""
    return [
        {
            "urls": [
                "turn:openrelay.metered.ca:80",
                "turn:openrelay.metered.ca:443",
                "turn:openrelay.metered.ca:443?transport=tcp",
                "turns:openrelay.metered.ca:443?transport=tcp",
            ],
            "username": "openrelayproject",
            "credential": "openrelayproject",
        }
    ]


def build_ice_servers() -> list[dict[str, Any]]:
    servers: list[dict[str, Any]] = list(_DEFAULT_STUN)
    env_turn = _env_turn_servers()
    coturn_turn = _coturn_secret_servers()
    metered_turn = _metered_turn_servers()

    if env_turn:
        servers.extend(env_turn[:1])
    elif coturn_turn:
        servers.extend(coturn_turn[:1])
    elif metered_turn:
        servers.extend(metered_turn[1:2])
    else:
        logger.warning(
            "No TURN configured (set TURN_URLS + TURN_STATIC_SECRET or run scripts/setup_coturn.sh). "
            "Using public TURN fallback — unreliable for production; ICE will fail on strict NAT."
        )
        servers.extend(_fallback_turn_servers())

    return servers


def build_rtc_configuration(*, force_relay: bool = False) -> dict[str, Any]:
    policy = (os.getenv("WEBRTC_ICE_TRANSPORT_POLICY") or "all").strip().lower()
    if force_relay:
        policy = "relay"
    return {
        "iceServers": build_ice_servers(),
        "iceTransportPolicy": policy if policy in ("all", "relay") else "all",
        "bundlePolicy": "max-bundle",
        "rtcpMuxPolicy": "require",
    }
