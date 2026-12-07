#!/usr/bin/env python3
"""Reseed en/generated.json values for wired data-i18n keys from plain text across repo HTML."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "static" / "i18n" / "en" / "generated.json"
TEMPLATES = ROOT / "templates"

sys.path.insert(0, str(ROOT))
from musicchain.i18n.catalog import i18n_slug  # noqa: E402

TEXT = re.compile(r">([^<>{}\n]{2,280})<")
PREFIXES = (
    "analytics",
    "shop",
    "stream",
    "feed",
    "trading_market",
    "test_pilot",
    "in_depth_score_board",
    "advertising_analytics",
    "TInteractions",
    "PInteractions",
    "SInteractions",
    "uploaded_tracks",
    "advertising",
    "advertising_active",
    "search",
)


def slug_map_from_html(content: str, prefix: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in TEXT.finditer(content):
        t = m.group(1).strip()
        if any(tok in t for tok in ("{{", "}}", "{%", "%}", "_(")):
            continue
        key = i18n_slug(t, prefix)
        if key.startswith(f"{prefix}."):
            out.setdefault(key, t)
    return out


def collect_slug_maps() -> dict[str, str]:
    merged: dict[str, str] = {}
    paths: list[Path] = [ROOT / "analytics.html", ROOT / "shop.html", ROOT / "stream.html"]
    paths.extend(sorted(ROOT.glob("*.html")))
    paths.extend(sorted(TEMPLATES.rglob("*.html")))
    seen: set[Path] = set()
    for path in paths:
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        if "node_modules" in path.parts:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for prefix in PREFIXES:
            merged.update(slug_map_from_html(content, prefix))
    return merged


def wired_keys() -> set[str]:
    keys: set[str] = set()
    for path in TEMPLATES.rglob("*.html"):
        keys.update(re.findall(r'data-i18n="([^"]+)"', path.read_text(encoding="utf-8", errors="replace")))
    return keys


def main() -> int:
    catalog: dict[str, str] = {}
    if GEN.is_file():
        catalog.update(json.loads(GEN.read_text(encoding="utf-8")))
    slug_map = collect_slug_maps()
    filled = 0
    for key in sorted(wired_keys()):
        if key in slug_map:
            if catalog.get(key) != slug_map[key]:
                catalog[key] = slug_map[key]
                filled += 1
        elif key not in catalog or catalog[key] == key:
            catalog[key] = key.split(".", 1)[-1].replace("_", " ").title()
            filled += 1
    GEN.write_text(json.dumps(dict(sorted(catalog.items())), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"slug hits: {len(slug_map)} | reseeded {filled} wired keys | catalog size {len(catalog)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
