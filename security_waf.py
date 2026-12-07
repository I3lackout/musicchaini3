import os
from datetime import datetime, timedelta
import logging

from flask import request, abort, current_app, flash, jsonify, redirect, url_for
from flask_login import current_user

from extensions import db
# Import from main blockchain_models to avoid conflicts
from blockchain_models import SecurityEvent, BannedIP

_ip_404_cache = {}
_ip_login_fail_cache = {}
_bot_scores = {}

BOT_BAD_UA_PATTERNS = (
    "curl",
    "wget",
    "python",
    "scraper",
    "bot",
    "spider",
    "crawl",
    "ruby",
    "java",
    "libwww",
    "httpclient",
    "go-http-client",
    "axios",
    "masscan",
    "nmap",
    "sqlmap",
    "httpx",
    "aiohttp",
    "postmanruntime",
    "headlesschrome",
    "phantomjs",
    "selenium",
    "puppeteer",
    "scrapy",
    "zgrab",
    "nikto",
    "mj12bot",
    "ahrefsbot",
    "semrushbot",
    "dotbot",
    "petalbot",
    # Media downloaders & converters
    "yt-dlp",
    "youtube-dl",
    "youtubedl",
    "ffmpeg",
    "ffplay",
    "libavformat",
    "streamlink",
    "aria2",
    "cloudscraper",
    "node-fetch",
    "got/",
    "undici",
    "jdownloader",
    "internet download manager",
    "idm/",
    "downloader",
    "media-downloader",
    "rip-audio",
    "videodownload",
)

SEARCH_CRAWLERS = (
    "googlebot",
    "bingbot",
    "duckduckbot",
    "yandexbot",
    "applebot",
    "baiduspider",
)

BOT_BAD_PATHS = (
    "/wp-admin",
    "/wp-content", 
    "/wp-includes",
    "/wp-login",
    "/wp-json",
    "/xmlrpc.php",
    "/admin.php",
    "/wshell",
    "wso.php",
    "/cgi-bin",
    "/vendor/",
    "/plugins/",
    "/themes/",
    "/phpunit",
    "eval-stdin.php",
    "/.env",
    "/.git",
    "/.aws",
    "/.ssh",
    "/config.php",
    "/phpinfo.php",
    "/phpmyadmin",
    "/pma",
    "/shell.php",
    "/backdoor.php",
    "/webshell",
    "/solr",
    "/actuator",
    "/telescope",
)

BLOCK_THRESHOLD = 120
BAN_THRESHOLD = 200
JS_CHALLENGE_COOKIE = "mc_js_ok"

try:
    from blueprint_files.me3r_bp import add_solver_message as _motorx_logger
except Exception:
    _motorx_logger = None


def get_client_ip():
    for header in ("CF-Connecting-IP", "X-Real-IP", "X-Forwarded-For"):
        raw = (request.headers.get(header) or "").strip()
        if not raw:
            continue
        if header == "X-Forwarded-For":
            return raw.split(",")[0].strip()
        return raw
    return request.remote_addr or "0.0.0.0"


def record_security_event(reason, severity="low", status_code=None):
    ev = SecurityEvent(
        ip=get_client_ip(),
        path=request.path[:512],
        method=request.method,
        status_code=status_code,
        severity=severity,
        reason=reason[:255],
        user_agent=request.headers.get("User-Agent", "")[:512],
        user_id=current_user.get_id() if getattr(current_user, "is_authenticated", False) else None,
    )
    db.session.add(ev)
    db.session.commit()
    _log_security_event(reason, severity, status_code)


def _log_security_event(reason, severity, status_code):
    severity = severity or "info"
    log_message = f"[Security] {severity.upper()} {reason} on {request.path} status={status_code} ip={get_client_ip()}"
    logger = current_app.logger if current_app else logging.getLogger(__name__)
    log_fn = getattr(logger, severity.lower(), logger.info)
    log_fn(log_message)
    if _motorx_logger:
        try:
            _motorx_logger(
                f"{log_message}",
                level=severity.upper(),
                anchor="security_event",
            )
        except Exception:
            pass


