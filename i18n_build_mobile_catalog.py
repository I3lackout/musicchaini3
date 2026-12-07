#!/usr/bin/env python3
"""Extract mobile app UI strings → static/i18n/en/mobile.json"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "static" / "i18n" / "en" / "mobile.json"

sys.path.insert(0, str(ROOT))
from musicchain.i18n.catalog import i18n_slug  # noqa: E402

TITLE_RE = re.compile(r'title="([^"]{2,120})"')
ALERT_RE = re.compile(r"Alert\.alert\(\s*['\"]([^'\"]{2,120})['\"]")
LOADING_RE = re.compile(r'loadingLabel="([^"]{2,120})"')
SESSION_RE = re.compile(r'sessionHint="([^"]{2,120})"')
TEXT_CHILD_RE = re.compile(r"<Text[^>]*>([A-Za-z][^<{]{2,80})</Text>")


def collect() -> dict[str, str]:
    found: dict[str, str] = {}
    for path in sorted(SRC.rglob("*.tsx")):
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern in (TITLE_RE, ALERT_RE, LOADING_RE, SESSION_RE):
            for m in pattern.finditer(text):
                s = m.group(1).strip()
                key = i18n_slug(s, "mobile")
                found[key] = s
    # Hand-curated nav keys (stable)
    nav = {
        "mobile.nav.profile": "Profile",
        "mobile.nav.notifications": "Notifications",
        "mobile.nav.notification_settings": "Notification Settings",
        "mobile.nav.language": "Content language",
        "mobile.nav.library": "Library",
        "mobile.nav.tracks": "Tracks",
        "mobile.nav.track_chain": "TrackChain",
        "mobile.nav.music_player": "Music Player",
        "mobile.nav.home": "Home",
        "mobile.common.loading": "Loading…",
        "mobile.common.retry": "Retry",
        "mobile.common.page_unavailable": "Page unavailable",
        "mobile.webview.session_hint": "Sign in on the app first so this page can load your session.",
        "mobile.lang.title": "Content language",
        "mobile.lang.lead": "Choose the language for page content and pop-up messages on MusicChain. Navigation labels stay in English.",
        "mobile.lang.web_settings": "Open MusicChain web settings",
        "mobile.lang.contact": "Translation feedback:",
        "mobile.lang.load_error": "Could not load language",
        "mobile.lang.save_error": "Could not save language",
        "mobile.lang.saved_title": "Content language updated",
        "mobile.lang.saved_body": "Page content and in-app web views will use your choice. Menus stay in English on the website.",
        "mobile.lang.saving": "Saving…",
        "mobile.lang.web_panel_title": "MusicChain language settings",
        "mobile.lang.web_loading": "Loading MusicChain settings…",
        "mobile.lang.web_session": "Sign in on the app first to change language on MusicChain.",
    }
    found.update(nav)
    return dict(sorted(found.items()))


def main() -> int:
    catalog = collect()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(catalog)} mobile keys → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
