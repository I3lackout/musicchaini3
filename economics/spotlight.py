"""Spotlight placement.

The feed strip holds ``MAX_ACTIVE_SPOTS`` floor slots. Creators who buy the
track-spotlight product choose the track that takes the next slot: when both
slots are busy their pick is queued to start the moment a paid slot frees.
Auto spots are scored fillers from the I3 Audio reading (BPM, energy, mood)
and only take a genuinely free slot; a paid choice supersedes them.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote_plus

from extensions import db

from .models import TrackSpotlight, utcnow

TARGET_BPM = 128
AUTO_HOURS = 72
AUTO_SCORE_FLOOR = 72.0
MAX_ACTIVE_SPOTS = 2
PAID_SOURCE = "paid"
AUTO_SOURCE = "auto"

MOOD_WEIGHTS = {
    "Hype / Club": 1.0,
    "Drive / Peak Time": 0.95,
    "Energetic Groove": 0.9,
    "Bright / Uplifting": 0.75,
    "Melodic Flow": 0.7,
    "Chill / Deep": 0.45,
    "Dark / Atmospheric": 0.4,
}


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def ensure_spotlight_table(session=None) -> None:
    session = session or db.session
    TrackSpotlight.__table__.create(bind=session.get_bind(), checkfirst=True)


def _active_rows(session, now: datetime, source: str | None = None):
    query = session.query(TrackSpotlight).filter(
        TrackSpotlight.starts_at <= now,
        TrackSpotlight.ends_at > now,
    )
    if source is not None:
        query = query.filter(TrackSpotlight.source == source)
    return query.all()


def _future_paid_rows(session, now: datetime):
    return (
        session.query(TrackSpotlight)
        .filter(TrackSpotlight.source == PAID_SOURCE, TrackSpotlight.ends_at > now)
        .all()
    )


def _earliest_paid_start(paid_rows, now: datetime, duration: timedelta) -> datetime:
    """Earliest ``t >= now`` where a paid window of ``duration`` keeps occupancy under MAX_ACTIVE_SPOTS."""
    candidates = {now}
    for row in paid_rows:
        s, e = _as_utc(row.starts_at), _as_utc(row.ends_at)
        if s and s > now:
            candidates.add(s)
        if e and e > now:
            candidates.add(e)
    for t in sorted(candidates):
        events = []
        for row in paid_rows:
            s, e = _as_utc(row.starts_at), _as_utc(row.ends_at)
            if s is None or e is None or e <= t or s >= t + duration:
                continue
            events.append((max(s, t), 1))
            events.append((min(e, t + duration), -1))
        running = peak = 0
        for _, delta in sorted(events):
            running += delta
            peak = max(peak, running)
        if peak < MAX_ACTIVE_SPOTS:
            return t
    ends = [_as_utc(row.ends_at) or now for row in paid_rows]
    return max(ends) if ends else now


def _preempt_auto_rows(session, now: datetime, needed: int) -> int:
    """Free floor slots by ending the latest-running active auto fillers."""
    autos = sorted(
        _active_rows(session, now, source=AUTO_SOURCE),
        key=lambda row: _as_utc(row.ends_at) or now,
        reverse=True,
    )
    ended = 0
    for row in autos:
        if ended >= needed:
            break
        row.ends_at = now
        ended += 1
    if ended:
        session.commit()
    return ended


def _find_track_reel(track_id: int) -> str | None:
    """Return the track's 9:16 highlight reel from the Studio Vault, if cut."""
    for seconds in (15, 30, 60):
        name = f"track_{track_id}_reel_9x16_{seconds}s.mp4"
        if os.path.isfile(os.path.join("static", "vault", name)):
            return f"/static/vault/{name}"
    return None


def score_track(track) -> dict[str, Any]:
    """Score how close a track sits to the dance-floor window used by the district."""
    bpm = getattr(track, "bpm", None)
    energy = getattr(track, "energy", None)
    mood = (getattr(track, "mood_tag", None) or "").strip()
    if not bpm or energy is None or not mood:
        return {
            "eligible": False,
            "score": 0.0,
            "reason": "Waiting for BPM, energy, and mood.",
            "bpm_score": 0.0,
            "energy_score": 0.0,
            "mood_score": 0.0,
        }

    bpm_distance = abs(int(bpm) - TARGET_BPM)
    bpm_score = max(0.0, 1.0 - (bpm_distance / 36.0))
    level = int(energy)
    if 62 <= level <= 88:
        energy_score = 1.0
    elif 48 <= level < 62 or 88 < level <= 94:
        energy_score = 0.72
    else:
        energy_score = 0.3
    mood_score = MOOD_WEIGHTS.get(mood, 0.3)
    score = round(100 * (0.45 * bpm_score + 0.35 * energy_score + 0.20 * mood_score), 1)
    eligible = score >= AUTO_SCORE_FLOOR and bpm_score >= 0.55 and energy_score >= 0.7
    if eligible:
        reason = f"{int(bpm)} BPM, {level}% energy, {mood}"
    elif bpm_score < 0.55:
        reason = f"{int(bpm)} BPM sits outside the {TARGET_BPM} dance grid"
    elif energy_score < 0.7:
        reason = f"{level}% energy is outside the spotlight window"
    else:
        reason = f"Score {score} is under the spotlight floor"
    return {
        "eligible": eligible,
        "score": score,
        "reason": reason,
        "bpm_score": round(bpm_score, 3),
        "energy_score": round(energy_score, 3),
        "mood_score": round(mood_score, 3),
    }


