"""KAI Context-Aware Platform Copilot, Creator Track Coach & DJ-I3LACKOUT Harmonic Engine.

Strict architectural invariants:
- 100% READ-ONLY against database tables and user balances (AI never mutates balances or ledgers).
- Deterministic offline-first provider by default; optional external Gemini provider activates
  ONLY when ``GEMINI_API_KEY`` is explicitly configured and ``KAI_ENABLE_EXTERNAL_LLM=1``.
- Never logs secrets or raw credentials.
"""

from __future__ import annotations

from datetime import datetime, timezone
import math
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote_plus

from sqlalchemy import desc, or_

import blockchain_models as models


_BPM_SINGLE_RE = re.compile(r"\b(\d{2,3})\s*bpm\b", re.IGNORECASE)
_BPM_RANGE_RE = re.compile(r"\b(\d{2,3})\s*[-–to]+\s*(\d{2,3})\s*bpm\b", re.IGNORECASE)

_MOOD_KEYWORDS: Dict[str, str] = {
    "chill": "Chill / Deep",
    "deep": "Chill / Deep",
    "ambient": "Chill / Deep",
    "hype": "Hype / Club",
    "club": "Hype / Club",
    "peak": "Drive / Peak Time",
    "drive": "Drive / Peak Time",
    "groove": "Energetic Groove",
    "energetic": "Energetic Groove",
    "uplifting": "Bright / Uplifting",
    "bright": "Bright / Uplifting",
    "dark": "Dark / Atmospheric",
    "atmospheric": "Dark / Atmospheric",
}

_THERMAL_KEYWORDS = ("rising", "hot", "warm", "exploding", "peaking", "emerging", "cool", "cold")


def _infer_track_thermal_state(track) -> str:
    """Resolve thermal state from explicit attribute or live track momentum signals."""
    explicit = getattr(track, "thermal_state", None)
    if explicit:
        return str(explicit).strip().lower()
    listens = int(getattr(track, "listenings", 0) or 0)
    likes = int(getattr(track, "like_count", 0) or 0)
    boosts = int(getattr(track, "boost_count", 0) or 0)
    energy = float(getattr(track, "energy", None) or 0.0)
    score = listens + likes * 3 + boosts * 5 + energy * 0.25
    if score >= 120:
        return "hot"
    if score >= 55:
        return "rising"
    if score >= 20:
        return "warm"
    if score > 0:
        return "emerging"
    return "cool"


def _active_tracks_query(session):
    return session.query(models.Track).filter(
        or_(models.Track.is_deleted == False, models.Track.is_deleted.is_(None))  # noqa: E712
    )


def _track_url(track) -> str:
    title = str(getattr(track, "title", None) or getattr(track, "trackname", None) or "track")
    return f"/track/{int(track.id)}/{quote_plus(title)}"


def _media_url(filename: Optional[str]) -> Optional[str]:
    if not filename:
        return None
    clean = str(filename).strip()
    if not clean:
        return None
    if clean.startswith("/") or clean.startswith("http://") or clean.startswith("https://"):
        return clean
    return f"/uploads/{clean.lstrip('/')}"


def classify_kai_intent(message: str) -> str:
    """Deterministically classify a user's KAI prompt into a platform domain intent."""
    text = (message or "").strip().lower()
    if not text:
        return "overview"

    if any(k in text for k in ("legacy", "old upload", "undeclared", "declare", "chain entry", "chain entries", "retroactive")):
        return "legacy_chain"
    if any(k in text for k in ("coach", "my tracks", "track status", "thermal", "pressure", "promo pack", "canvas", "motion", "release ready")):
        return "track_coach"
    if any(k in text for k in ("dj", "harmonic", "mix set", "queue", "theater", "radio")):
        return "dj_queue"
    if any(k in text for k in ("recommend", "music for me", "discover", "bpm", "chill", "hype", "club", "rising", "what should i listen")):
        return "recommendations"
    if any(k in text for k in ("tier", "membership", "xp", "upgrade", "trust", "field boost", "boost", "benefit")):
        return "membership_xp"
    if any(k in text for k in ("analytics", "my stats", "insights", "earnings", "playtime", "scoreboard")):
        return "analytics"
    if any(k in text for k in ("trade", "trading", "escrow", "market", "offer", "expir")):
        return "trading"
    if any(k in text for k in ("council", "penta", "nexus", "governance", "idea", "objectxmotor")):
        return "governance"
    if any(k in text for k in ("playlist", "create playlist")):
        return "playlists"
    if any(k in text for k in ("ring", "kugel", "outer ring", "member ring")):
        return "rings"
    return "overview"