def _ensure_ban(ip, reason, duration_hours=24):
    ban_until = datetime.utcnow() + timedelta(hours=duration_hours)
    banned = BannedIP.query.filter_by(ip=ip).first()
    if banned:
        banned.expires_at = ban_until
        banned.reason = reason
    else:
        banned = BannedIP(ip=ip, reason=reason, expires_at=ban_until)
        db.session.add(banned)
    db.session.commit()
    record_security_event(reason, severity="high", status_code=403)


def check_banned_ip():
    ip = get_client_ip()
    if _is_trusted_ip(ip):
        return
    banned = BannedIP.query.filter_by(ip=ip).first()
    if banned and banned.is_active():
        # Auto-clear false-positive 404/bot bans for authenticated users
        reason_str = (banned.reason or "").lower()
        if _is_logged_in_user() and (
            "excessive 404" in reason_str
            or "botscore" in reason_str
            or "anticonverter" in reason_str
            or "mediashield" in reason_str
        ):
            try:
                db.session.delete(banned)
                db.session.commit()
                _ip_404_cache.pop(ip, None)
                _bot_scores.pop(ip, None)
            except Exception:
                db.session.rollback()
            return
        record_security_event("Blocked banned IP", severity="high", status_code=403)
        abort(403)


def waf_basic_rules():
    path = request.path.lower()
    qs = request.query_string.decode("utf-8", errors="ignore").lower()
    
    # Block path traversal attacks
    if "%2e" in path or "../" in path or "..%2f" in path or "..%5c" in path:
        record_security_event("Blocked path traversal attack", severity="high", status_code=403)
        abort(403)
    
    # Block encoded attacks
    if "%ad" in qs.lower() or "allow_url_include" in qs.lower():
        record_security_event("Blocked encoded PHP attack", severity="high", status_code=403)
        abort(403)
    
    # WP/Joomla patterns
    wp_patterns = (
        "/wp-admin", "/wp-content", "/wp-includes", "wp-config", "/wp-", "wso.php",
        "goods.php", "file5.php", "/plugins/", "/templates/beez3"
    )
    if any(p in path for p in wp_patterns):
        record_security_event("Blocked WP/Joomla scan pattern", severity="medium", status_code=404)
        abort(404)

    # PHPUnit RCE attempts
    if "phpunit" in path and "eval-stdin.php" in path:
        record_security_event("Blocked PHPUnit RCE attempt", severity="high", status_code=403)
        abort(403)
    
    # ThinkPHP RCE attempts
    if "think\\app" in qs or "invokefunction" in qs:
        record_security_event("Blocked ThinkPHP RCE attempt", severity="high", status_code=403)
        abort(403)
    
    # PEAR command injection
    if "pearcmd" in qs or "config-create" in qs:
        record_security_event("Blocked PEAR command injection", severity="high", status_code=403)
        abort(403)

    # SQL/LFI patterns
    if "union select" in qs or "load_file(" in qs:
        record_security_event("Blocked SQL/LFI probe", severity="high", status_code=403)
        abort(403)
    
    # Docker API attempts
    if "containers/json" in path:
        record_security_event("Blocked Docker API attempt", severity="high", status_code=403)
        abort(403)


def _update_counter(cache, ip, window_seconds):
    now = datetime.utcnow()
    count, first = cache.get(ip, (0, now))
    if (now - first).total_seconds() > window_seconds:
        cache[ip] = (1, now)
        return 1, now
    cache[ip] = (count + 1, first)
    return cache[ip]


def _get_bot_score_entry(ip):
    entry = _bot_scores.get(ip)
    now = datetime.utcnow()
    # Reset bot score if inactive for over 1 hour
    if not entry or (now - entry.get("last", now)).total_seconds() > 3600:
        entry = {
            "score": 0,
            "ua": request.headers.get("User-Agent", "")[:512],
            "last": now,
        }
        _bot_scores[ip] = entry
    return entry


def _apply_bot_score(ip, amount, message, severity="medium", status_code=406, ban_reason=None):
    entry = _get_bot_score_entry(ip)
    entry["score"] += amount
    entry["last"] = datetime.utcnow()
    if amount >= 10:
        record_security_event(message, severity=severity, status_code=status_code)
    if entry["score"] >= BAN_THRESHOLD:
        _ensure_ban(ip, ban_reason or message)
        abort(403)
    if entry["score"] >= BLOCK_THRESHOLD:
        abort(status_code or 406)


