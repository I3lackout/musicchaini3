#!/usr/bin/env python3
"""Strip bad auto-i18n data-i18n keys (class_/id_/type_/for_/style_) and restore labels."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
GEN = ROOT / "static" / "i18n" / "en" / "generated.json"

BAD_KEY = re.compile(r"\.(class_|id_|type_|style_|for_)", re.I)

JINJA_I18N = re.compile(
    r"\{\{\s*_\([\'\"]([^\'\"]+)[\'\"]\)\s*\}\}",
    re.I,
)

BAD_SPAN = re.compile(
    r"<span\s+data-i18n=\"([^\"]+)\"\s*>"
    r"\s*\{\{\s*_\([\'\"]([^\'\"]+)[\'\"]\)(?:\s*\|\s*[^}]+)?\s*\}\}\s*"
    r"</span>",
    re.I,
)

ELEM_BAD_SPAN = re.compile(
    r"<(h[1-6]|button|label|p|a|div|span|td|th|li|strong|small)(\s[^>]*)?>"
    r"\s*<span\s+data-i18n=\"([^\"]+)\"\s*>"
    r"\s*\{\{\s*_\([\'\"]([^\'\"]+)[\'\"]\)(?:\s*\|\s*[^}]+)?\s*\}\}\s*"
    r"</span>\s*</\1>",
    re.I | re.S,
)

FOR_LABELS = {
    "search_query": "🔍 Search:",
    "search_query_live": "🔍 Search:",
    "search_query_ads": "🔍 Search:",
    "email": "Email",
    "password": "Password",
    "recipient": "Recipient",
    "message": "Message",
    "playlistname": "Playlist name",
    "playlistdescription": "Description",
    "editplaylistname": "Playlist name",
    "editplaylistdescription": "Description",
    "platforms": "Platforms",
}

MULTIPLIER_LABELS = {
    ("love", "1"): "1x ❤️",
    ("love", "3"): "3x 💕",
    ("love", "5"): "5x ❤️‍🔥",
    ("love", "8"): "8x 💖",
    ("love", "13"): "13x ✨",
    ("love", "custom"): "🎯 Custom",
    ("boost", "1"): "1x ⚡",
    ("boost", "3"): "3x 🚀",
    ("boost", "5"): "5x 🔥",
    ("boost", "8"): "8x 💫",
    ("boost", "13"): "13x 🌟",
    ("boost", "custom"): "🎯 Custom",
    ("tip", "1"): "1x 💸",
    ("tip", "3"): "3x 💰",
    ("tip", "5"): "5x 💵",
    ("tip", "8"): "8x 💎",
    ("tip", "13"): "13x 🏆",
    ("tip", "custom"): "🎯 Custom",
}


def is_bad_key(key: str) -> bool:
    return bool(BAD_KEY.search(key))


def is_attr_value(value: str) -> bool:
    s = (value or "").strip()
    return (
        s.startswith("class=")
        or s.startswith("id=")
        or s.startswith("type=")
        or s.startswith("style=")
        or ('class="' in s and ("data-" in s or "onclick=" in s))
    )


def parse_attr_blob(blob: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for m in re.finditer(r'([\w:-]+)="([^"]*)"', blob):
        attrs[m.group(1)] = m.group(2)
    return attrs


def label_for_key(key: str, value: str, tag: str) -> str:
    attrs = parse_attr_blob(value) if value else {}
    if "sia-multiplier-btn" in attrs.get("class", ""):
        action = attrs.get("data-action", "")
        mult = attrs.get("data-multiplier", "")
        return MULTIPLIER_LABELS.get((action, mult), f"{mult}x")
    if "tip-amount-btn" in attrs.get("class", "") or "tip_amount_btn" in key:
        amount = attrs.get("data-amount", "")
        return f"{amount} McCC" if amount else "Tip"
    if ".for_" in key:
        field = key.split(".for_")[-1]
        return FOR_LABELS.get(field, field.replace("_", " ").title())
    if "type_submit" in key:
        if "comment" in key:
            return "💬 Comment"
        if "reactivate" in key:
            return "Reactivate account"
        if "report_bug" in key:
            return "Submit Bug Report"
        if "reset_password" in key or "btnbtn_success" in key:
            return "Submit"
        return "Submit"
    if tag.lower() == "button" and attrs.get("id") == "closeAutomationPanel":
        return "×"
    if value and not is_attr_value(value):
        return value
    slug = key.split(".")[-1]
    if slug.startswith("class_"):
        slug = slug[6:]
    if slug.startswith("id_"):
        slug = slug[3:]
    return slug.replace("_", " ").strip().title() or key


def rebuild_element(tag: str, existing_attrs: str, key: str, catalog: dict[str, str]) -> str:
    value = catalog.get(key, "")
    label = label_for_key(key, value, tag)
    attrs = (existing_attrs or "").strip()

    if value and is_attr_value(value):
        blob = value.strip()
        if tag.lower() == "button":
            return f"<button {blob}>{label}</button>"
        if tag.lower() == "label":
            field = key.split(".for_")[-1] if ".for_" in key else ""
            for_attr = f' for="{field}"' if field else ""
            return f"<label{for_attr} {blob}>{label}</label>"
        if tag.lower() in ("h1", "h2", "h3", "h4", "h5", "h6"):
            return f"<{tag} {blob}>{label}</{tag}>"
        if attrs:
            return f"<{tag}{attrs}>{label}</{tag}>"
        return f"<{tag} {blob}>{label}</{tag}>"

    if attrs:
        return f"<{tag}{attrs}>{label}</{tag}>"
    return f"<{tag}>{label}</{tag}>"


def strip_bad_spans(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    changes = 0

    def fix_elem(m: re.Match) -> str:
        nonlocal changes
        tag, attrs, key = m.group(1), m.group(2) or "", m.group(3)
        if not is_bad_key(key):
            return m.group(0)
        changes += 1
        return rebuild_element(tag, attrs, key, catalog)

    text, n = ELEM_BAD_SPAN.subn(fix_elem, text)
    changes += n

    def unwrap_span(m: re.Match) -> str:
        nonlocal changes
        key = m.group(1)
        if not is_bad_key(key):
            return m.group(0)
        value = catalog.get(key, "")
        if value and not is_attr_value(value):
            changes += 1
            return value
        changes += 1
        return label_for_key(key, value, "span")

    text, n = BAD_SPAN.subn(unwrap_span, text)
    changes += n

    # data-i18n directly on an element (no inner span)
    direct = re.compile(
        r'(<[a-z][a-z0-9]*)\s+([^>]*\bdata-i18n="([^"]+)"[^>]*)>'
        r"\s*\{\{\s*_\([\'\"]([^\'\"]+)[\'\"]\)\s*\}\}\s*"
        r"</[a-z][a-z0-9]*>",
        re.I | re.S,
    )

    def fix_direct(m: re.Match) -> str:
        nonlocal changes
        key = m.group(3)
        if not is_bad_key(key):
            return m.group(0)
        tag = m.group(1).lstrip("<")
        attrs = m.group(2)
        attrs = re.sub(r'\s*data-i18n="[^"]+"', "", attrs)
        changes += 1
        return rebuild_element(tag, f" {attrs.strip()}", key, catalog)

    text, n = direct.subn(fix_direct, text)
    changes += n

    return text, changes


def purge_bad_catalog(catalog: dict[str, str]) -> int:
    remove = [k for k, v in catalog.items() if is_bad_key(k) or is_attr_value(v)]
    for k in remove:
        catalog.pop(k, None)
    return len(remove)


def sync_from_root_if_available(path: Path) -> int:
    """Reserved for targeted sync; full-file replace is handled by i18n_restore_corruption."""
    return 0


def run_subscript(name: str) -> None:
    script = ROOT / "scripts" / name
    if not script.is_file():
        return
    subprocess.run([sys.executable, str(script)], cwd=ROOT, check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-restore", action="store_true", help="Skip i18n_restore_corruption.py")
    args = parser.parse_args()

    catalog: dict[str, str] = {}
    if GEN.is_file():
        catalog = json.loads(GEN.read_text(encoding="utf-8"))

    total_span_fixes = 0
    files_changed = 0
    for path in sorted(TEMPLATES.rglob("*.html")):
        text = path.read_text(encoding="utf-8", errors="replace")
        new_text, n = strip_bad_spans(text, catalog)
        if n:
            path.write_text(new_text, encoding="utf-8")
            total_span_fixes += n
            files_changed += 1

    removed = purge_bad_catalog(catalog)
    if GEN.parent.is_dir():
        GEN.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Stripped {total_span_fixes} bad span(s) in {files_changed} template(s)")
    print(f"Purged {removed} bad catalog key(s) from {GEN.name}")

    run_subscript("i18n_strip_auto_markup.py")
    if not args.no_restore:
        run_subscript("i18n_restore_corruption.py")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