def _extract_music_filters(message: str) -> Dict[str, Any]:
    text = (message or "").strip().lower()
    bpm_min: Optional[int] = None
    bpm_max: Optional[int] = None

    m_range = _BPM_RANGE_RE.search(text)
    if m_range:
        a, b = int(m_range.group(1)), int(m_range.group(2))
        bpm_min, bpm_max = min(a, b), max(a, b)
    else:
        m_single = _BPM_SINGLE_RE.search(text)
        if m_single:
            target = int(m_single.group(1))
            bpm_min, bpm_max = max(50, target - 8), min(220, target + 8)

    mood: Optional[str] = None
    for kw, label in _MOOD_KEYWORDS.items():
        if kw in text:
            mood = label
            break

    thermal: Optional[str] = None
    for kw in _THERMAL_KEYWORDS:
        if kw in text:
            thermal = kw
            break

    return {
        "bpm_min": bpm_min,
        "bpm_max": bpm_max,
        "mood": mood,
        "thermal": thermal,
    }


def _safe_user_summary(session, user) -> Dict[str, Any]:
    if user is None or not getattr(user, "is_authenticated", True):
        return {"authenticated": False}

    uid = int(user.id)
    tier = str(getattr(user, "tier", None) or getattr(user, "membership_tier", None) or "").strip()
    if not tier:
        for flag, label in (
            ("membership_pearl", "Pearl"),
            ("membership_saphir", "Saphir"),
            ("membership_diamond", "Diamond"),
            ("membership_emerald", "Emerald"),
            ("membership_platinum", "Platinum"),
            ("membership_gold", "Gold"),
            ("membership_silver", "Silver"),
            ("membership_bronze", "Bronze"),
            ("membership_iron", "Iron"),
        ):
            if getattr(user, flag, False):
                tier = label
                break
    tier = tier or "Iron"
    xp = float(getattr(user, "xp", 0.0) or 0.0)
    if xp <= 0.0:
        try:
            from musicchain.economics.membership_xp import compute_membership_xp_snapshot

            snap = compute_membership_xp_snapshot(session, user)
            xp = float(snap.get("xp_total", snap.get("xp", 0.0)) or 0.0)
        except Exception:
            pass
    track_count = _active_tracks_query(session).filter(models.Track.user_id == uid).count()

    open_offers = 0
    try:
        open_offers = (
            session.query(models.TradeOffer)
            .filter(models.TradeOffer.user_from_id == uid, models.TradeOffer.status == "open")
            .count()
        )
    except Exception:
        open_offers = 0

    trust_level = None
    trust_label = None
    trust_score = None
    try:
        from musicchain.core.eligibility_engine import evaluate_result

        ev = evaluate_result(user)
        trust_level = ev.level
        trust_label = ev.level_label
        trust_score = round(float(ev.trust_score), 1)
    except Exception:
        pass

    return {
        "authenticated": True,
        "user_id": uid,
        "username": str(getattr(user, "username", "Member") or "Member"),
        "tier": tier,
        "xp": round(xp, 2),
        "track_count": int(track_count),
        "open_trade_offers": int(open_offers),
        "trust_level": trust_level,
        "trust_label": trust_label,
        "trust_score": trust_score,
    }