def _is_search_crawler(ua: str) -> bool:
    if not ua:
        return False
    lower = ua.lower()
    return any(c in lower for c in SEARCH_CRAWLERS)


def _is_bad_user_agent(ua: str) -> bool:
    if not ua or not ua.strip():
        return True
    lower = ua.lower()
    if _is_search_crawler(lower):
        return False
    return any(bad in lower for bad in BOT_BAD_UA_PATTERNS)


def _is_suspicious_path(path: str) -> bool:
    lower = path.lower()
    return any(bad in lower for bad in BOT_BAD_PATHS)


def _is_static_path(path: str) -> bool:
    lower = path.lower()
    return (
        lower.startswith("/static/")
        or lower.startswith("/favicon")
        or lower.startswith("/robots")
        or lower.startswith("/assets/")
        or lower.startswith("/.well-known/")
    )


def _is_trusted_ip(ip: str) -> bool:
    if not ip:
        return False
    trusted_prefixes = ("127.", "::1", "192.168.", "10.", "172.")
    if any(ip.startswith(pref) for pref in trusted_prefixes):
        return True
    # Check environment variable whitelist
    env_whitelist = [x.strip() for x in os.getenv("WAF_WHITELIST_IPS", "").split(",") if x.strip()]
    if ip in env_whitelist:
        return True
    # Check waf_whitelist.txt file
    try:
        whitelist_path = os.path.join(os.path.dirname(__file__), "waf_whitelist.txt")
        if os.path.exists(whitelist_path):
            with open(whitelist_path, "r", encoding="utf-8") as f:
                for line in f:
                    entry = line.strip()
                    if entry and not entry.startswith("#") and entry == ip:
                        return True
    except Exception:
        pass
    return False


def _is_mobile_app_client() -> bool:
    ua = (request.headers.get("User-Agent") or "").lower()
    if "musicchaini3mobile" in ua or "musicchainmobile" in ua:
        return True
    if request.headers.get("X-Requested-With") == "com.musicchaini3.mobile":
        return True
    return False


def _is_claimed_browser(ua: str) -> bool:
    if not ua:
        return False
    lower = ua.lower()
    return "mozilla/" in lower and any(
        token in lower for token in ("chrome/", "safari/", "firefox/", "edg/", "opera/")
    )


def _is_spoofed_browser(ua: str) -> bool:
    """
    Detect automated clients that spoof a standard desktop/mobile browser
    in their User-Agent, but lack the standard HTTP headers that real modern
    browsers always send (Accept-Language, Sec-Fetch/Sec-Ch-Ua, Accept-Encoding).
    """
    if not _is_claimed_browser(ua):
        return False

    if _is_search_crawler(ua):
        return False

    has_accept_lang = bool(request.headers.get("Accept-Language", "").strip())
    has_sec_ch_ua = bool(request.headers.get("Sec-Ch-Ua", "").strip())
    has_sec_fetch = bool(
        request.headers.get("Sec-Fetch-Mode", "").strip()
        or request.headers.get("Sec-Fetch-Dest", "").strip()
    )

    # Real browsers send Accept-Language and either Sec-* headers or Accept-Encoding.
    # An automated script passing only a spoofed User-Agent typically lacks Accept-Language and Sec-*.
    if not has_accept_lang and not has_sec_ch_ua and not has_sec_fetch:
        return True

    return False


def _is_logged_in_user() -> bool:
    try:
        return bool(getattr(current_user, "is_authenticated", False))
    except Exception:
        return False


