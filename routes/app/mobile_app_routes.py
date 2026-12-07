"""Mobile app install / open gateway — /app"""

import json
import os
import re
import zipfile
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

from flask import (
    Blueprint,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
    Response,
)
from werkzeug.routing import BuildError

from extensions import db
from blockchain_models import Track

mobile_app_bp = Blueprint("mobile_app", __name__, url_prefix="/app")

_TV_WEB_MIMETYPES = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "application/javascript",
    ".mjs": "application/javascript",
    ".mp3": "audio/mpeg",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".json": "application/json",
}

_DEEP_LINK_SCHEME = os.getenv("MOBILE_APP_SCHEME", "musicchaini3mobile")
_IOS_STORE = os.getenv("MOBILE_APP_IOS_STORE_URL", "").strip()
_IOS_EAS_INSTALL = os.getenv("MOBILE_APP_IOS_EAS_INSTALL_URL", "").strip()
_IOS_EAS_SIMULATOR_ONLY = os.getenv("MOBILE_APP_IOS_EAS_SIMULATOR_ONLY", "").strip().lower() in (
    "1",
    "true",
    "yes",
)
# Mac Simulator artifact — never offer as iPhone install (no install button on /app).
_IOS_SIMULATOR_BUILD_URL = os.getenv("MOBILE_APP_IOS_SIMULATOR_BUILD_URL", "").strip()
_ANDROID_STORE = os.getenv("MOBILE_APP_ANDROID_STORE_URL", "").strip()
_ANDROID_PACKAGE = os.getenv("MOBILE_APP_ANDROID_PACKAGE", "com.musicchaini3.mobile").strip()
_APK_STATIC = os.getenv("MOBILE_APP_APK_STATIC", "downloads/musicchaini3-1.0.47-build67.apk").strip()
_APK_URL = os.getenv("MOBILE_APP_APK_URL", "").strip()
_EAS_INSTALL_URL = os.getenv("MOBILE_APP_EAS_INSTALL_URL", "").strip()
_TV_WGT_STATIC = os.getenv("TV_APP_WGT_STATIC", "downloads/MusicChain-iThree-TV.wgt").strip()
_TV_VERSION_CACHE: dict[str, tuple[int, Optional[str]]] = {}


def _apk_path() -> Optional[Path]:
    static_root = Path(current_app.static_folder or "static")
    candidate = static_root / _APK_STATIC
    return candidate if candidate.is_file() else None


def _tv_wgt_path() -> Optional[Path]:
    static_root = Path(current_app.static_folder or "static")
    candidate = static_root / _TV_WGT_STATIC
    return candidate if candidate.is_file() else None


def _tv_web_dir() -> Path:
    static_root = Path(current_app.static_folder or "static")
    return static_root / "tv_web"


def _tv_wgt_version(wgt_path: Optional[Path]) -> Optional[str]:
    if not wgt_path:
        return None
    try:
        key = str(wgt_path)
        mtime_ns = wgt_path.stat().st_mtime_ns
        cached = _TV_VERSION_CACHE.get(key)
        if cached and cached[0] == mtime_ns:
            return cached[1]
        with zipfile.ZipFile(wgt_path, "r") as zf:
            xml = zf.read("config.xml").decode("utf-8", errors="ignore")
        match = re.search(r'<widget[^>]*\bversion=["\']([^"\']+)["\']', xml)
        version = match.group(1).strip() if match else None
        _TV_VERSION_CACHE[key] = (mtime_ns, version)
        return version
    except Exception:
        return None


def _is_smart_tv_ua() -> bool:
    ua = request.headers.get("User-Agent") or ""
    return bool(re.search(r"SMART-TV|Tizen|Web0S|NetCast|HbbTV", ua, re.I))


def _active_app_category() -> str:
    raw = (request.args.get("category") or request.args.get("tab") or "").strip().lower()
    if raw in ("mobile", "tv"):
        return raw
    return "tv" if _is_smart_tv_ua() else "mobile"


def _safe_url_for(endpoint: str, fallback: str = "/", **values) -> str:
    try:
        return url_for(endpoint, **values)
    except BuildError:
        return fallback


