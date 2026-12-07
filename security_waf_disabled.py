from datetime import datetime, timedelta
import logging
import os

from flask import request, abort, current_app
from flask_login import current_user

_ip_404_cache = {}
_ip_login_fail_cache = {}
_bot_scores = {}
_banned_ips_cache = {}  # In-memory cache for banned IPs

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
)

BOT_BAD_PATHS = (
    "/wp-admin",
    "/wp-content", 
    "/wp-includes",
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
    "/.well-known/",
    "/.env",
    "/config.php",
    "/phpinfo.php",
    "/shell.php",
    "/backdoor.php",
    "/webshell",
)

# RELAXED THRESHOLDS - Much more lenient
BLOCK_THRESHOLD = 100  # Increased from 45
BAN_THRESHOLD = 200   # Increased from 75
JS_CHALLENGE_COOKIE = "mc_js_ok"

try:
    from blueprint_files.me3r_bp import add_solver_message as _motorx_logger
except Exception:
    _motorx_logger = None


def get_client_ip():
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "0.0.0.0"


def record_security_event(reason, severity="low", status_code=None):
    """Standalone recording that doesn't use database"""
    _log_security_event(reason, severity, status_code)
    
    # Also write to a log file
    try:
        log_dir = "/tmp/musicchain_security"
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, f"security_{datetime.now().strftime('%Y%m%d')}.log")
        
        with open(log_file, "a") as f:
            timestamp = datetime.utcnow().isoformat()
            ip = get_client_ip()
            path = request.path[:512]
            method = request.method
            ua = request.headers.get("User-Agent", "")[:512]
            
            f.write(f"{timestamp} [{severity.upper()}] {reason} | IP:{ip} PATH:{path} METHOD:{method} STATUS:{status_code} UA:{ua}\n")
    except Exception as e:
        print(f"[Security Log Error] Could not write to log file: {e}")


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


def _ensure_ban(ip, reason, duration_hours=6):
    """Standalone ban function that uses in-memory cache"""
    ban_until = datetime.utcnow() + timedelta(hours=duration_hours)
    _banned_ips_cache[ip] = {
        'reason': reason,
        'expires_at': ban_until,
        'created_at': datetime.utcnow()
    }
    record_security_event(f"Banned IP {ip}: {reason}", severity="high", status_code=403)


def check_banned_ip():
    """Standalone IP check using in-memory cache"""
    ip = get_client_ip()
    
    # Check in-memory cache first
    if ip in _banned_ips_cache:
        ban_info = _banned_ips_cache[ip]
        if ban_info['expires_at'] > datetime.utcnow():
            record_security_event("Blocked banned IP", severity="high", status_code=403)
            abort(403)
        else:
            # Expired ban, remove from cache
            del _banned_ips_cache[ip]
    
    # Try to load from database if available (but don't fail if not)
    try:
        from extensions import db
        from blockchain_models import BannedIP
        
        banned = BannedIP.query.filter_by(ip=ip).first()
        if banned and banned.is_active():
            # Cache it for faster future checks
            _banned_ips_cache[ip] = {
                'reason': banned.reason,
                'expires_at': banned.expires_at,
                'created_at': banned.created_at
            }
            record_security_event("Blocked banned IP", severity="high", status_code=403)
            abort(403)
    except Exception:
        # Database not available, skip database check
        pass


def waf_basic_rules():
    path = request.path.lower()
    qs = request.query_string.decode("utf-8", errors="ignore").lower()
    
    # Block path traversal attacks - but be more lenient
    if "%2e" in path and ("../" in path or "..%2f" in path or "..%5c" in path):
        record_security_event("Blocked path traversal attack", severity="high", status_code=403)
        abort(403)
    
    # Block encoded attacks - reduced sensitivity
    if "%ad" in qs.lower() and "allow_url_include" in qs.lower():
        record_security_event("Blocked encoded PHP attack", severity="high", status_code=403)
        abort(403)
    
    # WP/Joomla patterns - only block obvious attacks
    wp_patterns = (
        "/wp-admin", "/wp-content", "/wp-includes", "wp-config", "/wp-", "wso.php",
        "goods.php", "file5.php", "/plugins/", "/templates/beez3"
    )
    # Only block if multiple patterns are present
    wp_matches = sum(1 for p in wp_patterns if p in path)
    if wp_matches >= 2:  # Require at least 2 matches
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

    # SQL/LFI patterns - only block obvious ones
    if "union select" in qs and "load_file(" in qs:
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
    if not entry:
        entry = {
            "score": 0,
            "ua": request.headers.get("User-Agent", "")[:512],
            "last": datetime.utcnow(),
        }
        _bot_scores[ip] = entry
    return entry