def build_creator_track_coach(session, track, user=None) -> Dict[str, Any]:
    """Build a read-only AI Creator Release & Chain Readiness Coach report for a single track."""
    if track is None:
        return {"ok": False, "status_code": 404, "error": "Track not found."}
    if getattr(track, "is_deleted", False):
        return {"ok": False, "status_code": 400, "error": "Deleted tracks cannot be coached."}

    bpm = getattr(track, "bpm", None)
    energy = getattr(track, "energy", None)
    mood_tag = getattr(track, "mood_tag", None)
    genre = getattr(track, "genre", None)
    thermal_state = _infer_track_thermal_state(track)
    cover = getattr(track, "track_image_filename", None)
    waveform = getattr(track, "waveform_image_filename", None)
    audio = getattr(track, "audio_filename", None)
    video = getattr(track, "video_filename", None)

    chain_info = None
    try:
        from musicchain.core.legacy_upload_chain import inspect_track_chain_entries

        chain_info = inspect_track_chain_entries(session, track).to_dict()
    except Exception:
        chain_info = {
            "status": "unknown",
            "missing_entries": [],
            "has_action_block": False,
            "has_block_model": False,
            "has_track_chain": False,
        }

    promo_status = None
    try:
        from utils.i3_promo import read_promo_status

        promo_status = read_promo_status(int(track.id))
    except Exception:
        promo_status = None

    checks: List[Dict[str, Any]] = []
    actions: List[Dict[str, str]] = []
    score = 0
    max_score = 100

    # 1. Audio intelligence (25 pts)
    has_audio_intel = bool(bpm) and bool(mood_tag) and energy is not None
    if has_audio_intel:
        score += 25
        checks.append({"key": "audio_intelligence", "ok": True, "label": f"Audio analyzed ({bpm} BPM · {mood_tag} · {energy}% energy)"})
    else:
        checks.append({"key": "audio_intelligence", "ok": False, "label": "BPM / mood / energy analysis incomplete"})
        actions.append({
            "priority": "high",
            "title": "Run I3 Audio Analysis",
            "detail": "Scan BPM, mood, and energy so DJ-I3LACKOUT and KI-IX Search can place this track accurately.",
            "href": "/ki-musicchain-district/theater",
        })

    # 2. Chain entry completeness (30 pts)
    chain_status = (chain_info or {}).get("status", "unknown")
    if chain_status == "declared":
        score += 30
        checks.append({"key": "chain_entries", "ok": True, "label": "Fully declared (Gold ActionBlock + BlockModel + TrackChain)"})
    else:
        missing = (chain_info or {}).get("missing_entries") or []
        if chain_status == "partial":
            score += 15
        checks.append({"key": "chain_entries", "ok": False, "label": f"Chain status: {chain_status} (missing: {', '.join(missing) or 'entries'})"})
        actions.append({
            "priority": "high",
            "title": "Declare Legacy Upload into Chain Entries",
            "detail": "Create missing Gold ActionBlock, BlockModel, and TrackChain entries with zero balance mutation.",
            "href": "/chain/legacy-uploads",
        })

    # 3. Artwork & visual identity (15 pts)
    has_custom_cover = bool(cover) and "default_cover" not in str(cover).lower()
    if has_custom_cover:
        score += 15
        checks.append({"key": "artwork", "ok": True, "label": "Custom track cover attached"})
    else:
        checks.append({"key": "artwork", "ok": False, "label": "Using default cover image"})
        actions.append({
            "priority": "medium",
            "title": "Paint Deterministic Cover in I3 Canvas",
            "detail": "Generate release cover and 9:16 story art driven by your track's BPM, mood, and energy.",
            "href": "/ki-musicchain-district/canvas",
        })

    # 4. Waveform & Motion promo readiness (15 pts)
    has_waveform = bool(waveform)
    has_promo = bool(promo_status and (promo_status.get("status") == "ready" or (promo_status.get("full_video") or {}).get("status") == "ready"))
    if has_waveform or has_promo or bool(video):
        score += 15
        checks.append({"key": "motion_waveform", "ok": True, "label": "Visual media / waveform ready"})
    else:
        checks.append({"key": "motion_waveform", "ok": False, "label": "No waveform or I3 Motion vertical reel yet"})
        actions.append({
            "priority": "medium",
            "title": "Generate Waveform & 15s Reel in I3 Motion",
            "detail": "Cut a 9:16 peak-energy drop highlight and generate a player waveform.",
            "href": "/ki-musicchain-district/motion",
        })

    # 5. Discovery metadata (15 pts)
    has_meta = bool(genre and str(genre).strip() and str(genre).strip() not in ("—", "Unclassified"))
    if has_meta:
        score += 15
        checks.append({"key": "discovery_meta", "ok": True, "label": f"Genre classified ({genre}) · Thermal state: {thermal_state}"})
    else:
        checks.append({"key": "discovery_meta", "ok": False, "label": "Genre tag missing or unclassified"})
        actions.append({
            "priority": "low",
            "title": "Classify Track Genre",
            "detail": "Add a clear genre tag so Library Discovery and Feed filters surface this track.",
            "href": _track_url(track),
        })

    readiness_tier = "Release Ready" if score >= 85 else ("Almost Ready" if score >= 55 else "Needs Setup")

    return {
        "ok": True,
        "status_code": 200,
        "read_only": True,
        "track": {
            "id": int(track.id),
            "title": str(getattr(track, "title", None) or getattr(track, "trackname", None) or f"Track #{track.id}"),
            "artistname": str(getattr(track, "artistname", None) or "Unknown Artist"),
            "genre": genre,
            "bpm": bpm,
            "energy": energy,
            "mood_tag": mood_tag,
            "thermal_state": thermal_state,
            "listenings": int(getattr(track, "listenings", 0) or 0),
            "has_audio": bool(audio),
            "has_video": bool(video),
            "url": _track_url(track),
        },
        "readiness_score": score,
        "max_score": max_score,
        "readiness_tier": readiness_tier,
        "chain_declaration": chain_info,
        "checks": checks,
        "actions": actions,
    }