def botshield_check():
    ip = get_client_ip()
    ua = request.headers.get("User-Agent", "")
    method = request.method
    path = request.path

    if _is_trusted_ip(ip):
        return

    if _is_static_path(path):
        return

    if _is_mobile_app_client():
        return

    # 1. Scanner / probe paths are penalized regardless of claimed browser or login state
    if _is_suspicious_path(path):
        _apply_bot_score(ip, 35, "BotScore: Scanner path detected", severity="medium")
        return

    # Authenticated users browsing valid routes are safe from bot-score checks
    if _is_logged_in_user():
        return

    # 2. Known bot tool User-Agents (curl, python, scraper, etc. even if they contain 'mozilla')
    if _is_bad_user_agent(ua):
        _apply_bot_score(ip, 25, "BotScore: Suspicious User-Agent", severity="low")
        return

    # 3. Missing or empty User-Agent
    if not ua or not ua.strip():
        _apply_bot_score(ip, 20, "BotScore: Missing User-Agent", severity="low")
        return

    # 4. Spoofed browser User-Agent: claims Chrome/Firefox/Safari but missing standard browser headers
    if _is_spoofed_browser(ua):
        _apply_bot_score(ip, 25, "BotScore: Spoofed browser User-Agent", severity="low")
        return

    # 5. Rapid repeated HEAD requests on non-static routes
    if method == "HEAD":
        _apply_bot_score(ip, 5, "BotScore: HEAD request pattern", severity="low")


def handle_404_rate_ban(response):
    if response.status_code != 404:
        return response
    path = request.path or ""
    if _is_static_path(path) or _is_logged_in_user() or _is_mobile_app_client():
        return response
    ip = get_client_ip()
    if _is_trusted_ip(ip):
        return response
    count, first = _update_counter(_ip_404_cache, ip, window_seconds=120)
    if count == 15:
        record_security_event("Possible scanner (15x 404)", severity="medium", status_code=404)
    if count >= 40:
        ban_until = datetime.utcnow() + timedelta(hours=6)
        banned = BannedIP.query.filter_by(ip=ip).first()
        reason = "Automatic ban: excessive 404s"
        if banned:
            banned.expires_at = ban_until
            banned.reason = reason
        else:
            banned = BannedIP(ip=ip, reason=reason, expires_at=ban_until)
            db.session.add(banned)
        db.session.commit()
        record_security_event("IP auto-banned (404 flood)", severity="high", status_code=404)
    return response


SESSION_LOGIN_WINDOW = timedelta(minutes=5)
LOGIN_FAIL_LIMIT = 8
LOGIN_BAN_HOURS = 12


def handle_login_failure():
    ip = get_client_ip()
    now = datetime.utcnow()
    count, first = _ip_login_fail_cache.get(ip, (0, now))
    if (now - first) > SESSION_LOGIN_WINDOW:
        _ip_login_fail_cache[ip] = (1, now)
    else:
        _ip_login_fail_cache[ip] = (count + 1, first)
        count = count + 1
    record_security_event("Failed login attempt", severity="medium", status_code=401)
    if count >= LOGIN_FAIL_LIMIT:
        ban_until = datetime.utcnow() + timedelta(hours=LOGIN_BAN_HOURS)
        reason = "Auto ban: repeated failed logins"
        banned = BannedIP.query.filter_by(ip=ip).first()
        if banned:
            banned.expires_at = ban_until
            banned.reason = reason
        else:
            banned = BannedIP(ip=ip, reason=reason, expires_at=ban_until)
            db.session.add(banned)
        db.session.commit()
        record_security_event("IP auto-banned (login brute force)", severity="high", status_code=401)


# Media formats protected against external rippers and converters
PROTECTED_MEDIA_EXTENSIONS = (
    ".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".wma",
    ".mp4", ".mkv", ".webm", ".avi", ".mov"
)

CONVERTER_BAD_REFERER_PATTERNS = (
    "convert", "downloader", "rip", "savefrom", "y2mate", "ytmp3", "flvto", 
    "clipconverter", "keepvid", "snappea", "ssyoutube", "notube", "loader.to",
    "onlinevideoconverter", "mp3fiber", "freemp3", "tubeninja"
)


def is_media_request(path: str) -> bool:
    """Check if request targets an audio or video file / stream."""
    path_lower = path.lower()
    if any(path_lower.endswith(ext) for ext in PROTECTED_MEDIA_EXTENSIONS):
        return True
    if "/tracks/" in path_lower and ("/audio" in path_lower or "/video" in path_lower):
        return True
    if path_lower.startswith("/static/uploads/") and any(ext in path_lower for ext in PROTECTED_MEDIA_EXTENSIONS):
        return True
    return False


