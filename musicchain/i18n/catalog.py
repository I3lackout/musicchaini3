"""Load JSON translation catalogs and translate keys."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from musicchain.i18n.site_locale import DEFAULT_LOCALE, SUPPORTED_LANGUAGES

_CATALOG_DIR = Path(__file__).resolve().parents[2] / "static" / "i18n"


def i18n_slug(text: str, prefix: str = "p") -> str:
    """Deterministic catalog key from visible English copy."""
    raw = str(text or "").strip()
    slug = re.sub(r"[^a-z0-9]+", "_", raw.lower())[:56].strip("_")
    if not slug:
        slug = "text"
    return f"{prefix}.{slug}"


@lru_cache(maxsize=16)
def _load_raw(locale: str) -> dict[str, str]:
    merged: dict[str, str] = {}
    locale_dir = _CATALOG_DIR / locale
    if locale_dir.is_dir():
        for path in sorted(locale_dir.glob("*.json")):
            merged.update(_read_json_file(path))
    root_path = _CATALOG_DIR / f"{locale}.json"
    if root_path.is_file():
        merged.update(_read_json_file(root_path))
    return merged


def _read_json_file(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(key, str) and value is not None:
            out[key] = str(value)
    return out


def get_catalog(locale: str | None = None) -> dict[str, str]:
    locale = locale or DEFAULT_LOCALE
    if locale not in SUPPORTED_LANGUAGES:
        locale = DEFAULT_LOCALE
    merged = dict(_load_raw(DEFAULT_LOCALE))
    if locale != DEFAULT_LOCALE:
        merged.update(_load_raw(locale))
    return merged


def translate(key: str, locale: str | None = None, **kwargs: Any) -> str:
    catalog = get_catalog(locale)
    text = catalog.get(key) or get_catalog(DEFAULT_LOCALE).get(key) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def clear_catalog_cache() -> None:
    _load_raw.cache_clear()
