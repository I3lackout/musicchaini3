"""Biography external links — partial save (only checked fields)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

# (user column, normalize platform key)
BIOGRAPHY_LINK_FIELDS: List[Tuple[str, str]] = [
    ("website", "website"),
    ("soundcloud", "soundcloud"),
    ("youtube", "youtube"),
    ("spotify", "spotify"),
    ("apple_music", "apple_music"),
    ("bandcamp", "bandcamp"),
    ("vimeo", "vimeo"),
    ("instagram", "instagram"),
    ("twitter", "x"),
    ("facebook", "facebook"),
    ("mixcloud", "mixcloud"),
    ("tiktok", "tiktok"),
    ("other_link", "other"),
]


def _normalize_link(platform: str, raw: str) -> Optional[str]:
    from musicchain.identity.creator_identity import normalize_channel_url

    value = (raw or "").strip()
    if not value:
        return None
    url = normalize_channel_url(platform, value)
    if not url:
        return None
    return url[:255]


def apply_biography_link_updates(user, form) -> Dict[str, Any]:
    """
    Apply only link fields with checkbox update_<field>=1.

    Returns summary: {updated: [...], cleared: [...], skipped: [...]}
    """
    updated: List[str] = []
    cleared: List[str] = []
    skipped: List[str] = []

    for field, platform in BIOGRAPHY_LINK_FIELDS:
        flag = form.get(f"update_{field}")
        if flag not in ("1", "on", "true", "yes"):
            skipped.append(field)
            continue

        raw = form.get(field)
        if raw is None:
            skipped.append(field)
            continue

        normalized = _normalize_link(platform, raw)
        if normalized:
            setattr(user, field, normalized)
            updated.append(field)
        else:
            setattr(user, field, None)
            cleared.append(field)

    return {"updated": updated, "cleared": cleared, "skipped": skipped}