def _continuation_url(**mode: str) -> str:
    fallback = _safe_url_for("main.dashboard", "/dashboard")
    raw = (request.args.get("next") or "").strip()
    path = unquote(raw.split("?", 1)[0].split("#", 1)[0])
    if (
        not path.startswith("/")
        or path.startswith("//")
        or "\\" in path
        or any(ord(char) < 32 for char in path)
        or path.rstrip("/") == "/app"
        or path.startswith("/app/")
        or any(part in (".", "..") for part in path.split("/"))
    ):
        raw = fallback

    target = urlsplit(raw)
    query = [(key, value) for key, value in parse_qsl(target.query, keep_blank_values=True) if key not in mode]
    return urlunsplit(("", "", target.path, urlencode(query + list(mode.items())), target.fragment))


def mobile_app_context():
    apk = None if _APK_URL else _apk_path()
    apk_download_url = _APK_URL or _safe_url_for("mobile_app.download_android", "/app/download/android")
    ios_device_install = bool(_IOS_EAS_INSTALL and not _IOS_EAS_SIMULATOR_ONLY)
    tv_wgt = _tv_wgt_path()
    tv_download_url = _safe_url_for(
        "tv_auth.tv_app_download",
        _safe_url_for("mobile_app.download_tv", "/app/download/tv"),
    )
    return {
        "app_name": "MusicChain i3",
        "active_category": _active_app_category(),
        "deep_link": f"{_DEEP_LINK_SCHEME}://open",
        "deep_link_home": f"{_DEEP_LINK_SCHEME}://",
        "ios_store_url": _IOS_STORE or None,
        "ios_eas_install_url": _IOS_EAS_INSTALL if ios_device_install else None,
        "ios_install_pending": not ios_device_install and not _IOS_STORE,
        "ios_simulator_build_url": _IOS_SIMULATOR_BUILD_URL or None,
        "android_store_url": _ANDROID_STORE or None,
        "android_package": _ANDROID_PACKAGE,
        "apk_available": bool(_APK_URL or apk),
        "apk_download_url": apk_download_url,
        "apk_size_mb": round(apk.stat().st_size / (1024 * 1024), 1) if apk else None,
        "eas_install_url": _EAS_INSTALL_URL or None,
        "tv_available": bool(tv_wgt),
        "tv_download_url": tv_download_url,
        "tv_web_available": (_tv_web_dir() / "index.html").is_file(),
        "tv_web_url": _safe_url_for("mobile_app.tv_web_index", "/app/tv/live/"),
        "tv_page_url": _safe_url_for("tv_auth.tv_app_page", "/app/tv"),
        "tv_activate_url": _safe_url_for("tv_auth.activate", "/tv/activate"),
        "tv_size_label": f"{round(tv_wgt.stat().st_size / 1024)} KB" if tv_wgt else None,
        "tv_version_label": _tv_wgt_version(tv_wgt),
        "desktop_escape_url": _continuation_url(desktop="1"),
        "web_shell_url": _continuation_url(pwa="1", mobile_app="1"),
        "pwa_home_url": _safe_url_for("mobile_app.pwa_home", "/app/home"),
        "pwa_manifest_url": _safe_url_for("mobile_app.pwa_manifest", "/app/manifest.webmanifest"),
    }

@mobile_app_bp.route("/")
@mobile_app_bp.route("")
def landing():
    ua = request.headers.get("User-Agent") or ""
    if "MusicChaini3AppWebView" in ua:
        return redirect(_continuation_url(app_embed="1", mobile_app="1", pwa="1"))
    return render_template(
        "mobile_app/landing.html",
        title="MusicChain App",
        **mobile_app_context(),
    )

@mobile_app_bp.route("/open")
def open_app():
    """Try native open; fall back to landing."""
    ctx = mobile_app_context()
    return render_template(
        "mobile_app/open_redirect.html",
        title="Opening MusicChain…",
        **ctx,
    )

@mobile_app_bp.route("/home")
def pwa_home():
    """PWA start_url — opens main site in standalone-friendly mode."""
    return redirect(_continuation_url(pwa="1", mobile_app="1"))

