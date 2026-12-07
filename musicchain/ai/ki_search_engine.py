"""Semantic, Intent & Thermal-Aware KI-IX Search Engine (Read-Only).

Upgrades ``blueprint_files/ki_search_bp.py`` from static demo fixtures to live
non-deleted ``Track`` indexing, natural-language BPM/mood/thermal intent parsing,
and weighted relevance + thermal momentum ranking.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

from sqlalchemy import desc, or_

import blockchain_models as models

_TOKEN_RE = re.compile(r"\b\w+\b")
_BPM_RANGE_RE = re.compile(r"\b(\d{2,3})\s*[-–to]+\s*(\d{2,3})\s*bpm\b", re.IGNORECASE)
_BPM_SINGLE_RE = re.compile(r"\b(\d{2,3})\s*bpm\b", re.IGNORECASE)

_THERMAL_BOOST: Dict[str, float] = {
    "exploding": 2.2,
    "peaking": 1.9,
    "hot": 1.7,
    "rising": 1.5,
    "emerging": 1.3,
    "warm": 1.1,
    "neutral": 0.6,
    "cool": 0.4,
    "cold": 0.2,
}

_MOOD_SYNONYMS: Dict[str, str] = {
    "chill": "chill",
    "deep": "deep",
    "ambient": "chill",
    "hype": "hype",
    "club": "club",
    "peak": "peak",
    "drive": "drive",
    "groove": "groove",
    "energetic": "energetic",
    "uplifting": "uplifting",
    "bright": "bright",
    "dark": "dark",
    "atmospheric": "atmospheric",
}


def tokenize_text(text: str) -> List[str]:
    return _TOKEN_RE.findall((text or "").lower())


def parse_search_intent(query: str) -> Dict[str, Any]:
    """Parse structured BPM, thermal, mood, and free-text tokens from a KI-IX query."""
    raw = (query or "").strip()
    lower = raw.lower()
    bpm_min: Optional[int] = None
    bpm_max: Optional[int] = None

    m_range = _BPM_RANGE_RE.search(lower)
    if m_range:
        a, b = int(m_range.group(1)), int(m_range.group(2))
        bpm_min, bpm_max = min(a, b), max(a, b)
    else:
        m_single = _BPM_SINGLE_RE.search(lower)
        if m_single:
            target = int(m_single.group(1))
            bpm_min, bpm_max = max(50, target - 8), min(220, target + 8)
        elif "fast" in lower or "high bpm" in lower:
            bpm_min = 128
        elif "slow" in lower or "downtempo" in lower:
            bpm_max = 105

    thermal_filter: Optional[str] = None
    for state in _THERMAL_BOOST:
        if re.search(rf"\b{re.escape(state)}\b", lower):
            thermal_filter = state
            break

    mood_filter: Optional[str] = None
    for kw, canonical in _MOOD_SYNONYMS.items():
        if re.search(rf"\b{re.escape(kw)}\b", lower):
            mood_filter = canonical
            break

    # Strip pure BPM syntax words from free-text tokens so "rising 128 bpm" doesn't require literal "bpm" token
    cleaned = _BPM_RANGE_RE.sub(" ", lower)
    cleaned = _BPM_SINGLE_RE.sub(" ", cleaned)
    free_tokens = [t for t in tokenize_text(cleaned) if t not in ("bpm", "tracks", "track", "music", "songs")]

    return {
        "raw": raw,
        "tokens": free_tokens,
        "bpm_min": bpm_min,
        "bpm_max": bpm_max,
        "thermal": thermal_filter,
        "mood": mood_filter,
    }


def build_live_track_documents(session, *, limit: int = 250) -> List[Dict[str, Any]]:
    """Build KI-IX searchable documents from live, non-deleted Track rows."""
    bounded_limit = max(1, min(int(limit or 250), 500))
    tracks = (
        session.query(models.Track)
        .filter(or_(models.Track.is_deleted == False, models.Track.is_deleted.is_(None)))  # noqa: E712
        .order_by(desc(models.Track.listenings), desc(models.Track.uploaded_at), desc(models.Track.id))
        .limit(bounded_limit)
        .all()
    )

    from routes.user.listening_stats import track_listening_stats_map

    track_stats = track_listening_stats_map(
        [int(t.id) for t in tracks],
        {int(t.id): int(getattr(t, "listenings", 0) or 0) for t in tracks},
    )

    docs: List[Dict[str, Any]] = []
    for t in tracks:
        title = str(getattr(t, "title", None) or getattr(t, "trackname", None) or f"Track #{t.id}")
        artist = str(getattr(t, "artistname", None) or "Unknown Artist")
        genre = str(getattr(t, "genre", None) or "")
        mood_tag = str(getattr(t, "mood_tag", None) or "")
        description = str(getattr(t, "description", None) or "")
        from musicchain.ai.kai_context_engine import _infer_track_thermal_state

        thermal_state = _infer_track_thermal_state(t)
        bpm = getattr(t, "bpm", None)
        energy = getattr(t, "energy", None)
        t_stat = track_stats.get(int(t.id), {})
        listenings = int(t_stat.get("total_listenings", getattr(t, "listenings", 0)) or 0)
        unique_listeners = int(t_stat.get("unique_listeners", 0) or 0)

        tags = [tag for tag in [genre.lower(), mood_tag.lower(), thermal_state, "track", "library"] if tag]
        if bpm:
            tags.append(f"{int(bpm)}bpm")

        searchable = f"{title} {artist} {genre} {mood_tag} {thermal_state} {description} {' '.join(tags)}"
        tokens = tokenize_text(searchable)
        uploaded_at = getattr(t, "uploaded_at", None)
        url = f"/track/{int(t.id)}/{quote_plus(title)}"

        docs.append({
            "id": f"track_{int(t.id)}",
            "track_id": int(t.id),
            "title": title,
            "artist": artist,
            "artistname": artist,
            "genre": genre,
            "mood_tag": mood_tag,
            "bpm": bpm,
            "energy": energy,
            "thermal_state": thermal_state,
            "listenings": listenings,
            "unique_listeners": unique_listeners,
            "playtime": float(getattr(t, "playtime", 0.0) or 0.0),
            "mccc": float(getattr(t, "stored_mccc", None) or getattr(t, "mccc", 0.0) or 0.0),
            "content": description or f"{artist} · {genre or 'MusicChain'} · {mood_tag or thermal_state}",
            "type": "track",
            "source": "library",
            "url": url,
            "tags": tags,
            "timestamp": uploaded_at.isoformat() if uploaded_at else "",
            "tokens": tokens,
            "search_vector": tokens,
        })
    return docs


def rank_and_filter_documents(
    query: str,
    documents: List[Dict[str, Any]],
    *,
    source_filter: str = "",
    bpm_min: Optional[int] = None,
    bpm_max: Optional[int] = None,
    thermal: Optional[str] = None,
    mood: Optional[str] = None,
) -> Dict[str, Any]:
    """Filter and rank documents using text relevance + parsed BPM/mood/thermal intent."""
    intent = parse_search_intent(query)
    eff_bpm_min = bpm_min if bpm_min is not None else intent["bpm_min"]
    eff_bpm_max = bpm_max if bpm_max is not None else intent["bpm_max"]
    eff_thermal = (thermal or intent["thermal"] or "").strip().lower() or None
    eff_mood = (mood or intent["mood"] or "").strip().lower() or None
    norm_source = (source_filter or "").strip().lower()
    if norm_source in ("all", ""):
        norm_source = ""
    elif norm_source == "live_session":
        norm_source = "live"
    elif norm_source == "advertising":
        norm_source = "ad"

    has_structured_filter = any(x is not None for x in (eff_bpm_min, eff_bpm_max, eff_thermal, eff_mood))
    query_tokens = intent["tokens"]

    if not query and not has_structured_filter:
        filtered_all = [
            doc for doc in documents
            if not norm_source or str(doc.get("source") or doc.get("type") or "").lower() == norm_source
        ]
        return {"intent": intent, "results": filtered_all}

    results: List[Dict[str, Any]] = []
    for doc in documents:
        doc_source = str(doc.get("source") or doc.get("type") or "").lower()
        if norm_source and doc_source != norm_source:
            continue

        # Structured BPM filter (when requested, exclude non-matching or non-BPM items)
        doc_bpm = doc.get("bpm")
        if eff_bpm_min is not None or eff_bpm_max is not None:
            if doc_bpm is None:
                continue
            try:
                bpm_val = float(doc_bpm)
            except (TypeError, ValueError):
                continue
            if eff_bpm_min is not None and bpm_val < eff_bpm_min:
                continue
            if eff_bpm_max is not None and bpm_val > eff_bpm_max:
                continue

        doc_thermal = str(doc.get("thermal_state") or "").lower()
        if eff_thermal and eff_thermal not in doc_thermal:
            continue

        doc_mood = str(doc.get("mood_tag") or "").lower()
        doc_tokens = doc.get("tokens") or []
        if eff_mood and eff_mood not in doc_mood and eff_mood not in doc_tokens:
            continue

        # Text score (exact token match + prefix match on title/artist)
        text_score = 0.0
        matched_terms: List[str] = []
        title_lower = str(doc.get("title") or "").lower()
        artist_lower = str(doc.get("artist") or doc.get("artistname") or "").lower()
        doc_token_set = set(doc_tokens)

        for tok in query_tokens:
            if tok in doc_token_set:
                text_score += 2.0
                if tok in title_lower or tok in artist_lower:
                    text_score += 1.5
                matched_terms.append(tok)
            elif tok in title_lower or tok in artist_lower:
                text_score += 1.2
                matched_terms.append(tok)

        if query_tokens and text_score <= 0.0 and not has_structured_filter:
            continue

        # Thermal & popularity boost
        thermal_bonus = _THERMAL_BOOST.get(doc_thermal, 0.5)
        listens = int(doc.get("listenings") or 0)
        pop_bonus = math.log1p(max(0, listens)) * 0.35
        intent_bonus = 2.0 if has_structured_filter else 0.0
        total_score = round(text_score + thermal_bonus + pop_bonus + intent_bonus, 3)

        content = str(doc.get("content") or "")
        results.append({
            "id": doc["id"],
            "track_id": doc.get("track_id"),
            "title": doc["title"],
            "artist": doc.get("artist") or doc.get("artistname") or "",
            "genre": doc.get("genre") or "",
            "bpm": doc_bpm,
            "energy": doc.get("energy"),
            "mood_tag": doc.get("mood_tag") or "",
            "thermal_state": doc_thermal or None,
            "listenings": listens,
            "url": doc.get("url") or "",
            "content": content[:200] + "..." if len(content) > 200 else content,
            "type": doc["type"],
            "source": doc_source,
            "tags": doc.get("tags", []),
            "timestamp": doc.get("timestamp", ""),
            "relevance_score": total_score,
            "matched_terms": matched_terms,
        })

    results.sort(key=lambda r: (r["relevance_score"], r.get("listenings", 0)), reverse=True)
    return {"intent": intent, "results": results}