def _harmonic_transition_score(prev_track, curr_track) -> float:
    """Compute a 0..100 harmonic flow smoothness score between two adjacent tracks."""
    bpm_a = float(getattr(prev_track, "bpm", None) or 124.0)
    bpm_b = float(getattr(curr_track, "bpm", None) or 124.0)
    energy_a = float(getattr(prev_track, "energy", None) or 50.0)
    energy_b = float(getattr(curr_track, "energy", None) or 50.0)

    bpm_diff = abs(bpm_b - bpm_a)
    # Half-time / double-time compatibility bonus
    if abs(bpm_b - bpm_a * 2) < bpm_diff:
        bpm_diff = abs(bpm_b - bpm_a * 2) * 0.6
    elif abs(bpm_b * 2 - bpm_a) < bpm_diff:
        bpm_diff = abs(bpm_b * 2 - bpm_a) * 0.6

    bpm_score = max(0.0, 100.0 - bpm_diff * 3.5)
    energy_diff = abs(energy_b - energy_a)
    energy_score = max(0.0, 100.0 - energy_diff * 1.1)

    mood_bonus = 8.0 if (
        getattr(prev_track, "mood_tag", None)
        and getattr(prev_track, "mood_tag", None) == getattr(curr_track, "mood_tag", None)
    ) else 0.0
    return round(min(100.0, 0.6 * bpm_score + 0.4 * energy_score + mood_bonus), 1)


def build_harmonic_dj_queue(
    session,
    *,
    mode: str = "dj_set",
    genre: Optional[str] = None,
    mood: Optional[str] = None,
    target_bpm: Optional[int] = None,
    limit: int = 12,
) -> Dict[str, Any]:
    """Curate a harmonic DJ-I3LACKOUT queue & Mini-Player playlist payload (read-only)."""
    bounded_limit = max(3, min(int(limit or 12), 30))
    clean_mode = (mode or "dj_set").strip().lower()

    query = _active_tracks_query(session)
    if genre and genre.strip():
        query = query.filter(models.Track.genre.ilike(f"%{genre.strip()}%"))
    if mood and mood.strip() and mood.strip().lower() != "any":
        query = query.filter(models.Track.mood_tag.ilike(f"%{mood.strip()}%"))

    if clean_mode == "hot":
        candidates = query.order_by(desc(models.Track.listenings), desc(models.Track.energy)).limit(bounded_limit).all()
    elif clean_mode == "chill":
        candidates = (
            query.filter(
                (models.Track.energy <= 45)
                | (models.Track.mood_tag.in_(["Chill / Deep", "Melodic Flow", "Dark / Atmospheric"]))
            )
            .order_by(desc(models.Track.uploaded_at))
            .limit(bounded_limit)
            .all()
        )
        if not candidates:
            candidates = query.order_by(models.Track.energy.asc(), desc(models.Track.uploaded_at)).limit(bounded_limit).all()
    elif clean_mode == "fresh":
        candidates = query.order_by(desc(models.Track.uploaded_at), desc(models.Track.id)).limit(bounded_limit).all()
    else:
        raw = query.order_by(desc(models.Track.uploaded_at), desc(models.Track.listenings)).limit(bounded_limit * 3).all()
        if target_bpm is not None:
            raw.sort(key=lambda t: (abs(float(getattr(t, "bpm", None) or target_bpm) - float(target_bpm)), -(getattr(t, "listenings", 0) or 0)))
            raw = raw[:bounded_limit]
        else:
            raw = raw[:bounded_limit]
        # Harmonic ramp: start warm, build BPM & energy smoothly to peak, then gentle cooldown on last 2 tracks
        ordered = sorted(
            raw,
            key=lambda t: (float(getattr(t, "bpm", None) or 124.0), float(getattr(t, "energy", None) or 50.0)),
        )
        if len(ordered) >= 5:
            cooldown = ordered[-2:]
            ramp = ordered[:-2]
            candidates = ramp + list(reversed(cooldown))
        else:
            candidates = ordered

    queue_items: List[Dict[str, Any]] = []
    playlist: List[Dict[str, Any]] = []
    transition_scores: List[float] = []

    for idx, t in enumerate(candidates):
        t_score = 100.0 if idx == 0 else _harmonic_transition_score(candidates[idx - 1], t)
        if idx > 0:
            transition_scores.append(t_score)
        title = str(getattr(t, "title", None) or getattr(t, "trackname", None) or f"Track #{t.id}")
        artist = str(getattr(t, "artistname", None) or "Unknown Artist")
        audio_url = _media_url(getattr(t, "audio_filename", None))
        video_url = _media_url(getattr(t, "video_filename", None))
        cover_url = _media_url(getattr(t, "track_image_filename", None)) or "/static/img/default_cover.jpg"
        track_url = _track_url(t)

        queue_items.append({
            "position": idx + 1,
            "id": int(t.id),
            "title": title,
            "artistname": artist,
            "genre": getattr(t, "genre", None) or "—",
            "bpm": getattr(t, "bpm", None),
            "energy": getattr(t, "energy", None),
            "mood_tag": getattr(t, "mood_tag", None),
            "thermal_state": _infer_track_thermal_state(t),
            "listenings": int(getattr(t, "listenings", 0) or 0),
            "transition_score": t_score,
            "track_url": track_url,
            "audio_url": audio_url,
            "video_url": video_url,
            "cover_url": cover_url,
        })
        playlist.append({
            "id": int(t.id),
            "track_id": int(t.id),
            "title": title,
            "artist": artist,
            "genre": getattr(t, "genre", None) or "MusicChain",
            "bpm": getattr(t, "bpm", None),
            "audioSrc": audio_url or "",
            "videoSrc": video_url or "null",
            "coverSrc": cover_url,
            "trackUrl": track_url,
        })

    avg_flow = round(sum(transition_scores) / len(transition_scores), 1) if transition_scores else 100.0
    bpms = [int(t.bpm) for t in candidates if getattr(t, "bpm", None)]
    bpm_range_label = f"{min(bpms)}–{max(bpms)} BPM" if bpms else "Auto-BPM"
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    notes_lines = [
        "🎧 DJ-I3LACKOUT — Harmonic AI Radio Curation",
        f"⏱️ Curated: {now_str} | Mode: {clean_mode} | Tracks: {len(candidates)}",
        f"🎚️ Tempo Curve: {bpm_range_label} | Harmonic Flow Score: {avg_flow}/100",
    ]
    if genre:
        notes_lines.append(f"🏷️ Genre Filter: {genre}")
    if mood:
        notes_lines.append(f"✨ Mood Filter: {mood}")

    return {
        "ok": True,
        "mode": clean_mode,
        "count": len(queue_items),
        "avg_flow_score": avg_flow,
        "bpm_range": bpm_range_label,
        "show_notes": "\n".join(notes_lines),
        "queue": queue_items,
        "playlist": playlist,
        "tracks_objects": candidates,
    }


