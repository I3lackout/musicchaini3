#!/usr/bin/env python3
"""Extract visible English strings from templates → static/i18n/en/generated.json.

Also patches templates that lack i18n markers (simple headings, labels, buttons).
Run from repo root: python3 scripts/i18n_build_catalog.py [--patch]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
OUT_EN = ROOT / "static" / "i18n" / "en" / "generated.json"
OUT_DE = ROOT / "static" / "i18n" / "de" / "generated.json"

sys.path.insert(0, str(ROOT))
from musicchain.i18n.catalog import i18n_slug  # noqa: E402

SKIP_DIRS = {"macros", "email"}
SKIP_FILES = set()
MIN_LEN = 2
MAX_LEN = 280

# Already hand-translated — skip auto keys for these stems
SKIP_STEMS = {
    "settings",
    "login",
    "more",
    "attention",
    "signup",
    "error",
    "403",
    "404",
    "500",
    "profile_information",
    "biography",
    "change_email",
    "change_password",
    "enable_2fa",
    "delete_account",
    "upload_profile_picture",
    "upload_background_picture",
    "notification_settings",
    "settings_creator_identity",
}

TEXT_BETWEEN_TAGS = re.compile(r">([^<>{}\n]{%d,%d})<" % (MIN_LEN, MAX_LEN))
PLACEHOLDER_RE = re.compile(r'placeholder="([^"]{%d,})"' % MIN_LEN)
STRING_LITERAL_RE = re.compile(r'"([A-Za-z][^"]{%d,})"' % (MIN_LEN - 1))


def stem_for(path: Path) -> str:
    if path.parent.name != "templates":
        return path.stem
    return f"{path.parent.name}_{path.stem}" if path.parent.name != "templates" else path.stem


def is_skippable_text(text: str) -> bool:
    t = text.strip()
    if not t or len(t) < MIN_LEN:
        return True
    if "{{" in t or "{%" in t or "}}" in t:
        return True
    if t.startswith("http") or t.startswith("/") or t.startswith("data:"):
        return True
    if re.fullmatch(r"[\d\s\W]+", t):
        return True
    if t in {"true", "false", "none", "null"}:
        return True
    # CSS class-ish
    if re.fullmatch(r"[a-z0-9_-]+", t) and len(t) < 12:
        return True
    return False


def extract_from_file(path: Path) -> dict[str, str]:
    stem = path.stem
    if stem in SKIP_STEMS:
        return {}
    content = path.read_text(encoding="utf-8", errors="replace")
    if "data-i18n" in content and stem in SKIP_STEMS:
        return {}

    prefix = stem.replace("-", "_")[:24]
    found: dict[str, str] = {}

    for m in TEXT_BETWEEN_TAGS.finditer(content):
        text = m.group(1).strip()
        if is_skippable_text(text):
            continue
        key = i18n_slug(text, prefix)
        found[key] = text

    for m in PLACEHOLDER_RE.finditer(content):
        text = m.group(1).strip()
        if is_skippable_text(text) or "{{" in text:
            continue
        key = i18n_slug(text, f"{prefix}_ph")
        found[key] = text

    # String literals in macro calls (index link_item etc.)
    if stem == "index" or "link_item" in content:
        for m in STRING_LITERAL_RE.finditer(content):
            text = m.group(1).strip()
            if is_skippable_text(text) or len(text) > 120:
                continue
            if not re.search(r"[A-Za-z]{3}", text):
                continue
            key = i18n_slug(text, "idx")
            found[key] = text

    return found


def collect_all() -> dict[str, str]:
    merged: dict[str, str] = {}
    if OUT_EN.is_file():
        try:
            merged.update(json.loads(OUT_EN.read_text(encoding="utf-8")))
        except Exception:
            pass
    for path in sorted(TEMPLATES.rglob("*.html")):
        rel = path.relative_to(TEMPLATES)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.name in SKIP_FILES:
            continue
        merged.update(extract_from_file(path))
    return dict(sorted(merged.items()))


def patch_simple_template(path: Path, catalog: dict[str, str]) -> bool:
    """Disabled — auto-patch captured HTML attributes instead of labels. Use manual i18n."""
    return False

    stem = path.stem
    if stem in SKIP_STEMS:
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    if "data-i18n" in text or "import ti" in text:
        return False
    if "{% extends" not in text:
        return False

    prefix = stem.replace("-", "_")[:24]
    changed = False
    import_line = '{% from "macros/i18n.html" import ti %}\n'

    def wrap_tag(match: re.Match) -> str:
        nonlocal changed
        tag = match.group(1)
        body = match.group(2).strip()
        if is_skippable_text(body) or "{{" in body or "data-i18n" in body:
            return match.group(0)
        key = i18n_slug(body, prefix)
        if key not in catalog:
            catalog[key] = body
        changed = True
        return f'<{tag}><span data-i18n="{key}">{{{{ _(\'{key}\') }}}}</span></{tag}>'

    # h1-h6, button, label with plain text
    new_text = re.sub(
        r"<(h[1-6]|button|label|p)([^>]*)>([^<]+)</\1>",
        wrap_tag,
        text,
        flags=re.IGNORECASE,
    )

    if changed and import_line not in new_text:
        new_text = new_text.replace(
            "{% block content %}\n",
            "{% block content %}\n" + import_line,
            1,
        )
        path.write_text(new_text, encoding="utf-8")
    return changed


def patch_index_macro(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    old_link = (
        '            {% macro link_item(counter, url, text, link_id=\'Index-Link\') -%}\n'
        "                {% set counter.value = counter.value + 1 %}\n"
        '                <li class="List-Index"><a href="{{ url }}" id="{{ link_id }}">{{ counter.value }}. {{ text|safe }}</a></li>\n'
        "            {%- endmacro %}"
    )
    new_link = (
        '            {% macro link_item(counter, url, text, link_id=\'Index-Link\') -%}\n'
        "                {% set counter.value = counter.value + 1 %}\n"
        "                {% set ikey = text|i18n_slug('idx') %}\n"
        '                <li class="List-Index"><a href="{{ url }}" id="{{ link_id }}">{{ counter.value }}. <span data-i18n="{{ ikey }}">{{ _(ikey) }}</span></a></li>\n'
        "            {%- endmacro %}"
    )
    old_disabled = (
        '            {% macro disabled_item(counter, text, link_id=\'Index-Link\') -%}\n'
        "                {% set counter.value = counter.value + 1 %}\n"
        '                <li class="List-Index"><span id="{{ link_id }}" class="disabled-link">{{ counter.value }}. {{ text|safe }}</span></li>\n'
        "            {%- endmacro %}"
    )
    new_disabled = (
        '            {% macro disabled_item(counter, text, link_id=\'Index-Link\') -%}\n'
        "                {% set counter.value = counter.value + 1 %}\n"
        "                {% set ikey = text|i18n_slug('idx') %}\n"
        '                <li class="List-Index"><span id="{{ link_id }}" class="disabled-link">{{ counter.value }}. <span data-i18n="{{ ikey }}">{{ _(ikey) }}</span></span></li>\n'
        "            {%- endmacro %}"
    )
    if old_link not in text:
        return False
    text = text.replace(old_link, new_link).replace(old_disabled, new_disabled)
    path.write_text(text, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--patch", action="store_true", help="Patch simple templates")
    args = parser.parse_args()

    catalog = collect_all()
    OUT_EN.parent.mkdir(parents=True, exist_ok=True)
    OUT_EN.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(catalog)} keys → {OUT_EN.relative_to(ROOT)}")

    if args.patch:
        patched = 0
        index_path = TEMPLATES / "index.html"
        if index_path.is_file() and patch_index_macro(index_path):
            patched += 1
            print("Patched index.html macros")
        for path in sorted(TEMPLATES.rglob("*.html")):
            if patch_simple_template(path, catalog):
                patched += 1
        OUT_EN.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Patched {patched} templates")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