def anti_converter_guard():
    """
    WAF rule to prevent third-party audio/video converters and downloaders
    from scraping or converting MusicChain audio and video streams.
    Respects internal AI workers (I3 Motion, Clipping) and uses progressive scoring.
    """
    path = request.path
    if not is_media_request(path):
        return

    # Check if this is an authorized internal worker (I3 Motion, clipping, localhost)
    try:
        from utils.media_shield import is_internal_worker_request, inspect_media_request
        if is_internal_worker_request():
            return
    except Exception:
        pass

    ip = get_client_ip()
    if _is_trusted_ip(ip):
        return

    ua = request.headers.get("User-Agent", "")
    referer = request.headers.get("Referer", "")
    origin = (request.headers.get("Origin") or "").lower()
    host = (request.headers.get("Host") or "").lower()

    # Inspect media request with MediaShield heuristics
    try:
        from utils.media_shield import inspect_media_request
        allowed, penalty, reason = inspect_media_request(path, ip, ua, referer)
        if not allowed:
            _apply_bot_score(ip, penalty, f"MediaShield: {reason}", severity="high", status_code=403)
            abort(403)
    except Exception as e:
        logger = current_app.logger if current_app else logging.getLogger(__name__)
        logger.warning(f"MediaShield inspection error: {e}")

    # Cross-origin hijack protection
    if origin and host:
        host_clean = host.split(":")[0]
        if host_clean not in origin and not origin.endswith("musicchain.de") and not origin.endswith("localhost") and not origin.endswith("127.0.0.1"):
            _apply_bot_score(ip, 60, f"AntiConverter: Cross-origin media request from {origin[:60]}", severity="medium", status_code=403)
            abort(403)

    # In-App Mobile Exception: allow valid mobile app requests
    if _is_mobile_app_client():
        return

    # Spoofed browser check for anonymous direct file hits
    if not referer and _is_spoofed_browser(ua):
        _apply_bot_score(ip, 35, "AntiConverter: Headless bot scraping media without browser headers", severity="medium", status_code=403)
        abort(403)


def upload_ownership_waf_guard():
    """
    WAF rule to enforce creator ownership on uploads, edits, and third-party
    media imports so a user cannot submit another artist's username or import
    another artist's external tracks.
    """
    path = request.path or ""
    if _is_static_path(path):
        return None
    if not _is_logged_in_user():
        return None

    try:
        from musicchain.security.upload_ownership_guard import (
            assess_upload_request_ownership,
            is_protected_upload_or_import_path,
        )
    except Exception:
        return None

    if not is_protected_upload_or_import_path(path):
        return None

    verdict = assess_upload_request_ownership(request, current_user, session=db.session)
    if verdict.allowed:
        return None

    ip = get_client_ip()
    detail = f"WAF UploadOwnership [{verdict.reason}]"
    if verdict.claimed_creator:
        detail += f" claimed={verdict.claimed_creator!r}"
    try:
        if not _is_trusted_ip(ip):
            _apply_bot_score(ip, 20, detail, severity=verdict.severity, status_code=verdict.status_code)
        else:
            record_security_event(detail, severity=verdict.severity, status_code=verdict.status_code)
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass

    is_api_or_xhr = (
        request.is_json
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or path.lower().startswith(("/scp/", "/platform/", "/media/host", "/upload/"))
    )
    if is_api_or_xhr:
        return (
            jsonify(
                {
                    "success": False,
                    "error": verdict.message,
                    "waf_blocked": True,
                    "reason": verdict.reason,
                }
            ),
            verdict.status_code,
        )

    if (
        path.lower().endswith("/upload_track")
        and getattr(current_user, "username", None)
        and verdict.reason != "cross_account_upload_route"
    ):
        flash(verdict.message, "error")
        return redirect(url_for("upload_track", username=current_user.username))

    abort(verdict.status_code, description=verdict.message)
    return None


def register_waf(app):
    @app.before_request
    def waf_before():
        check_banned_ip()
        waf_basic_rules()
        ownership_resp = upload_ownership_waf_guard()
        if ownership_resp is not None:
            return ownership_resp
        anti_converter_guard()
        botshield_check()

    @app.after_request
    def waf_after(response):
        return handle_404_rate_ban(response)