def _optional_external_llm_polish(
    deterministic_reply: str,
    *,
    user_message: str,
    intent: str,
    context_summary: Dict[str, Any],
) -> Tuple[str, str, Optional[str]]:
    """Optional opt-in low-budget Gemini polish; always falls back offline when disabled/capped/unavailable."""
    from musicchain.ai.llm_provider import polish_with_optional_gemini

    res = polish_with_optional_gemini(
        deterministic_reply,
        user_message=user_message,
        intent=intent,
        context_summary=context_summary,
    )
    return res.text, res.provider, res.fallback_reason


def answer_kai_query(
    session,
    *,
    message: str,
    user=None,
    ring: str = "member",
) -> Dict[str, Any]:
    """Generate a grounded, read-only KAI response with structured safe Action Cards."""
    clean_msg = (message or "").strip()
    intent = classify_kai_intent(clean_msg)
    user_ctx = _safe_user_summary(session, user)
    is_auth = bool(user_ctx.get("authenticated"))

    cards: List[Dict[str, Any]] = []
    suggestions: List[str] = []
    response_text = ""

    if intent == "legacy_chain":
        if is_auth:
            from musicchain.core.legacy_upload_chain import list_track_chain_declarations

            snap = list_track_chain_declarations(session, user_id=int(user_ctx["user_id"]), include_all=False, limit=150)
            s = snap["summary"]
            response_text = (
                f"⛓️ **Legacy Upload Chain Audit for {user_ctx['username']}:**\n"
                f"- Total active uploads: **{s['total']}**\n"
                f"- Fully declared: **{s['declared']}** · Partial: **{s['partial']}** · Undeclared legacy: **{s['undeclared']}**\n\n"
                "Declaring legacy uploads creates only missing Gold **ActionBlock**, **BlockModel**, and genesis **TrackChain** entries with **zero balance mutation**."
            )
            cards.append({
                "title": "Legacy Upload → Chain Entry Studio",
                "subtitle": f"{s['undeclared'] + s['partial']} track(s) ready for preview or declaration",
                "badge": "Zero Balance Mutation",
                "href": "/chain/legacy-uploads",
                "cta": "Open Studio",
            })
            suggestions = ["Coach my tracks", "Show my analytics", "Recommend music for me"]
        else:
            response_text = (
                "⛓️ **Legacy Upload → Chain Entry Studio** lets creators inspect older uploads and "
                "deterministically declare missing Gold ActionBlocks, BlockModels, and TrackChain genesis entries "
                "with zero balance mutation. Sign in to inspect your catalog."
            )
            cards.append({
                "title": "Sign In to Inspect Uploads",
                "subtitle": "Owner & admin-gated retroactive chain declaration",
                "badge": "Chain Integrity",
                "href": "/login",
                "cta": "Sign In",
            })

    elif intent == "track_coach":
        if is_auth:
            tracks = (
                _active_tracks_query(session)
                .filter(models.Track.user_id == int(user_ctx["user_id"]))
                .order_by(desc(models.Track.uploaded_at), desc(models.Track.id))
                .limit(3)
                .all()
            )
            if tracks:
                lines = [f"🧠 **KAI Creator Track Coach ({user_ctx['username']}):**\n"]
                for t in tracks:
                    report = build_creator_track_coach(session, t, user)
                    top_action = report["actions"][0]["title"] if report["actions"] else "All release checks passing!"
                    lines.append(
                        f"- **{report['track']['title']}** — Readiness **{report['readiness_score']}/100** ({report['readiness_tier']}) · Next: {top_action}"
                    )
                    cards.append({
                        "title": report["track"]["title"],
                        "subtitle": f"{report['readiness_score']}/100 · {top_action}",
                        "badge": report["readiness_tier"],
                        "href": report["actions"][0]["href"] if report["actions"] else report["track"]["url"],
                        "cta": "Improve" if report["actions"] else "Open Track",
                    })
                response_text = "\n".join(lines)
            else:
                response_text = (
                    "🧠 You haven't uploaded any active tracks yet. Upload your first track and I'll coach its BPM, "
                    "I3 Canvas cover, I3 Motion reel, thermal state, and chain declaration!"
                )
                cards.append({
                    "title": "Upload Your First Track",
                    "subtitle": "Automatic I3 Audio, Canvas & Motion promo pipeline",
                    "badge": "Creator Studio",
                    "href": f"/upload_track/{user_ctx['username']}",
                    "cta": "Upload Track",
                })
            suggestions = ["Check my legacy uploads", "Curate a DJ set", "My tier & XP progress"]
        else:
            response_text = "🧠 Sign in to run the **KAI Creator Track Coach** on your uploads for BPM, thermal, promo, and chain readiness."
            cards.append({"title": "Sign In", "subtitle": "Unlock Creator Track Coach", "badge": "Member", "href": "/login", "cta": "Sign In"})

    elif intent == "dj_queue":
        filters = _extract_music_filters(clean_msg)
        target_bpm = None
        if filters["bpm_min"] and filters["bpm_max"]:
            target_bpm = (filters["bpm_min"] + filters["bpm_max"]) // 2
        dj = build_harmonic_dj_queue(
            session,
            mode="chill" if filters["mood"] == "Chill / Deep" else "dj_set",
            mood=filters["mood"],
            target_bpm=target_bpm,
            limit=6,
        )
        if dj["queue"]:
            lines = [
                f"🎧 **DJ-I3LACKOUT Harmonic Set Ready** ({dj['count']} tracks · {dj['bpm_range']} · Flow **{dj['avg_flow_score']}/100**):\n"
            ]
            for item in dj["queue"][:4]:
                lines.append(f"- #{item['position']} **{item['title']}** by {item['artistname']} ({item['bpm'] or 'Auto'} BPM · {item['genre']})")
            response_text = "\n".join(lines)
        else:
            response_text = "🎧 DJ-I3LACKOUT Theater is ready to mix harmonic sets as soon as tracks match your filters."
        cards.append({
            "title": "Launch Hall of Fame Theater",
            "subtitle": f"{dj['bpm_range']} · Harmonic Flow {dj['avg_flow_score']}/100",
            "badge": "DJ-I3LACKOUT",
            "href": "/ki-musicchain-district/theater",
            "cta": "Open Theater",
        })
        suggestions = ["Recommend rising tracks", "Coach my tracks", "Check my legacy uploads"]

    elif intent == "recommendations":
        filters = _extract_music_filters(clean_msg)
        q = _active_tracks_query(session).filter(models.Track.title.isnot(None))
        if filters["bpm_min"] is not None:
            q = q.filter(models.Track.bpm >= filters["bpm_min"])
        if filters["bpm_max"] is not None:
            q = q.filter(models.Track.bpm <= filters["bpm_max"])
        if filters["mood"]:
            q = q.filter(models.Track.mood_tag.ilike(f"%{filters['mood']}%"))

        candidates = q.order_by(desc(models.Track.listenings), desc(models.Track.uploaded_at)).limit(20).all()
        if filters["thermal"]:
            therm_matches = [t for t in candidates if filters["thermal"] in _infer_track_thermal_state(t)]
            tracks = therm_matches[:4] if therm_matches else candidates[:4]
        else:
            tracks = candidates[:4]
        if not tracks:
            tracks = _active_tracks_query(session).filter(models.Track.title.isnot(None)).order_by(desc(models.Track.listenings)).limit(4).all()

        if tracks:
            lines = ["🎵 **KAI Personalized Track Recommendations:**\n"]
            for t in tracks:
                title = str(getattr(t, "title", None) or getattr(t, "trackname", None) or f"Track #{t.id}")
                artist = str(getattr(t, "artistname", None) or "Unknown Artist")
                bpm_label = f"{t.bpm} BPM" if getattr(t, "bpm", None) else "BPM pending"
                thermal = _infer_track_thermal_state(t)
                lines.append(f"- **{title}** by {artist} ({t.genre or 'All'} · {bpm_label} · {thermal})")
                cards.append({
                    "title": title,
                    "subtitle": f"{artist} · {t.genre or 'All'} · {bpm_label}",
                    "badge": str(thermal).upper(),
                    "href": _track_url(t),
                    "cta": "Play Track",
                })
            response_text = "\n".join(lines)
        else:
            response_text = "🎵 No active tracks matched yet — check the [Library](/library) or [Feed](/feed/all) for fresh uploads!"
        suggestions = ["Curate a DJ set", "Show my analytics", "Check my legacy uploads"]

    elif intent == "membership_xp":
        if is_auth:
            trust_line = (
                f"Level {user_ctx['trust_level']} ({user_ctx['trust_label']}, {user_ctx['trust_score']}/100)"
                if user_ctx.get("trust_level") is not None
                else "Active"
            )
            response_text = (
                f"🌟 **Membership & Progression ({user_ctx['username']}):**\n"
                f"- Current Tier: **{user_ctx['tier']}**\n"
                f"- Current XP: **{user_ctx['xp']} XP**\n"
                f"- Trust Eligibility: **{trust_line}**\n\n"
                "Earn XP through consistent listening, verified interactions, and uploads, or amplify rewards with **Thermodynamic Field Boosts**."
            )
            cards.append({
                "title": "I³ank & Membership Progression",
                "subtitle": f"Tier: {user_ctx['tier']} · {user_ctx['xp']} XP",
                "badge": user_ctx["tier"],
                "href": "/i3ank",
                "cta": "View I³ank",
            })
            cards.append({
                "title": "Thermodynamic Field Boosts",
                "subtitle": "Boost listening & creator yields with lower burn",
                "badge": "Economics",
                "href": "/economics",
                "cta": "Explore Boosts",
            })
        else:
            response_text = "🌟 MusicChain tiers scale from **Iron** up through **Pearl** with increasing play/creator multipliers, upload quotas, and KI District ring access."
            cards.append({"title": "Explore Membership", "subtitle": "Compare tiers & multipliers", "badge": "Tiers", "href": "/membership", "cta": "View Tiers"})
        suggestions = ["Coach my tracks", "Trading benefits", "Show my analytics"]

    elif intent == "analytics":
        if is_auth:
            response_text = (
                f"📊 **Live Account Snapshot for {user_ctx['username']}:**\n"
                f"- Tier: **{user_ctx['tier']}** · XP: **{user_ctx['xp']}**\n"
                f"- Active Uploads: **{user_ctx['track_count']}**\n"
                f"- Open Escrow Offers: **{user_ctx['open_trade_offers']}**"
            )
            cards.append({
                "title": "Personal Analytics Hub",
                "subtitle": "Playtime, interactions, and reward flows",
                "badge": "Live Telemetry",
                "href": f"/user/{user_ctx['username']}/start/",
                "cta": "Open Analytics",
            })
            cards.append({
                "title": "In-Depth Scoreboard",
                "subtitle": "Daily listening, live watchtime & SIA metrics",
                "badge": "Scoreboard",
                "href": "/in_depth_score_board",
                "cta": "View Scoreboard",
            })
        else:
            response_text = "📊 Sign in to view your personalized listening analytics, track thermal telemetry, and daily scoreboard."
            cards.append({"title": "Public Insights", "subtitle": "Ecosystem metrics & trends", "badge": "Insights", "href": "/insights", "cta": "View Insights"})
        suggestions = ["Coach my tracks", "Check my legacy uploads", "Recommend music for me"]

    elif intent == "trading":
        open_count = user_ctx.get("open_trade_offers", 0) if is_auth else 0
        response_text = (
            "⚖️ **MusicChain Trading Market (Escrow V1):**\n"
            "- Trade **McCC, FUEL, GAS, PIA, and TIA** with atomic escrow locking.\n"
            "- Open offers carry a **7-day auto-expiry lifecycle** with idempotent refund protection.\n"
            + (f"- You currently have **{open_count}** open trade offer(s)." if is_auth else "- Sign in to post or accept offers.")
        )
        cards.append({
            "title": "Open Trading Market",
            "subtitle": "Atomic Escrow V1 · Obsidian & Gold UI",
            "badge": "Escrow V1",
            "href": "/trading_market",
            "cta": "Go to Market",
        })
        suggestions = ["My tier & XP progress", "Show my analytics", "Recommend music for me"]

    elif intent == "governance":
        response_text = (
            "🏛️ **MusicChain Council & Penta Nexus 5×5:**\n"
            "- Evaluate platform ideas across **25 Penta Nexus fields (75 I³ slots)** backed by **I³ ObjectXMotor** and **Guardian Idea Integrity**."
        )
        cards.append({
            "title": "On-Chain Governance Cockpit",
            "subtitle": "Council V0.2 · Penta Nexus 5×5 · ObjectXMotor",
            "badge": "Governance",
            "href": "/onchain/governance",
            "cta": "Open Governance",
        })
        suggestions = ["Check my legacy uploads", "My tier & XP progress", "Coach my tracks"]

    elif intent == "playlists":
        response_text = "🎶 Build and organize curated listening sets in **Playlists**, or generate a harmonic BPM ramp in **DJ-I3LACKOUT Theater**."
        cards.append({"title": "Playlists Studio", "subtitle": "Obsidian & Gold playlist manager", "badge": "Playlists", "href": "/playlists", "cta": "Open Playlists"})
        cards.append({"title": "DJ-I3LACKOUT Theater", "subtitle": "Harmonic BPM set builder", "badge": "AI-DJ", "href": "/ki-musicchain-district/theater", "cta": "Open Theater"})
        suggestions = ["Curate a DJ set", "Recommend music for me"]

    elif intent == "rings":
        response_text = (
            "🌐 **KI MusicChain District Rings:**\n"
            "- **Outer Ring:** Public KAI onboarding & platform guide.\n"
            "- **Member Ring:** Context-aware KAI Copilot, Track Coach & live telemetry.\n"
            "- **Hall of Fame Theater & Studios:** DJ-I3LACKOUT, I3 Audio, I3 Canvas & I3 Motion."
        )
        cards.append({"title": "KI District Home", "subtitle": "Explore all rings & studios", "badge": "KI District", "href": "/ki-musicchain-district/district-home/", "cta": "Open District"})
        suggestions = ["Coach my tracks", "Curate a DJ set", "Check my legacy uploads"]

    else:
        greeting = f"Welcome back, **{user_ctx['username']}** ({user_ctx['tier']} tier)!" if is_auth else "Welcome to **MusicChain iThree**!"
        response_text = (
            f"🤖 {greeting} I'm **KAI**, your read-only platform copilot. I can inspect your legacy chain declarations, "
            "coach your track readiness (BPM, Canvas, Motion, Thermal), curate a harmonic DJ-I3LACKOUT set, or guide you through Membership, Trading, and Governance."
        )
        if is_auth:
            cards.append({"title": "Legacy Upload → Chain Studio", "subtitle": "Declare pre-chain uploads safely", "badge": "Chain", "href": "/chain/legacy-uploads", "cta": "Open Studio"})
            cards.append({"title": "DJ-I3LACKOUT Theater", "subtitle": "Harmonic AI-DJ sets & reels", "badge": "AI-DJ", "href": "/ki-musicchain-district/theater", "cta": "Enter Theater"})
        else:
            cards.append({"title": "Explore MusicChain", "subtitle": "Stream, discover & earn", "badge": "Start", "href": "/musicchain/", "cta": "Explore"})
        suggestions = ["Check my legacy uploads", "Coach my tracks", "Recommend music for me", "Curate a DJ set"]

    final_text, provider_name, fallback_reason = _optional_external_llm_polish(
        response_text,
        user_message=clean_msg,
        intent=intent,
        context_summary=user_ctx,
    )

    return {
        "response": final_text,
        "intent": intent,
        "provider": provider_name,
        "fallback_reason": fallback_reason,
        "ring": ring,
        "read_only": True,
        "cards": cards,
        "suggestions": suggestions,
        "context_summary": user_ctx,
    }
