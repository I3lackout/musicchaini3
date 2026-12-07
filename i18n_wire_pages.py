#!/usr/bin/env python3
"""Wire data-i18n markers on restored pages using en/generated.json keys.

Safe: only wraps plain text nodes; skips Jinja, existing markers, and slug-corrupt keys.
Run from repo root: python3 scripts/i18n_wire_pages.py [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
GEN = ROOT / "static" / "i18n" / "en" / "generated.json"

# template path (under templates/) → catalog key prefix
PAGE_PREFIXES: dict[str, str] = {
    "analytics.html": "analytics",
    "advertising_analytics.html": "advertising_analytics",
    "shop.html": "shop",
    "stream.html": "stream",
    "feed.html": "feed",
    "trading_market.html": "trading_market",
    "test_pilot/index.html": "test_pilot",
    "in_depth_score_board.html": "in_depth_score_board",
    "TInteractions.html": "TInteractions",
    "PInteractions.html": "PInteractions",
    "SInteractions.html": "SInteractions",
    "uploaded_tracks.html": "uploaded_tracks",
    "advertising.html": "advertising",
    "advertising_active.html": "advertising_active",
    "search.html": "search",
    "musicchain.html": "musicchain",
}

TAG_CLOSE = r"</(?:h[1-6]|p|label|button|th|td|li|span|strong|small|a|h6|option|dt|dd)>"
BAD_KEY = re.compile(r"\.(class_|id_|type_|style_|for_|onclick_)", re.I)


def load_catalog() -> dict[str, str]:
    if not GEN.is_file():
        return {}
    return json.loads(GEN.read_text(encoding="utf-8"))


def keys_for_prefix(catalog: dict[str, str], prefix: str) -> list[tuple[str, str]]:
    items = [(k, v) for k, v in catalog.items() if k.startswith(f"{prefix}.") and not BAD_KEY.search(k)]
    items.sort(key=lambda kv: len(kv[1]), reverse=True)
    return items


def ensure_import(text: str) -> str:
    imp = '{% from "macros/i18n.html" import ti %}\n'
    if imp in text or "import ti" in text:
        return text
    if "{% block content %}" in text:
        return text.replace("{% block content %}\n", "{% block content %}\n" + imp, 1)
    return text


def wire_value(text: str, key: str, value: str) -> tuple[str, int]:
    if not value or len(value) < 2:
        return text, 0
    if any(tok in value for tok in ("{{", "}}", "{%", "%}")):
        return text, 0
    if f'data-i18n="{key}"' in text:
        return text, 0
    if BAD_KEY.search(key):
        return text, 0

    changes = 0
    wrap = f'<span data-i18n="{key}">{{{{ _(\'{key}\') }}}}</span>'

    # Plain text between tags: >TEXT</tag>
    esc = re.escape(value)
    pat = re.compile(rf"(>)\s*{esc}\s*({TAG_CLOSE})", re.I)
    text, n = pat.subn(rf"\1{wrap}\2", text)
    changes += n

    # <strong>TEXT</strong> inside a line
    pat2 = re.compile(rf"(<strong[^>]*>)\s*{esc}\s*(</strong>)", re.I)
    text, n2 = pat2.subn(rf"\1{wrap}\2", text)
    changes += n2

    return text, changes


def wire_file(rel: str, catalog: dict[str, str], dry_run: bool) -> int:
    prefix = PAGE_PREFIXES[rel]
    path = TEMPLATES / rel
    if not path.is_file():
        print(f"missing: {path}", file=sys.stderr)
        return 0

    original = path.read_text(encoding="utf-8", errors="replace")
    text = ensure_import(original)
    total = 0

    for key, value in keys_for_prefix(catalog, prefix):
        text, n = wire_value(text, key, value)
        total += n

    if text != original and not dry_run:
        path.write_text(text, encoding="utf-8")
    if total:
        mode = "would wire" if dry_run else "wired"
        print(f"{mode} templates/{rel}: {total} marker(s)")
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--file", action="append", help="templates/ relative path (default: all PAGE_PREFIXES)")
    args = parser.parse_args()

    catalog = load_catalog()
    if not catalog:
        print("missing catalog — run scripts/i18n_build_catalog.py first", file=sys.stderr)
        return 1

    targets = args.file or sorted(PAGE_PREFIXES)
    total = 0
    for rel in targets:
        if rel not in PAGE_PREFIXES:
            print(f"unknown page: {rel}", file=sys.stderr)
            continue
        total += wire_file(rel, catalog, args.dry_run)

    print(f"\n{'would add' if args.dry_run else 'added'} {total} marker(s) total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