def consider_auto_spotlight(track, *, session=None, now: datetime | None = None) -> dict[str, Any]:
    """Fill a free floor slot when the reading clears the floor."""
    session = session or db.session
    now = now or utcnow()
    reading = score_track(track)
    if not reading["eligible"]:
        reading["placed"] = False
        return reading

    ensure_spotlight_table(session)
    track_id = int(track.id)
    user_id = int(getattr(track, "user_id", 0) or 0)
    current = (
        session.query(TrackSpotlight)
        .filter_by(track_id=track_id, source=AUTO_SOURCE)
        .order_by(TrackSpotlight.id.desc())
        .first()
    )
    if current is not None and _as_utc(current.ends_at) and _as_utc(current.ends_at) > now:
        current.score = reading["score"]
        current.reason = reading["reason"]
        session.commit()
        reading["placed"] = True
        reading["spotlight_id"] = current.id
        return reading

    active = _active_rows(session, now)
    if len(active) >= MAX_ACTIVE_SPOTS:
        reading["placed"] = False
        reading["reason"] = "Both spotlight slots are taken — a free slot or a paid pick comes first."
        return reading

    row = TrackSpotlight(
        track_id=track_id,
        user_id=user_id,
        source=AUTO_SOURCE,
        score=reading["score"],
        reason=reading["reason"],
        starts_at=now,
        ends_at=now + timedelta(hours=AUTO_HOURS),
    )
    session.add(row)
    session.commit()
    reading["placed"] = True
    reading["spotlight_id"] = row.id
    return reading


def _track_or_error(track_id: int, session):
    from blockchain_models import Track
    from .service import EconomicsError

    track = session.query(Track).filter_by(id=int(track_id)).first()
    if track is None:
        raise EconomicsError("That track was not found.", code="spotlight_track_not_found", status=404)
    return track


def require_spotlight_track(product, user, track_id, session):
    """Paid spotlight orders must name a track the buyer uploaded."""
    from .service import EconomicsError

    payload = product.fulfillment_json or {}
    if int(payload.get("spotlight_credits") or 0) <= 0:
        return None
    if track_id in (None, "", 0, "0"):
        raise EconomicsError(
            "Choose the track this spotlight is for.",
            code="spotlight_track_required",
            status=400,
        )
    try:
        track_id = int(track_id)
    except (TypeError, ValueError):
        raise EconomicsError("track_id must be an integer", code="spotlight_track_required", status=400)
    track = _track_or_error(track_id, session)
    owner_id = int(getattr(user, "id", 0) or 0)
    if int(getattr(track, "user_id", 0) or 0) != owner_id:
        raise EconomicsError(
            "You can spotlight a track you uploaded.",
            code="spotlight_not_owner",
            status=403,
        )
    return track


def activate_paid_spotlight(order, product, session, *, now: datetime | None = None) -> dict[str, Any]:
    """Turn a fulfilled track-spotlight order into a visible paid spot."""
    from .fulfillment import FulfillmentError

    payload = product.fulfillment_json or {}
    credits = int(payload.get("spotlight_credits") or 0) * int(order.quantity or 1)
    if credits <= 0:
        return {}

    snapshot = order.pricing_snapshot or {}
    track_id = snapshot.get("track_id")
    if not track_id:
        raise FulfillmentError("Track Spotlight order has no track_id")

    ensure_spotlight_table(session)
    now = now or utcnow()
    days = int(payload.get("duration_days") or 7) * int(order.quantity or 1)
    track = _track_or_error(int(track_id), session)
    if int(track.user_id) != int(order.user_id):
        raise FulfillmentError("Spotlight track does not belong to the buyer")

    reading = score_track(track)
    current = (
        session.query(TrackSpotlight)
        .filter_by(track_id=track.id, source=PAID_SOURCE)
        .order_by(TrackSpotlight.id.desc())
        .first()
    )
    if current is not None and _as_utc(current.ends_at) and _as_utc(current.ends_at) > now:
        base = _as_utc(current.ends_at)
        current.ends_at = base + timedelta(days=days)
        current.score = max(float(current.score or 0), float(reading["score"] or 0), 100.0)
        current.reason = f"Paid spotlight · {days} days"
        current.order_id = order.id
        row = current
    else:
        window = timedelta(days=days)
        paid_rows = _future_paid_rows(session, now)
        start = _earliest_paid_start(paid_rows, now, window)
        if start == now:
            busy = len(_active_rows(session, now))
            if busy >= MAX_ACTIVE_SPOTS:
                _preempt_auto_rows(session, now, busy - MAX_ACTIVE_SPOTS + 1)
            superseded = (
                session.query(TrackSpotlight)
                .filter_by(track_id=track.id, source=AUTO_SOURCE)
                .filter(TrackSpotlight.ends_at > now)
                .all()
            )
            for auto_row in superseded:
                auto_row.ends_at = now
            session.commit()
        row = TrackSpotlight(
            track_id=track.id,
            user_id=int(order.user_id),
            source=PAID_SOURCE,
            score=max(float(reading["score"] or 0), 100.0),
            reason=f"Paid spotlight · {days} days",
            order_id=order.id,
            starts_at=start,
            ends_at=start + window,
        )
        session.add(row)
        session.flush()

    queued = _as_utc(row.starts_at) and _as_utc(row.starts_at) > now
    return {
        "spotlight_id": row.id,
        "track_id": track.id,
        "title": getattr(track, "title", None),
        "days": days,
        "queued": bool(queued),
        "starts_at": row.starts_at.isoformat() if row.starts_at else None,
        "ends_at": row.ends_at.isoformat() if row.ends_at else None,
        "score": reading["score"],
    }


