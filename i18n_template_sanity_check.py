#!/usr/bin/env python3
"""Scan templates for i18n auto-patch corruption markers."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"

MARKERS: list[tuple[str, re.Pattern[str]]] = [
    ("placeholder_class_text", re.compile(r">P C (White|Orange|Yellow|Green|Red)(?:\s+Underlined)?<")),
    ("placeholder_font_class_text", re.compile(r">Font Size \d+ Px Mono P C \w+<")),
    ("placeholder_card_title", re.compile(r">Card Title[^<]*P C Orange[^<]*<")),
    ("placeholder_mb_heading", re.compile(r">Mb \d+[^<]*P C Orange<")),
    ("placeholder_text_center", re.compile(r">Text Center Mb \d+<")),
    ("btn_label_corruption", re.compile(r">Btnbtn Success<")),
    ("id_as_button_text", re.compile(r">Id [A-Za-z][^<]{8,}<")),
    ("generic_submit_button", re.compile(r"<button([^>]*)>Submit</button>")),
    ("placeholder_h2_resources", re.compile(r">H2Resources<")),
    ("placeholder_heading_itc", re.compile(r">Heading C Itc<")),
    ("placeholder_musicchain_updated", re.compile(r">Musicchain Updated<")),
    ("placeholder_musicchain_notes", re.compile(r">Musicchain Notes<")),
    ("placeholder_aia_value", re.compile(r">Aia Value Text (Success|Warning)<")),
    ("placeholder_hint", re.compile(r">Hint</p>")),
    ("placeholder_btn_create", re.compile(r">Btn Create Data Action")),
    ("broken_btn_class", re.compile(r'class="tier-title"\s+class=')),
    ("bad_data_i18n_key", re.compile(r'data-i18n="[^"]*\.(class_|id_|type_|for_|style_)')),
    ("visible_i18n_slug", re.compile(r">\s*[a-z][a-z0-9_]*\.[a-z0-9_]*\.(class_|id_|type_)[^<]*<", re.I)),
    ("raw_placeholder_visible", re.compile(r">\s*\{(?!error\b)[a-z_]+\}[^<]{0,40}<", re.I)),
]


def scan_file(path: Path) -> list[tuple[str, int, str]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    hits: list[tuple[str, int, str]] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        for name, pat in MARKERS:
            if pat.search(line):
                snippet = line.strip()[:120]
                hits.append((name, line_no, snippet))
    return hits


def main() -> int:
    total_files = 0
    total_hits = 0
    by_kind: dict[str, int] = {}

    for path in sorted(TEMPLATES.rglob("*.html")):
        hits = scan_file(path)
        if not hits:
            continue
        total_files += 1
        rel = path.relative_to(ROOT)
        print(f"\n{rel} ({len(hits)} issue(s))")
        for kind, line_no, snippet in hits[:25]:
            print(f"  L{line_no:4d} [{kind}] {snippet}")
            by_kind[kind] = by_kind.get(kind, 0) + 1
            total_hits += 1
        if len(hits) > 25:
            print(f"  ... +{len(hits) - 25} more")

    print("\n--- summary ---")
    print(f"files with issues: {total_files}")
    print(f"total markers:     {total_hits}")
    for kind, count in sorted(by_kind.items(), key=lambda x: (-x[1], x[0])):
        print(f"  {kind}: {count}")
    return 1 if total_hits else 0


if __name__ == "__main__":
    sys.exit(main())
