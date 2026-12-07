"""
TrackIdentity — the only layer where track names/codes exist.

Rule: if it is not in TrackIdentity, it does not exist as a display name.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, List, Optional, Sequence


def resolve_track_code(
    *,
    track_id: int,
    trackname: str = "",
    title: str = "",
) -> str:
    """
    Canonical short code (e.g. VEROM) from DB fields.
    Uppercase alphanumeric from trackname, else title, else T{id}.
    """
    for candidate in (trackname, title):
        raw = (candidate or "").strip()
        if not raw:
            continue
        compact = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
        if compact:
            return compact[:48]
    return f"T{int(track_id)}"


def _unique_aliases(*parts: str) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for part in parts:
        text = (part or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


@dataclass(frozen=True)
class TrackIdentity:
    """Canonical track node identity — names live here only."""

    track_id: int
    code: str
    title: str
    creator: str
    aliases: List[str] = field(default_factory=list)

    @classmethod
    def from_track_row(cls, track) -> TrackIdentity:
        """Build from blockchain_models.Track (or dict with same fields)."""
        if isinstance(track, dict):
            tid = int(track.get("id") or track.get("track_id") or 0)
            trackname = str(track.get("trackname") or "")
            title = str(track.get("title") or "")
            creator = str(
                track.get("artistname")
                or track.get("creator")
                or track.get("username")
                or "Unknown"
            )
        else:
            tid = int(getattr(track, "id", 0) or 0)
            trackname = str(getattr(track, "trackname", "") or "")
            title = str(getattr(track, "title", "") or "")
            creator = str(getattr(track, "artistname", "") or "Unknown")

        code = resolve_track_code(track_id=tid, trackname=trackname, title=title)
        aliases = _unique_aliases(code, trackname, title)
        aliases = [a for a in aliases if a != code]
        display_title = title or trackname or code

        return cls(
            track_id=tid,
            code=code,
            title=display_title,
            creator=creator,
            aliases=aliases,
        )

    def display_name(self, *, prefer_code: bool = False) -> str:
        """Primary label for UI — code or human title."""
        return self.code if prefer_code else (self.title or self.code)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def alias_line(self) -> str:
        """Optional evolution string: VEROM // Memory Dominated (from view layer)."""
        if not self.aliases:
            return self.code
        return " · ".join([self.code] + self.aliases[:2])
