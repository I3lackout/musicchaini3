"""Shared i18n helpers for track-interaction (TIA) pages."""

from __future__ import annotations

from musicchain.i18n.catalog import translate
from musicchain.i18n.site_locale import resolve_content_locale


def tia_title(key: str, **kwargs) -> str:
    """Translate a tia_titles.* catalog key for the active content locale."""
    locale = resolve_content_locale()
    return translate(f"tia_titles.{key}", locale, **kwargs)