@mobile_app_bp.route("/manifest.webmanifest")
def pwa_manifest():
    """Web app manifest for Add to Home Screen (iPhone / Android)."""
    root = request.url_root.rstrip("/")
    icon = url_for("static", filename="img/DApp-musicchaini3-20261104.png", _external=True)
    manifest = {
        "name": "MusicChain i3",
        "short_name": "MusicChain",
        "description": "Stream, listen, and earn on the MusicChain.",
        "start_url": f"{root}{url_for('mobile_app.pwa_home')}",
        "scope": f"{root}/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#000000",
        "theme_color": "#ff6d00",
        "categories": ["music", "entertainment"],
        "icons": [
            {
                "src": icon,
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": icon,
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable",
            },
        ],
    }
    return Response(
        json.dumps(manifest),
        mimetype="application/manifest+json",
        headers={"Cache-Control": "no-cache, must-revalidate"},
    )

@mobile_app_bp.route("/sw.js")
def pwa_service_worker():
    static_root = Path(current_app.static_folder or "static")
    response = send_from_directory(
        static_root / "js",
        "mc-pwa-sw.js",
        mimetype="application/javascript",
    )
    response.headers["Service-Worker-Allowed"] = "/"
    return response

@mobile_app_bp.route("/track/<int:track_id>/analytics")
def track_analytics_embed(track_id: int):
    """Chart-only embed for MusicChain i3 mobile library (WebView)."""
    track = db.session.get(Track, track_id)
    if not track:
        abort(404)
    return render_template(
        "mobile_app/track_analytics_embed.html",
        title=f"Track Analytics — {track.title}",
        track_id=track_id,
    )

@mobile_app_bp.route("/download/android")
def download_android():
    if _APK_URL:
        return redirect(_APK_URL)
    apk = _apk_path()
    if not apk:
        return (
            render_template(
                "mobile_app/apk_unavailable.html",
                title="APK not available",
            ),
            503,
        )
    return send_from_directory(
        apk.parent,
        apk.name,
        as_attachment=True,
        download_name=apk.name,
        mimetype="application/vnd.android.package-archive",
    )

@mobile_app_bp.route("/download/tv")
def download_tv():
    """Serve the packaged Samsung Tizen TV .wgt download."""
    tv_wgt = _tv_wgt_path()
    if not tv_wgt:
        abort(404)
    return send_from_directory(
        tv_wgt.parent,
        tv_wgt.name,
        as_attachment=True,
        download_name=tv_wgt.name,
        mimetype="application/octet-stream",
    )

@mobile_app_bp.route("/tv/live")
def tv_web_redirect():
    """Redirect /app/tv/live -> /app/tv/live/ so relative module & stylesheet URLs resolve."""
    return redirect(_safe_url_for("mobile_app.tv_web_index", "/app/tv/live/"))


@mobile_app_bp.route("/tv/live/")
def tv_web_index():
    """Serve the live hosted MusicChain-iThree TV HTML5 app."""
    tv_dir = _tv_web_dir()
    if not (tv_dir / "index.html").is_file():
        abort(404)
    resp = send_from_directory(tv_dir, "index.html", mimetype="text/html")
    resp.headers["Cache-Control"] = "no-cache, must-revalidate"
    return resp


@mobile_app_bp.route("/tv/live/<path:asset_path>")
def tv_web_asset(asset_path: str):
    """Serve hosted TV assets with strict path & MIME safety."""
    tv_dir = _tv_web_dir()
    try:
        root = tv_dir.resolve()
        target = (root / asset_path).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            abort(404)
    except Exception:
        abort(404)
    ext = target.suffix.lower()
    resp = send_from_directory(root, asset_path, mimetype=_TV_WEB_MIMETYPES.get(ext))
    resp.headers["Cache-Control"] = "public, max-age=300" if ext != ".html" else "no-cache"
    return resp


def register_mobile_app_routes(app):
    if mobile_app_bp.name not in app.blueprints:
        app.register_blueprint(mobile_app_bp)
