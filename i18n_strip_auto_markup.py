#!/usr/bin/env python3
"""Remove broken auto-i18n markup and restore visible labels/attributes."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
GEN = ROOT / "static" / "i18n" / "en" / "generated.json"

SPAN_I18N = re.compile(
    r'<span data-i18n="([^"]+)">\{\{\s*_\(\'([^\']+)\'\)\s*\}\}</span>',
    re.IGNORECASE,
)

BAD_KEY = re.compile(
    r"\.(class_|id_|type_|style_|for_)|_data_|_aria_|_onclick|_placeholder",
    re.IGNORECASE,
)

def _tj(default: str) -> str:
    return "{{ title | default('" + default.replace("'", "\\'") + "', true) }}"

HEADLINE_FIXES = [
    (
        re.compile(r'<h1 id="Headline-Library">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Library">🏛️📚 {_tj("MusicChain - Library")} 📚🏛️</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-MusicChain" class="MusicChain">[^<]*</h1>', re.I),
        f'<h1 id="Headline-MusicChain" class="MusicChain">⛓️ {_tj("MusicChain - MusicChain")} ⛓️</h1>',
    ),
    (
        re.compile(r'<h1 class="MusicChain">[^<]*</h1>', re.I),
        f'<h1 class="MusicChain">⛓️ {_tj("MusicChain - MusicChain")} ⛓️</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-Stream">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Stream">🌊🌀 {_tj("MusicChain - Stream")} 🌀🌊</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-Feed">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Feed">🔥 {_tj("MusicChain - Feed (Top Tracks)")} 🔥</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-Live">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Live">🔴 {_tj("MusicChain - 🎥🟢 Live-Session 🟢🎥")} 🔴</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-Advertising">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Advertising">📢 {_tj("MusicChain - Advertising Discovery")} 📢</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-Trading-Market">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Trading-Market">{_tj("MusicChain - ⚖️🏦 Trading-Market 🏦⚖️")}</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-Shop">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Shop">🛒🛍️ {_tj("MusicChain - Shop")} 🛍️🛒</h1>',
    ),
    (
        re.compile(r'<h1 class="Shop">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Shop">🛒🛍️ {_tj("MusicChain - Shop")} 🛍️🛒</h1>',
    ),
    (
        re.compile(r'<h1 id="Headline-Analytics">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Analytics">📊 {_tj("MusicChain - Analytics")} 📊</h1>',
    ),
    (
        re.compile(r'<h1 class="analytics3">[^<]*</h1>', re.I),
        f'<h1 id="Headline-Analytics">📊 {_tj("MusicChain - Analytics")} 📊</h1>',
    ),
    (
        re.compile(r'<h1 class="Headline">Headline</h1>', re.I),
        f'<h1 class="Headline">{_tj("MusicChain - Profile")}</h1>',
    ),
    (
        re.compile(r'<h1 class="Headline-Profile-Sub">Headline Profile Sub</h1>', re.I),
        f'<h1 class="Headline-Profile-Sub">{_tj("MusicChain - Profile")}</h1>',
    ),
    (
        re.compile(r'<h1 class="SearchTitle">[^<]*</h1>', re.I),
        f'<h1 class="SearchTitle">{_tj("MusicChain - Search")}</h1>',
    ),
    (
        re.compile(r'<h1 id="Zero" class="FrontpageTitle">[^<]*</h1>', re.I),
        '<h1 id="Zero" class="FrontpageTitle">🎶 📚 MusicChain – Frontpage 📚</h1>',
    ),
]

FOR_LABELS = {
    "search_query": "🔍 Search:",
    "search_query_live": "🔍 Search:",
    "search_query_ads": "🔍 Search:",
}

STYLE_HEADING_TEXT = {
    "style_color_00d4ff_margin_bottom_15px_text_align_center": "📊 Current Session Changes",
    "style_color_667eea_margin_bottom_15px_text_align_center": "📈 Generation Rate",
}


def camel_id(snake: str) -> str:
    parts = re.split(r"[_-]+", snake)
    out = parts[0].lower()
    for p in parts[1:]:
        out += p[:1].upper() + p[1:].lower()
    return out


def strip_span_i18n(text: str) -> tuple[str, int]:
    return SPAN_I18N.subn(r"\2", text)


def fix_headlines(text: str) -> tuple[str, int]:
    changes = 0
    for pat, repl in HEADLINE_FIXES:
        text, n = pat.subn(repl, text)
        changes += n
    return text, changes


def fix_for_labels(text: str) -> tuple[str, int]:
    changes = 0
    for field_id, label in FOR_LABELS.items():
        pat = re.compile(
            rf'(<label\b[^>]*\bfor="{re.escape(field_id)}"[^>]*>)[^<]*(</label>)',
            re.I,
        )
        text, n = pat.subn(rf"\1{label}\2", text)
        changes += n
    return text, changes


def fix_style_headings(text: str) -> tuple[str, int]:
    changes = 0
    for cls, label in STYLE_HEADING_TEXT.items():
        pat = re.compile(
            rf'(<[^>]*\bclass="[^"]*\b{re.escape(cls)}\b[^"]*"[^>]*>)[^<]*(</[^>]+>)',
            re.I,
        )
        text, n = pat.subn(rf"\1{label}\2", text)
        changes += n
    return text, changes


def clean_generated_keys(catalog: dict) -> dict:
    return {k: v for k, v in catalog.items() if not BAD_KEY.search(k)}


def process_file(path: Path, dry_run: bool = False) -> int:
    text = path.read_text(encoding="utf-8", errors="replace")
    original = text
    total = 0
    for fn in (fix_headlines, fix_for_labels, fix_style_headings, strip_span_i18n):
        text, n = fn(text)
        total += n
    if text != original and not dry_run:
        path.write_text(text, encoding="utf-8")
    return total


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    dry_run = "--dry-run" in argv
    paths = [TEMPLATES / name for name in argv if not name.startswith("-")]
    if not paths:
        paths = sorted(TEMPLATES.rglob("*.html"))
    updated = 0
    repairs = 0
    for path in paths:
        if not path.is_file():
            continue
        n = process_file(path, dry_run=dry_run)
        if n:
            updated += 1
            repairs += n
            print(f"fixed {path.relative_to(ROOT)}: {n} repair(s)")
    print(f"\nupdated {updated} file(s), {repairs} repair(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
