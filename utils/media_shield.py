"""
MusicChain MediaShield
======================
5-Layer Media Protection & Anti-Converter Architecture:
1. Internal Worker Whitelist (I3 Motion, Clipping, Localhost)
2. HMAC Signed Streaming Tickets (Short-lived 60-120s, track-bound, IP-bound)
3. Origin & Hotlink Guard (prevents foreign converter scraping)
4. Range-Aware Controlled Streaming (smooth playback, rate-limited bulk leeching)
5. Progressive Scored WAF Rate Limiting
"""

import os
import time
import hmac
import hashlib
import base64
import logging
from typing import Tuple, Optional
from flask import request, current_app

logger = logging.getLogger("MediaShield")

# Secret key for HMAC ticket signing (falls back to Flask SECRET_KEY or persistent env)
MEDIA_SHIELD_SECRET = os.getenv("MEDIA_SHIELD_SECRET", "mc_media_shield_key_993810482_i3")
INTERNAL_WORKER_SECRET = os.getenv("MC_INTERNAL_WORKER_SECRET", "mc_worker_internal_token_secure_i3")

# Protected file extensions for audio and video assets
MEDIA_EXTENSIONS = (
    ".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".wma",
    ".mp4", ".mkv", ".webm", ".avi", ".mov"
)

# Known external online converter / ripper domain signatures
CONVERTER_REFERER_BLACKLIST = (
    "y2mate", "savefrom", "ytmp3", "flvto", "clipconverter",
    "keepvid", "snappea", "ssyoutube", "notube", "loader.to",
    "onlinevideoconverter", "mp3fiber", "freemp3", "tubeninja",
    "audiocutter", "converto", "mp3skull", "anything2mp3"
)

# High-threat automated downloader tools that are NEVER legitimate browsers
AGGRESSIVE_RIPPER_AGENTS = (
    "yt-dlp",
    "youtube-dl",
    "youtubedl",
    "streamlink",
    "aria2",
    "cloudscraper",
    "jdownloader",
    "idm/",
    "internet download manager",
    "media-downloader",
    "rip-audio",
    "videodownload",
    "scrappy",
)


def is_internal_worker_request(req=None) -> bool:
    """
    Check if the incoming request comes from an authorized internal service,
    such as I3 Motion, Audio Clipping worker, or background daemon.
    Requires an explicit authorized worker token (X-MusicChain-Internal).
    """
    r = req or (request if request else None)
    if not r:
        return False

    try:
        # Check direct shared secret header
        worker_auth = r.headers.get("X-MusicChain-Internal")
        if worker_auth and hmac.compare_digest(worker_auth, INTERNAL_WORKER_SECRET):
            return True
    except Exception:
        pass

    return False


def generate_stream_ticket(track_id: int, client_ip: str, ttl_seconds: int = 120) -> str:
    """
    Generate a cryptographically signed, short-lived stream ticket for a given track and client IP.
    Structure: {track_id}:{expiry_timestamp}:{signature}
    """
    secret = MEDIA_SHIELD_SECRET.encode("utf-8")
    try:
        if current_app and current_app.config.get("SECRET_KEY"):
            secret = (current_app.config["SECRET_KEY"] + MEDIA_SHIELD_SECRET).encode("utf-8")
    except Exception:
        pass

    expiry = int(time.time()) + ttl_seconds
    payload = f"{track_id}:{client_ip}:{expiry}".encode("utf-8")
    signature = hmac.new(secret, payload, hashlib.sha256).hexdigest()[:24]

    raw_ticket = f"{track_id}.{expiry}.{signature}"
    return base64.urlsafe_b64encode(raw_ticket.encode("utf-8")).decode("utf-8").rstrip("=")


def verify_stream_ticket(ticket_b64: str, track_id: int, client_ip: str) -> Tuple[bool, str]:
    """
    Verify if a stream ticket is valid, matching the requested track and client, and not expired.
    Returns: (is_valid, reason)
    """
    if not ticket_b64:
        return False, "missing_ticket"

    try:
        # Add padding back if necessary
        padded = ticket_b64 + "=" * (-len(ticket_b64) % 4)
        raw_ticket = base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8")
        parts = raw_ticket.split(".")
        if len(parts) != 3:
            return False, "malformed_ticket"

        t_track_id, t_expiry_str, t_signature = parts
        t_expiry = int(t_expiry_str)

        if int(t_track_id) != int(track_id):
            return False, "track_mismatch"

        if time.time() > t_expiry:
            return False, "ticket_expired"

        secret = MEDIA_SHIELD_SECRET.encode("utf-8")
        try:
            if current_app and current_app.config.get("SECRET_KEY"):
                secret = (current_app.config["SECRET_KEY"] + MEDIA_SHIELD_SECRET).encode("utf-8")
        except Exception:
            pass

        expected_payload = f"{track_id}:{client_ip}:{t_expiry}".encode("utf-8")
        expected_sig = hmac.new(secret, expected_payload, hashlib.sha256).hexdigest()[:24]

        # Use constant-time comparison to prevent timing attacks
        if not hmac.compare_digest(t_signature, expected_sig):
            return False, "invalid_signature"

        return True, "valid"

    except Exception as e:
        logger.warning(f"Failed to verify ticket: {e}")
        return False, "verification_error"


def inspect_media_request(path: str, ip: str, ua: str, referer: str, req=None) -> Tuple[bool, int, str]:
    """
    Evaluates an incoming media request against anti-converter and scraper heuristics.
    Returns: (allowed, penalty_score, reason)
    """
    # Allowed immediately if it's our own internal AI/Worker
    if req and is_internal_worker_request(req):
        return True, 0, "internal_worker"
    if not req:
        try:
            if is_internal_worker_request():
                return True, 0, "internal_worker"
        except Exception:
            pass

    ua_lower = (ua or "").lower()
    ref_lower = (referer or "").lower()

    # 1. Aggressive ripper User-Agents (yt-dlp, aria2, etc.)
    # Note: FFmpeg is NOT blocked here, enabling future external authorized bridges or workers
    for ripper in AGGRESSIVE_RIPPER_AGENTS:
        if ripper in ua_lower:
            return False, 80, f"ripper_agent:{ripper}"

    # 2. Known external converter referer
    for conv in CONVERTER_REFERER_BLACKLIST:
        if conv in ref_lower:
            return False, 100, f"converter_referer:{conv}"

    # 3. Check for obvious scraper tools with zero browser characteristics
    if any(bot in ua_lower for bot in ("curl/", "python-requests", "libwww-perl", "scrapy")):
        return False, 40, "raw_scraper_tool"

    return True, 0, "ok"
