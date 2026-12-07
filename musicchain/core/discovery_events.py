"""
MCIP-0009 Successful discovery projector.

Pure evaluation is deterministic and DB-free. Persistence helpers import ORM lazily.

Event → Meaning → Memory:
  listen triad / save / follow  →  evaluate_*  →  successful_discovery row
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence
from uuid import uuid4

logger = logging.getLogger(__name__)

EVENT_TYPE = "successful_discovery"
MCIP = "0009"

DEEP_LISTEN_SECONDS = 180.0
CONTACT_MIN_SECONDS = 60.0
FOLLOWUP_DAYS = 14
REFERRAL_WINDOW_DAYS = 30
HIDDEN_GEM_PLAY_THRESHOLD = 10_000
BEFORE_1K_PLAY_THRESHOLD = 1_000

TRIGGER_DEEP_LISTEN = "deep_listen"
TRIGGER_SAVE = "save"
TRIGGER_FOLLOW = "follow"
TRIGGER_RETURN_LISTEN = "return_listen"
VALID_TRIGGERS = frozenset(
    {TRIGGER_DEEP_LISTEN, TRIGGER_SAVE, TRIGGER_FOLLOW, TRIGGER_RETURN_LISTEN}
)


@dataclass(frozen=True)
class DiscoveryDecision:
    """Whether to emit a successful_discovery row."""

    emit: bool
    trigger: str = ""
    reason: str = ""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def is_self_listen(listener_id: int, creator_id: int) -> bool:
    return int(listener_id) == int(creator_id)


def evaluate_listen_discovery(
    *,
    listener_id: int,
    creator_id: int,
    seconds: float,
    already_discovered: bool,
    had_prior_contact: bool,
    invalid: bool = False,
) -> DiscoveryDecision:
    """Decide emit on a listen commit (MCIP-0009)."""
    if invalid:
        return DiscoveryDecision(False, reason="invalid_session")
    if is_self_listen(listener_id, creator_id):
        return DiscoveryDecision(False, reason="self_listen")
    if already_discovered:
        return DiscoveryDecision(False, reason="already_discovered")

    sec = float(seconds or 0.0)
    if sec >= DEEP_LISTEN_SECONDS:
        trigger = TRIGGER_RETURN_LISTEN if had_prior_contact else TRIGGER_DEEP_LISTEN
        return DiscoveryDecision(True, trigger=trigger, reason="deep_listen_threshold")
    if sec < CONTACT_MIN_SECONDS:
        return DiscoveryDecision(False, reason="below_contact_minimum")
    return DiscoveryDecision(False, reason="contact_only_await_followup")


def evaluate_followup_discovery(
    *,
    listener_id: int,
    creator_id: int,
    trigger: str,
    already_discovered: bool,
    had_prior_contact: bool,
    contact_within_followup_window: bool,
    invalid: bool = False,
) -> DiscoveryDecision:
    """Decide emit on save / follow after a ≥60s first contact."""
    if invalid:
        return DiscoveryDecision(False, reason="invalid_session")
    if is_self_listen(listener_id, creator_id):
        return DiscoveryDecision(False, reason="self_listen")
    if already_discovered:
        return DiscoveryDecision(False, reason="already_discovered")
    if trigger not in (TRIGGER_SAVE, TRIGGER_FOLLOW):
        return DiscoveryDecision(False, reason="invalid_followup_trigger")
    if not had_prior_contact or not contact_within_followup_window:
        return DiscoveryDecision(False, reason="no_qualifying_contact")
    return DiscoveryDecision(True, trigger=trigger, reason="qualifying_followup")


def build_successful_discovery_payload(
    *,
    listener_id: int,
    creator_id: int,
    track_id: int,
    trigger: str,
    listen_seconds: float,
    artist_play_count_at_event: int,
    triad_event_id: Optional[str] = None,
    trust_score_snapshot: float = 0.0,
    created_at: Optional[datetime] = None,
    event_id: Optional[str] = None,
) -> Dict[str, Any]:
    if trigger not in VALID_TRIGGERS:
        raise ValueError(f"invalid trigger: {trigger}")
    ts = created_at or utcnow()
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return {
        "event_type": EVENT_TYPE,
        "event_id": event_id or str(uuid4()),
        "listener_id": int(listener_id),
        "creator_id": int(creator_id),
        "track_id": int(track_id),
        "trigger": trigger,
        "listen_seconds": round(float(listen_seconds or 0.0), 6),
        "artist_play_count_at_event": int(artist_play_count_at_event or 0),
        "triad_event_id": triad_event_id,
        "trust_score_snapshot": round(float(trust_score_snapshot or 0.0), 4),
        "created_at": ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mcip": MCIP,
    }


def bucket_discoveries_by_day(
    timestamps: Iterable[Any],
    *,
    days: int = 14,
    today: Optional[datetime] = None,
) -> Dict[str, Any]:
    """North Star rollup: successful discoveries per calendar day (UTC).

    ``timestamps`` may be datetimes or ISO strings. Days outside the window
    are ignored. Missing days are zeroes so a chart can render a flat line.
    """
    window = max(1, int(days))
    anchor = today or utcnow()
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=timezone.utc)
    end_date = anchor.astimezone(timezone.utc).date()
    start_date = end_date - timedelta(days=window - 1)
    counts: Dict[Any, int] = {}
    cursor = start_date
    while cursor <= end_date:
        counts[cursor] = 0
        cursor += timedelta(days=1)

    for raw in timestamps:
        if isinstance(raw, datetime):
            ts = raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
        elif isinstance(raw, str):
            try:
                ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                continue
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
        else:
            continue
        day = ts.astimezone(timezone.utc).date()
        if day in counts:
            counts[day] += 1

    series = [
        {"date": day.isoformat(), "count": counts[day]}
        for day in sorted(counts)
    ]
    return {
        "today": counts.get(end_date, 0),
        "window_days": window,
        "window_total": sum(counts.values()),
        "series": series,
    }


def load_discovery_daily_rollup(session, *, days: int = 14) -> Dict[str, Any]:
    """Query ``successful_discovery`` and bucket by UTC day. Empty on any miss."""
    empty = bucket_discoveries_by_day([], days=days)
    try:
        from musicchain.models.discovery_store import SuccessfulDiscoveryRow

        anchor = utcnow()
        start = (anchor - timedelta(days=max(1, int(days)))).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        rows = (
            session.query(SuccessfulDiscoveryRow.created_at)
            .filter(SuccessfulDiscoveryRow.created_at >= start)
            .all()
        )
        stamps = [row[0] for row in rows if row and row[0] is not None]
        return bucket_discoveries_by_day(stamps, days=days, today=anchor)
    except Exception as exc:
        logger.debug("discovery daily rollup skipped: %s", exc)
        return empty


def count_successful_discoveries_in_window(
    events: Sequence[Mapping[str, Any]],
    *,
    start: datetime,
    end: datetime,
) -> int:
    """North Star: count(successful_discovery where created_at in T)."""
    n = 0
    for row in events:
        raw = row.get("created_at")
        if isinstance(raw, datetime):
            ts = raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
        elif isinstance(raw, str):
            ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        else:
            continue
        if start <= ts < end:
            n += 1
    return n


def derive_profile_discovery_stats(
    events: Iterable[Mapping[str, Any]],
    *,
    hidden_gem_threshold: int = HIDDEN_GEM_PLAY_THRESHOLD,
    before_1k_threshold: int = BEFORE_1K_PLAY_THRESHOLD,
) -> Dict[str, Any]:
    rows = list(events)
    hidden = 0
    before_1k = 0
    followup_triggers = 0
    for row in rows:
        plays = int(row.get("artist_play_count_at_event") or 0)
        if plays < hidden_gem_threshold:
            hidden += 1
        if plays < before_1k_threshold:
            before_1k += 1
        if str(row.get("trigger") or "") in (TRIGGER_SAVE, TRIGGER_FOLLOW, TRIGGER_RETURN_LISTEN):
            followup_triggers += 1
    total = len(rows)
    accuracy = round(followup_triggers / total, 4) if total else 0.0
    return {
        "successful_discoveries": total,
        "hidden_gems_found": hidden,
        "artists_found_before_1k": before_1k,
        "discovery_accuracy": accuracy,
        "legendary_finds": 0,
    }


def referral_qualifies(
    *,
    signup_at: Optional[datetime],
    discovery_at: datetime,
    window_days: int = REFERRAL_WINDOW_DAYS,
) -> bool:
    if signup_at is None:
        return False
    a = signup_at if signup_at.tzinfo else signup_at.replace(tzinfo=timezone.utc)
    b = discovery_at if discovery_at.tzinfo else discovery_at.replace(tzinfo=timezone.utc)
    return timedelta(0) <= (b - a) <= timedelta(days=int(window_days))


def first_discovery_referral_plan(
    *,
    discovery_count: int,
    signup_at: Optional[datetime],
    discovery_at: datetime,
    already_awarded: bool,
    inviter_id: Optional[int],
    invitee_id: int,
    window_days: int = REFERRAL_WINDOW_DAYS,
) -> str:
    """Growth Engine Phase 1: pay both sides once, on the invitee's first discovery.

    Returns ``award`` or a stable skip reason. Pure — no database access.
    """
    if already_awarded:
        return "already_awarded"
    if inviter_id is None:
        return "no_inviter"
    if int(inviter_id) == int(invitee_id):
        return "self_invite"
    if int(discovery_count) != 1:
        return "not_first_discovery"
    if not referral_qualifies(
        signup_at=signup_at,
        discovery_at=discovery_at,
        window_days=window_days,
    ):
        return "outside_window"
    return "award"


def _existing_discovery(session, listener_id: int, creator_id: int):
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow

    return (
        session.query(SuccessfulDiscoveryRow)
        .filter_by(listener_id=int(listener_id), creator_id=int(creator_id))
        .first()
    )


def _artist_play_count(session, creator_id: int) -> int:
    try:
        from blockchain_models import Track
        from sqlalchemy import func

        total = (
            session.query(func.coalesce(func.sum(Track.listenings), 0))
            .filter(Track.user_id == int(creator_id))
            .scalar()
        )
        return int(total or 0)
    except Exception as exc:
        logger.debug("artist play count skipped: %s", exc)
        return 0


def _trust_snapshot(session, listener_id: int) -> float:
    try:
        from blockchain_models import UserTrustLedgerBlock

        row = (
            session.query(UserTrustLedgerBlock)
            .filter_by(user_id=int(listener_id))
            .order_by(UserTrustLedgerBlock.block_index.desc())
            .first()
        )
        if row is None:
            return 0.0
        return float(row.trust_score or 0.0)
    except Exception as exc:
        logger.debug("trust snapshot skipped: %s", exc)
        return 0.0


def _contact_listen(
    session,
    listener_id: int,
    creator_id: int,
    *,
    now: datetime,
    exclude_event_id: Optional[str] = None,
) -> Optional[Any]:
    """Most recent ≥60s listen triad for this pair (contact evidence)."""
    try:
        from musicchain.models.triad_soul_store import ListenTriadEventRow

        q = (
            session.query(ListenTriadEventRow)
            .filter(
                ListenTriadEventRow.listener_id == int(listener_id),
                ListenTriadEventRow.creator_id == int(creator_id),
                ListenTriadEventRow.seconds >= CONTACT_MIN_SECONDS,
            )
        )
        if exclude_event_id:
            q = q.filter(ListenTriadEventRow.event_id != str(exclude_event_id))
        rows: List[Any] = q.order_by(ListenTriadEventRow.committed_at.desc()).limit(8).all()
        cutoff = now - timedelta(days=FOLLOWUP_DAYS)
        for row in rows:
            committed = row.committed_at
            if committed is None:
                continue
            if committed.tzinfo is None:
                committed = committed.replace(tzinfo=timezone.utc)
            if committed >= cutoff:
                return row
        return None
    except Exception as exc:
        logger.debug("contact listen lookup skipped: %s", exc)
        return None


def _persist_payload(session, payload: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow
    from sqlalchemy.exc import IntegrityError

    created_at = datetime.fromisoformat(str(payload["created_at"]).replace("Z", "+00:00"))
    row = SuccessfulDiscoveryRow(
        event_id=str(payload["event_id"]),
        listener_id=int(payload["listener_id"]),
        creator_id=int(payload["creator_id"]),
        track_id=int(payload["track_id"]),
        trigger=str(payload["trigger"]),
        listen_seconds=float(payload["listen_seconds"]),
        artist_play_count_at_event=int(payload["artist_play_count_at_event"]),
        triad_event_id=payload.get("triad_event_id"),
        trust_score_snapshot=float(payload.get("trust_score_snapshot") or 0.0),
        payload=dict(payload),
        created_at=created_at,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
        return dict(payload)
    except IntegrityError:
        logger.debug(
            "successful_discovery duplicate (%s, %s)",
            payload.get("listener_id"),
            payload.get("creator_id"),
        )
        return None


def consider_listen_discovery(
    session,
    *,
    listener_id: int,
    creator_id: int,
    track_id: int,
    seconds: float,
    triad_event_id: Optional[str] = None,
    committed_at: Optional[datetime] = None,
    invalid: bool = False,
) -> Optional[Dict[str, Any]]:
    """Project a listen triad commit into successful_discovery when MCIP-0009 matches."""
    try:
        now = committed_at or utcnow()
        existing = _existing_discovery(session, listener_id, creator_id)
        contact = _contact_listen(
            session,
            listener_id,
            creator_id,
            now=now,
            exclude_event_id=triad_event_id,
        )
        decision = evaluate_listen_discovery(
            listener_id=listener_id,
            creator_id=creator_id,
            seconds=seconds,
            already_discovered=existing is not None,
            had_prior_contact=contact is not None,
            invalid=invalid,
        )
        if not decision.emit:
            return None
        payload = build_successful_discovery_payload(
            listener_id=listener_id,
            creator_id=creator_id,
            track_id=track_id,
            trigger=decision.trigger,
            listen_seconds=seconds,
            artist_play_count_at_event=_artist_play_count(session, creator_id),
            triad_event_id=triad_event_id,
            trust_score_snapshot=_trust_snapshot(session, listener_id),
            created_at=now,
        )
        persisted = _persist_payload(session, payload)
        if persisted:
            _maybe_qualified_referral(session, persisted)
        return persisted
    except Exception as exc:
        logger.debug("consider_listen_discovery skipped: %s", exc)
        return None


def consider_followup_discovery(
    session,
    *,
    listener_id: int,
    creator_id: int,
    track_id: int,
    trigger: str,
    invalid: bool = False,
) -> Optional[Dict[str, Any]]:
    """Project save/follow into successful_discovery when contact exists."""
    try:
        now = utcnow()
        existing = _existing_discovery(session, listener_id, creator_id)
        contact = _contact_listen(session, listener_id, creator_id, now=now)
        decision = evaluate_followup_discovery(
            listener_id=listener_id,
            creator_id=creator_id,
            trigger=trigger,
            already_discovered=existing is not None,
            had_prior_contact=contact is not None,
            contact_within_followup_window=contact is not None,
            invalid=invalid,
        )
        if not decision.emit:
            return None
        listen_seconds = float(getattr(contact, "seconds", 0.0) or 0.0)
        triad_id = str(getattr(contact, "event_id", "") or "") or None
        resolved_track_id = int(getattr(contact, "track_id", track_id) or track_id)
        if resolved_track_id <= 0:
            return None
        payload = build_successful_discovery_payload(
            listener_id=listener_id,
            creator_id=creator_id,
            track_id=resolved_track_id,
            trigger=decision.trigger,
            listen_seconds=listen_seconds,
            artist_play_count_at_event=_artist_play_count(session, creator_id),
            triad_event_id=triad_id,
            trust_score_snapshot=_trust_snapshot(session, listener_id),
            created_at=now,
        )
        persisted = _persist_payload(session, payload)
        if persisted:
            _maybe_qualified_referral(session, persisted)
        return persisted
    except Exception as exc:
        logger.debug("consider_followup_discovery skipped: %s", exc)
        return None


def _maybe_qualified_referral(session, payload: Mapping[str, Any]) -> None:
    """Best-effort Phase 1 payout. Discovery persistence must survive a reward miss."""
    try:
        from musicchain.network.qualified_referral import award_qualified_referral

        award_qualified_referral(session, payload)
    except Exception as exc:
        logger.debug("qualified referral skipped: %s", exc)


def load_listener_discovery_events(session, listener_id: int) -> List[Dict[str, Any]]:
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow

    rows = (
        session.query(SuccessfulDiscoveryRow)
        .filter_by(listener_id=int(listener_id))
        .order_by(SuccessfulDiscoveryRow.created_at.desc())
        .all()
    )
    return [row.to_dict() for row in rows]


def profile_discovery_stats(session, listener_id: int) -> Dict[str, Any]:
    return derive_profile_discovery_stats(load_listener_discovery_events(session, listener_id))
