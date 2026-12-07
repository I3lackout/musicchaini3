#!/usr/bin/env python3
"""Revert i18n patches that captured HTML attributes instead of visible labels."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "static" / "i18n" / "en" / "generated.json"
TEMPLATES = ROOT / "templates"

SPAN_BAD = re.compile(
    r"<(h[1-6]|button|label|p|a|div|span)(\s[^>]*)?>"
    r'<span data-i18n="([^"]+)">\{\{ _\(\'[^\']+\'\) \}\}</span>'
    r"</\1>",
    re.IGNORECASE,
)

# Visible labels for dashboard nav sections
DASH_SECTION_LABELS = {
    "overview": "📊 Overview",
    "network-terminal": "🌐 Network Terminal",
    "users": "👥 Users",
    "resources": "💎 Resources",
    "interactions": "⚡ Interactions",
    "tracks": "🎵 Tracks",
    "tiers": "🏆 Tiers",
}

CLASS_HEADING_LABELS = {
    "h2users": "👥 Users",
    "h2interactions": "⚡ Interactions",
    "h2coins": "🪙 McCC & Resources",
    "dashboard-title": "🎵 MusicChain Dashboard",
    "headline-i3lockchain": "I3lockchain",
}

FILTER_FIELD_LABELS = {
    "block-type": "Block type",
    "block-id": "Block ID",
    "interaction-type": "Interaction type",
    "username": "Username",
    "user-id": "User ID",
    "track-id": "Track ID",
    "transactions": "Transactions",
}


def is_bad_value(value: str) -> bool:
    v = (value or "").strip()
    if not v:
        return False
    if v.startswith("class=") or v.startswith("id="):
        return True
    if 'class="' in v and ("data-section=" in v or "data-field=" in v):
        return True
    return False


def parse_attr_blob(blob: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for m in re.finditer(r'(\w[\w-]*)="([^"]*)"', blob):
        attrs[m.group(1)] = m.group(2)
    return attrs


def label_for_bad(key: str, value: str, tag: str) -> str:
    attrs = parse_attr_blob(value)
    if "data-section" in attrs:
        return DASH_SECTION_LABELS.get(attrs["data-section"], attrs["data-section"].replace("-", " ").title())
    if "data-field" in attrs:
        return FILTER_FIELD_LABELS.get(attrs["data-field"], attrs["data-field"].replace("-", " ").title())
    if "class" in attrs:
        classes = attrs["class"].split()
        for cls in classes:
            norm = cls.lower().replace("_", "")
            if norm in CLASS_HEADING_LABELS:
                return CLASS_HEADING_LABELS[norm]
            if cls == "dashboard-title":
                return CLASS_HEADING_LABELS["dashboard-title"]
            if cls == "telemetry-toggle":
                return "📡 Off"
            if cls == "refresh-btn":
                return "🔄 Refresh"
            if cls == "section-subtitle":
                return "Real-time MusicChain platform statistics"
    if "id" in attrs and tag.lower() in ("h3", "span", "div"):
        if attrs["id"] in ("live-listeners-count", "live-mccc-rate", "live-gas-rate", "live-fuel-rate"):
            return "0"
    # Key-based fallback
    slug = key.split(".")[-1]
    if slug.startswith("class_"):
        slug = slug[6:]
    return slug.replace("_", " ").title()


def attrs_string_from_value(value: str) -> str:
    return value.strip()


def rebuild_match(match: re.Match, catalog: dict[str, str]) -> str:
    tag = match.group(1)
    existing_attrs = (match.group(2) or "").strip()
    key = match.group(3)
    value = catalog.get(key, "")
    if not is_bad_value(value):
        return match.group(0)

    attr_blob = attrs_string_from_value(value)
    label = label_for_bad(key, value, tag)

    if tag.lower() == "button":
        return f"<{tag} {attr_blob}>{label}</{tag}>"
    if tag.lower() in ("h1", "h2", "h3", "h4", "h5", "h6"):
        if 'id="' in attr_blob:
            return f"<{tag} {attr_blob}>{label}</{tag}>"
        return f"<{tag} {attr_blob}>{label}</{tag}>"
    if tag.lower() == "p" and 'class="section-subtitle"' in attr_blob:
        return f'<p class="section-subtitle">{label}</p>'
    if existing_attrs:
        return f"<{tag}{existing_attrs}><span data-i18n=\"{key}\">{{{{ _('{key}') }}}}</span></{tag}>"
    return f"<{tag} {attr_blob}>{label}</{tag}>"


def main() -> int:
    if not GEN.is_file():
        print("No generated.json", file=sys.stderr)
        return 1

    catalog = json.loads(GEN.read_text(encoding="utf-8"))
    bad_keys = {k for k, v in catalog.items() if is_bad_value(v)}
    print(f"Bad keys: {len(bad_keys)}")

    files_changed = 0
    spans_fixed = 0
    for path in sorted(TEMPLATES.rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        new_text, n = SPAN_BAD.subn(lambda m: rebuild_match(m, catalog), text)
        if n:
            path.write_text(new_text, encoding="utf-8")
            files_changed += 1
            spans_fixed += n

    for key in bad_keys:
        catalog.pop(key, None)
    GEN.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Fixed {spans_fixed} spans in {files_changed} templates; removed {len(bad_keys)} bad keys")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