def list_public_spotlights(*, limit: int = MAX_ACTIVE_SPOTS, session=None) -> list[dict[str, Any]]:
    """Cards for the floor slots: active spots, paid first, then the highest algorithm score."""
    session = session or db.session
    try:
        ensure_spotlight_table(session)
        now = utcnow()
        rows = _active_rows(session, now)
    except Exception:
        return []

    from blockchain_models import Track

    ranked = sorted(
        rows,
        key=lambda row: (0 if row.source == PAID_SOURCE else 1, -(float(row.score or 0))),
    )
    cards = []
    for row in ranked:
        if len(cards) >= limit:
            break
        track = session.query(Track).filter_by(id=row.track_id).first()
        if track is None or getattr(track, "is_deleted", False):
            continue
        title = getattr(track, "title", None) or "Untitled"
        playtime = getattr(track, "playtime", 0) or 0
        likes = getattr(track, "like_count", 0) or 0
        boosts = getattr(track, "boost_count", 0) or 0
        comments = getattr(track, "comment_count", 0) or 0
        downloads = getattr(track, "downloads_count", 0) or 0
        follows = getattr(track, "track_followers_count", 0) or 0
        raw_mccc = getattr(track, "mccc", None)
        if raw_mccc is None:
            raw_mccc = getattr(track, "stored_mccc", None)
        cards.append({
            "id": track.id,
            "title": title,
            "artistname": getattr(track, "artistname", None) or "Unknown",
            "genre": getattr(track, "genre", None) or "",
            "bpm": getattr(track, "bpm", None),
            "energy": getattr(track, "energy", None),
            "mood_tag": getattr(track, "mood_tag", None) or "",
            "track_image_filename": getattr(track, "track_image_filename", None),
            "encoded_title": quote_plus(title),
            "video_clip_url": _find_track_reel(track.id),
            "source": row.source,
            "score": row.score,
            "reason": row.reason,
            "ends_at": row.ends_at,
            "uploaded_at": getattr(track, "uploaded_at", None),
            "playtime": playtime,
            "like_count": likes,
            "boost_count": boosts,
            "comment_count": comments,
            "downloads_count": downloads,
            "track_followers_count": follows,
            "mccc": raw_mccc,
        })
    try:
        from routes.helpers.track_intelligence import attach_track_intelligence_to_items

        attach_track_intelligence_to_items(session, cards)
    except Exception:
        pass
    return cards


def next_queued_spotlight(*, session=None) -> dict[str, Any] | None:
    """The creator-chosen pick waiting for the next free paid slot."""
    session = session or db.session
    try:
        ensure_spotlight_table(session)
        now = utcnow()
        row = (
            session.query(TrackSpotlight)
            .filter(
                TrackSpotlight.source == PAID_SOURCE,
                TrackSpotlight.starts_at > now,
                TrackSpotlight.ends_at > now,
            )
            .order_by(TrackSpotlight.starts_at.asc())
            .first()
        )
    except Exception:
        return None
    if row is None:
        return None

    from blockchain_models import Track

    track = session.query(Track).filter_by(id=row.track_id).first()
    if track is None or getattr(track, "is_deleted", False):
        return None
    return {
        "id": track.id,
        "title": getattr(track, "title", None) or "Untitled",
        "artistname": getattr(track, "artistname", None) or "Unknown",
        "encoded_title": quote_plus(getattr(track, "title", None) or "Untitled"),
        "starts_at": row.starts_at,
        "ends_at": row.ends_at,
    }