def _apply_bot_score(ip, amount, message, severity="medium", status_code=406, ban_reason=None):
    entry = _get_bot_score_entry(ip)
    entry["score"] += amount
    entry["last"] = datetime.utcnow()
    if amount >= 20:  # Increased from 10
        record_security_event(message, severity=severity, status_code=status_code)
    if entry["score"] >= BAN_THRESHOLD:
        _ensure_ban(ip, ban_reason or message)
        abort(403)
    if entry["score"] >= BLOCK_THRESHOLD:
        abort(status_code or 406)


def _is_bad_user_agent(ua):
    if not ua:
        return True
    lower = ua.lower()
    # Be more lenient - only block obvious bots
    obvious_bots = ("curl", "wget", "python", "scraper", "sqlmap", "nmap")
    return any(bad in lower for bad in obvious_bots)


def _is_suspicious_path(path):
    lower = path.lower()
    # Only block obviously suspicious paths
    obvious_suspicious = ("/wp-admin", "/wshell", "wso.php", "/shell.php", "/backdoor.php")
    return any(bad in lower for bad in obvious_suspicious)


def _is_static_path(path):
    lower = path.lower()
    return lower.startswith("/static/") or lower.startswith("/favicon") or lower.startswith("/robots") or lower.startswith("/assets/")


def _is_trusted_ip(ip: str) -> bool:
    trusted_prefixes = ("127.", "::1", "192.168.", "10.", "172.")
    return any(ip.startswith(pref) for pref in trusted_prefixes)


def botshield_check():
    ip = get_client_ip()
    ua = request.headers.get("User-Agent", "")
    method = request.method
    path = request.path

    if _is_trusted_ip(ip):
        return

    # Much more lenient bot detection
    if _is_bad_user_agent(ua):
        _apply_bot_score(ip, 5, "BotScore: Suspicious User-Agent", severity="low")  # Reduced from 15

    if _is_suspicious_path(path):
        _apply_bot_score(ip, 10, "BotScore: Scanner path detected", severity="medium")  # Reduced from 20

    # Don't penalize HEAD requests as much
    if method == "HEAD":
        _apply_bot_score(ip, 2, "BotScore: HEAD request pattern", severity="low")  # Reduced from 5

    # Be more lenient with JS challenge
    if method == "GET" and not _is_static_path(path) and not request.cookies.get(JS_CHALLENGE_COOKIE):
        _apply_bot_score(ip, 3, "BotScore: Missing JS challenge cookie", severity="low")  # Reduced from 8


def handle_404_rate_ban(response):
    if response.status_code != 404:
        return response
    ip = get_client_ip()
    count, first = _update_counter(_ip_404_cache, ip, window_seconds=120)  # Increased window from 60 to 120 seconds
    if count == 10:  # Increased from 3
        record_security_event("Possible scanner (10x 404)", severity="medium", status_code=404)
    if count >= 25:  # Increased from 8
        _ensure_ban(ip, "Automatic ban: excessive 404s")
    return response


SESSION_LOGIN_WINDOW = timedelta(minutes=10)  # Increased from 5
LOGIN_FAIL_LIMIT = 20  # Increased from 8
LOGIN_BAN_HOURS = 6    # Reduced from 12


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
        _ensure_ban(ip, "Auto ban: repeated failed logins")


def register_waf(app):
    @app.before_request
    def waf_before():
        check_banned_ip()
        waf_basic_rules()
        botshield_check()

    @app.after_request
    def waf_after(response):
        return handle_404_rate_ban(response)
