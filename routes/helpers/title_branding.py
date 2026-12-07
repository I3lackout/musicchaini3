"""Clean page <title> and <h1> branding on non-Welcome pages."""

from __future__ import annotations

import re

WELCOME_ENDPOINTS = frozenset(
    {
        "welcome",
        "welcome_panel",
        "welcome_panel_clean_new",
        "index",
        "main.welcome",
        "main.welcome_panel",
        "main.index",
    }
)

WELCOME_PATHS = frozenset(
    {
        "/",
        "/welcome",
        "/welcome-panel",
        "/welcome_panel_clean_new",
    }
)

_RE_HTML_TAG = re.compile(r"<[^>]+>")
_RE_TITLE_TAG = re.compile(r"(<title\b[^>]*>)(.*?)(</title>)", re.IGNORECASE | re.DOTALL)
_RE_H1_TAG = re.compile(r"(<h1\b[^>]*>)(.*?)(</h1>)", re.IGNORECASE | re.DOTALL)

_RE_SEP_PREFIX = re.compile(
    r"(?<![A-Za-z0-9])MusicChain(?:-?iThree|-?i3|\s+iThree|\s+i3)?\s*[-–—:|~]+\s*",
    re.IGNORECASE,
)
_RE_SEP_SUFFIX = re.compile(
    r"\s*[-–—|:]+\s*MusicChain(?:-?iThree|-?i3|\s+iThree|\s+i3)?(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_RE_ON_SUFFIX = re.compile(
    r"\s+(?:on|auf|en|em|sur)\s+MusicChain(?:-?iThree|-?i3|\s+iThree|\s+i3)?(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_RE_BRAND_WORD = re.compile(
    r"(?<![A-Za-z0-9])MusicChain(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_RE_LEADING_PUNCT = re.compile(r"^[\s\-–—:|/]+|[\s\-–—:|/]+$")
_RE_MULTI_SPACE = re.compile(r"\s{2,}")


def is_welcome_page(*, endpoint: str | None = None, path: str | None = None) -> bool:
    """Return True for Welcome pages whose MusicChain headline must remain."""
    ep = (endpoint or "").strip().lower()
    if ep in WELCOME_ENDPOINTS:
        return True
    norm_path = (path or "").split("?", 1)[0].rstrip("/") or "/"
    return norm_path.lower() in WELCOME_PATHS


def _is_welcome_text(plain_text: str) -> bool:
    low = plain_text.lower()
    return ("welcome" in low or "willkommen" in low or "bienvenid" in low) and "musicchain" in low


def clean_heading_text(raw: str) -> str:
    """Strip MusicChain branding from a non-Welcome title/heading while preserving emojis."""
    if not raw or "musicchain" not in raw.lower():
        return raw
    plain = _RE_HTML_TAG.sub(" ", raw)
    if _is_welcome_text(plain):
        return raw

    cleaned = raw
    cleaned = _RE_SEP_SUFFIX.sub("", cleaned)
    cleaned = _RE_ON_SUFFIX.sub("", cleaned)
    cleaned = _RE_SEP_PREFIX.sub("", cleaned)
    cleaned = _RE_BRAND_WORD.sub("", cleaned)
    cleaned = _RE_MULTI_SPACE.sub(" ", cleaned)
    # Trim stray dashes left immediately after leading emojis or before trailing emojis.
    cleaned = re.sub(r"(\s)[-–—:|]+\s+", r"\1", cleaned)
    cleaned = _RE_LEADING_PUNCT.sub("", cleaned).strip()
    return cleaned or raw


def _clean_h1_fragment(inner_html: str) -> str:
    if not inner_html or "musicchain" not in inner_html.lower():
        return inner_html
    plain = _RE_HTML_TAG.sub(" ", inner_html)
    if _is_welcome_text(plain):
        return inner_html

    parts = _RE_HTML_TAG.split(inner_html)
    tags = _RE_HTML_TAG.findall(inner_html)
    out: list[str] = []
    for idx, text_part in enumerate(parts):
        out.append(clean_heading_text(text_part) if text_part else "")
        if idx < len(tags):
            out.append(tags[idx])
    result = "".join(out).strip()
    return result or inner_html


def strip_musicchain_in_html(
    html: str,
    *,
    endpoint: str | None = None,
    path: str | None = None,
) -> str:
    """Strip MusicChain branding from <title> and <h1> tags on non-Welcome HTML."""
    if not html or "musicchain" not in html.lower():
        return html
    if is_welcome_page(endpoint=endpoint, path=path):
        return html

    html = _RE_TITLE_TAG.sub(
        lambda m: f"{m.group(1)}{clean_heading_text(m.group(2))}{m.group(3)}",
        html,
    )
    html = _RE_H1_TAG.sub(
        lambda m: f"{m.group(1)}{_clean_h1_fragment(m.group(2))}{m.group(3)}",
        html,
    )
    return html
