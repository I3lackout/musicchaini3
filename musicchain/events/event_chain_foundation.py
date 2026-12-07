"""EventChain Foundation: Genesis Waves, GC-0001..GC-0331 Badges, Audit Journal & Trading Events."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from typing import Optional

from sqlalchemy import UniqueConstraint, func, text

from datetime_utils import berlin_day_bounds_naive, to_berlin
from extensions import db
from musicchain.security.reward_guard import acquire_reward_idempotency_key

GENESIS_CREATOR_DAYS = 103
GENESIS_CONTRIBUTOR_OFFSET_DAYS = 3
GENESIS_ACTIVIST_OFFSET_DAYS = 6
CREATOR_GENESIS_MAX_BADGES = 331
COMMUNITY_GENESIS_CREATOR_THRESHOLD = 250
MAX_FEATURED_BADGES = 3
TRADING_EVENT_DAYS = 13
TRADING_EVENT_ROLLING_WINDOW_DAYS = 7
TRADING_EVENT_MAX_INCENTIVIZED_PER_WINDOW = 5


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _calendar_day(dt: datetime) -> date:
    return to_berlin(_to_naive_utc(dt)).date()


def _parse_anchor_env(var_name: str) -> Optional[datetime]:
    raw = os.getenv(var_name, "").strip()
    if not raw:
        return None
    try:
        if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
            parsed_date = date.fromisoformat(raw)
            start_utc, _ = berlin_day_bounds_naive(parsed_date)
            return start_utc
        parsed_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return _to_naive_utc(parsed_dt)
    except ValueError:
        return None


def _compute_wave_progress(
    wave_start: datetime,
    now: datetime,
    *,
    duration_days: Optional[int] = None,
) -> dict:
    """Compute +1/day calendar progression for a Genesis wave or Trading Event window."""
    delta_days = (_calendar_day(now) - _calendar_day(wave_start)).days
    if delta_days < 0:
        return {
            "elapsed_days": 0,
            "current_day": 0,
            "days_remaining": duration_days,
            "starts_in_days": -delta_days,
            "is_active": False,
            "is_completed": False,
        }
    if duration_days is not None:
        is_completed = delta_days >= duration_days
        return {
            "elapsed_days": min(delta_days, duration_days),
            "current_day": min(delta_days + 1, duration_days),
            "days_remaining": max(0, duration_days - delta_days),
            "starts_in_days": 0,
            "is_active": not is_completed,
            "is_completed": is_completed,
        }
    return {
        "elapsed_days": delta_days,
        "current_day": delta_days + 1,
        "days_remaining": None,
        "starts_in_days": 0,
        "is_active": True,
        "is_completed": False,
    }


def resolve_genesis_wave_start(session) -> datetime:
    """Resolve persistent Genesis Wave start timestamp from env, EventChain DB records, or Genesis block."""
    env_start = _parse_anchor_env("EVENTCHAIN_GENESIS_START_AT")
    if env_start is not None:
        return env_start

    candidates: list[datetime] = []
    for model, col in (
        (EventBadgeAward, EventBadgeAward.awarded_at),
        (EventBadgeAuditEntry, EventBadgeAuditEntry.created_at),
    ):
        try:
            ts = session.query(func.min(col)).scalar()
            if ts is not None:
                candidates.append(_to_naive_utc(ts))
        except Exception:
            pass
    if candidates:
        return min(candidates)

    try:
        from blockchain_models import BlockModel

        ts = session.query(func.min(BlockModel.timestamp)).filter(BlockModel.index == 0).scalar()
        if ts is not None:
            return _to_naive_utc(ts)
    except Exception:
        pass

    try:
        from i3_blockchain_pipeline import I3Block

        ts = session.query(func.min(I3Block.created_at)).scalar()
        if ts is not None:
            return _to_naive_utc(ts)
    except Exception:
        pass

    return _utcnow()


def resolve_trading_event_start(session) -> Optional[datetime]:
    """Resolve Trading Event start timestamp from env, participations, or the 3rd i3_main_block."""
    env_start = _parse_anchor_env("EVENTCHAIN_TRADING_EVENT_START_AT")
    if env_start is not None:
        return env_start

    candidates: list[datetime] = []
    try:
        ts = session.query(func.min(TradingEventParticipation.created_at)).scalar()
        if ts is not None:
            candidates.append(_to_naive_utc(ts))
    except Exception:
        pass

    try:
        row = session.execute(
            text("SELECT created_at FROM i3_main_block ORDER BY main_index ASC, id ASC LIMIT 1 OFFSET 2")
        ).first()
        if row and row[0] is not None:
            candidates.append(_to_naive_utc(row[0]))
    except Exception:
        pass

    return min(candidates) if candidates else None


def build_trading_event_window(
    *,
    gate_passed: bool,
    event_start: Optional[datetime] = None,
    now: Optional[datetime] = None,
) -> dict:
    """Return Trading Event Window config and accumulated day progress."""
    base = {
        "duration_days": TRADING_EVENT_DAYS,
        "rolling_window_days": TRADING_EVENT_ROLLING_WINDOW_DAYS,
        "max_incentivized_per_window": TRADING_EVENT_MAX_INCENTIVIZED_PER_WINDOW,
    }
    if not gate_passed:
        return {
            **base,
            "elapsed_days": 0,
            "current_day": 0,
            "days_remaining": TRADING_EVENT_DAYS,
            "starts_in_days": 0,
            "is_active": False,
            "is_completed": False,
            "starts_at": None,
            "ends_at": None,
        }
    start = _to_naive_utc(event_start) if event_start is not None else _utcnow()
    current_time = _to_naive_utc(now) if now is not None else _utcnow()
    progress = _compute_wave_progress(start, current_time, duration_days=TRADING_EVENT_DAYS)
    return {
        **base,
        **progress,
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(days=TRADING_EVENT_DAYS)).isoformat(),
    }


def build_genesis_wave_schedule(
    creator_start: Optional[datetime] = None,
    now: Optional[datetime] = None,
) -> dict:
    """Return the Genesis Wave schedule (Creator 103d, Contributor +3d, Activist +3d) with daily progress."""
    start = _to_naive_utc(creator_start) if creator_start is not None else _utcnow()
    current_time = _to_naive_utc(now) if now is not None else _utcnow()
    contributor_start = start + timedelta(days=GENESIS_CONTRIBUTOR_OFFSET_DAYS)
    activist_start = start + timedelta(days=GENESIS_ACTIVIST_OFFSET_DAYS)

    creator_progress = _compute_wave_progress(
        start,
        current_time,
        duration_days=GENESIS_CREATOR_DAYS,
    )
    contributor_progress = _compute_wave_progress(contributor_start, current_time)
    activist_progress = _compute_wave_progress(activist_start, current_time)

    return {
        "as_of": current_time.isoformat(),
        "creator_genesis": {
            "duration_days": GENESIS_CREATOR_DAYS,
            "max_badges": CREATOR_GENESIS_MAX_BADGES,
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(days=GENESIS_CREATOR_DAYS)).isoformat(),
            **creator_progress,
        },
        "contributor_genesis": {
            "offset_days": GENESIS_CONTRIBUTOR_OFFSET_DAYS,
            "starts_at": contributor_start.isoformat(),
            **contributor_progress,
        },
        "activist_genesis": {
            "offset_days": GENESIS_ACTIVIST_OFFSET_DAYS,
            "starts_at": activist_start.isoformat(),
            **activist_progress,
        },
        "collections": [
            "genesis_trinity_collection",
            "seed_a_node_genesis_edition",
        ],
    }


def gate_community_genesis_waves(schedule: dict, *, published_creator_count: int | None) -> dict:
    """Hold incomplete Contributor/Activist flows until community growth and actual launch.

    Crossing the creator threshold makes launch ready; it must not fabricate a start
    date or activate unfinished award flows. Creator Genesis and history stay intact.
    """
    count = max(0, int(published_creator_count)) if published_creator_count is not None else None
    threshold_met = count is not None and count >= COMMUNITY_GENESIS_CREATOR_THRESHOLD
    status = "ready_for_launch" if threshold_met else "upcoming"
    result = dict(schedule)
    result["community_launch"] = {
        "creator_threshold": COMMUNITY_GENESIS_CREATOR_THRESHOLD,
        "published_creator_count": count,
        "creators_remaining": max(0, COMMUNITY_GENESIS_CREATOR_THRESHOLD - count) if count is not None else None,
        "threshold_met": threshold_met,
        "status": status,
        "counting_rule": "Distinct non-deleted accounts with at least one non-deleted published track.",
    }
    for key in ("contributor_genesis", "activist_genesis"):
        result[key] = {
            **schedule[key],
            "offset_days": None,
            "starts_at": None,
            "ends_at": None,
            "elapsed_days": 0,
            "current_day": 0,
            "days_remaining": None,
            "starts_in_days": None,
            "is_active": False,
            "is_completed": False,
            "launch_status": status,
            "launch_requires": "community_threshold_and_event_activation",
        }
    return result


class EventBadgeAward(db.Model):
    """Immutable, permanently numbered EventChain badge award (e.g. GC-0001..GC-0331)."""

    __tablename__ = "event_badge_awards"
    __table_args__ = (
        UniqueConstraint("badge_code", name="uq_event_badge_code"),
        UniqueConstraint("user_id", "collection_slug", name="uq_event_badge_user_collection"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    collection_slug = db.Column(db.String(64), nullable=False, index=True)
    badge_code = db.Column(db.String(32), nullable=False)
    serial_number = db.Column(db.Integer, nullable=False)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    show_in_musicchain = db.Column(db.Boolean, nullable=False, default=True)
    show_in_stream = db.Column(db.Boolean, nullable=False, default=True)
    awarded_at = db.Column(db.DateTime, nullable=False, default=_utcnow)


class EventBadgeAuditEntry(db.Model):
    """Hash-linked append-only audit journal for badge issuance and trading events."""

    __tablename__ = "event_badge_audit_journal"

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(64), nullable=False, index=True)
    actor_user_id = db.Column(db.Integer, nullable=False, index=True)
    payload_json = db.Column(db.JSON, nullable=False, default=dict)
    prev_hash = db.Column(db.String(64), nullable=False)
    entry_hash = db.Column(db.String(64), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)


def _append_audit_entry(session, *, event_type: str, actor_user_id: int, payload: dict) -> EventBadgeAuditEntry:
    last = (
        session.query(EventBadgeAuditEntry)
        .order_by(EventBadgeAuditEntry.id.desc())
        .with_for_update()
        .first()
    )
    prev_hash = last.entry_hash if last else ("0" * 64)
    canonical = json.dumps(
        {
            "event_type": event_type,
            "actor_user_id": int(actor_user_id),
            "payload": payload,
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    entry_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    row = EventBadgeAuditEntry(
        event_type=event_type,
        actor_user_id=int(actor_user_id),
        payload_json=payload,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    session.add(row)
    session.flush()
    return row


def verify_audit_journal_chain(session) -> bool:
    """Verify hash-chain integrity across all EventBadgeAuditEntry rows."""
    rows = session.query(EventBadgeAuditEntry).order_by(EventBadgeAuditEntry.id.asc()).all()
    expected_prev = "0" * 64
    for row in rows:
        if row.prev_hash != expected_prev:
            return False
        canonical = json.dumps(
            {
                "event_type": row.event_type,
                "actor_user_id": int(row.actor_user_id),
                "payload": row.payload_json,
                "prev_hash": row.prev_hash,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        if hashlib.sha256(canonical.encode("utf-8")).hexdigest() != row.entry_hash:
            return False
        expected_prev = row.entry_hash
    return True


def issue_creator_genesis_badge(session, *, user_id: int) -> tuple[bool, dict]:
    """Atomically issue the next numbered Creator Genesis badge (GC-0001..GC-0331)."""
    existing = (
        session.query(EventBadgeAward)
        .filter_by(user_id=int(user_id), collection_slug="creator_genesis")
        .first()
    )
    if existing:
        return True, {"badge_code": existing.badge_code, "serial_number": existing.serial_number, "duplicate": True}

    from sqlalchemy import func

    max_serial = (
        session.query(func.max(EventBadgeAward.serial_number))
        .filter_by(collection_slug="creator_genesis")
        .with_for_update()
        .scalar()
    ) or 0
    if int(max_serial) >= CREATOR_GENESIS_MAX_BADGES:
        return False, {"error": "Creator Genesis badge cap (331) reached."}

    serial = int(max_serial) + 1
    badge_code = f"GC-{serial:04d}"
    award = EventBadgeAward(
        user_id=int(user_id),
        collection_slug="creator_genesis",
        badge_code=badge_code,
        serial_number=serial,
    )
    session.add(award)
    session.flush()
    _append_audit_entry(
        session,
        event_type="badge.issued",
        actor_user_id=int(user_id),
        payload={"collection": "creator_genesis", "badge_code": badge_code, "serial": serial},
    )
    return True, {"badge_code": badge_code, "serial_number": serial, "duplicate": False}


def set_featured_badges(
    session,
    *,
    user_id: int,
    badge_ids: list[int],
    show_in_musicchain: Optional[bool] = None,
    show_in_stream: Optional[bool] = None,
) -> tuple[bool, str]:
    """Set up to 3 featured badges and separate visibility flags for MusicChain & Stream."""
    unique_ids = list(dict.fromkeys(int(b) for b in badge_ids))
    if len(unique_ids) > MAX_FEATURED_BADGES:
        return False, f"At most {MAX_FEATURED_BADGES} featured badges are allowed."

    owned = session.query(EventBadgeAward).filter_by(user_id=int(user_id)).all()
    owned_ids = {int(b.id) for b in owned}
    if any(bid not in owned_ids for bid in unique_ids):
        return False, "Cannot feature badges not owned by user."

    for badge in owned:
        is_target = int(badge.id) in unique_ids
        badge.is_featured = is_target
        if is_target or not unique_ids:
            if show_in_musicchain is not None:
                badge.show_in_musicchain = bool(show_in_musicchain)
            if show_in_stream is not None:
                badge.show_in_stream = bool(show_in_stream)
    session.flush()
    return True, "Featured badges updated."


def check_trading_gate(
    *,
    completed_genesis_blocks: int,
    fuel_reserve: Decimal | float | str,
    gas_reserve: Decimal | float | str,
    treasury_audit_passed: bool,
) -> tuple[bool, list[str]]:
    """Enforce mandatory Trading-Gate preconditions (never bypassed)."""
    reasons: list[str] = []
    if int(completed_genesis_blocks) < 3:
        reasons.append("Requires at least 3 completed Economy Genesis blocks.")
    fuel_dec = Decimal(str(fuel_reserve))
    gas_dec = Decimal(str(gas_reserve))
    if not fuel_dec.is_finite() or fuel_dec <= 0:
        reasons.append("Requires sustainably positive FUEL reserves.")
    if not gas_dec.is_finite() or gas_dec <= 0:
        reasons.append("Requires sustainably positive GAS reserves.")
    if not treasury_audit_passed:
        reasons.append("Requires passed Treasury Audit.")
    return len(reasons) == 0, reasons


class TradingEventParticipation(db.Model):
    """Records incentivized trades within a 13-day Trading Event for 5-per-7d & wash-trade guards."""

    __tablename__ = "trading_event_participations"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String(64), nullable=False, index=True)
    trade_id = db.Column(db.String(64), nullable=False, index=True)
    user_a_id = db.Column(db.Integer, nullable=False, index=True)
    user_b_id = db.Column(db.Integer, nullable=False, index=True)
    mccc_reward = db.Column(db.String(32), nullable=False)
    fuel_reward = db.Column(db.String(32), nullable=False)
    gas_reward = db.Column(db.String(32), nullable=False)
    burn_mccc = db.Column(db.String(32), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow, index=True)


def record_incentivized_trade(
    session,
    *,
    event_id: str,
    trade_id: str,
    user_a_id: int,
    user_b_id: int,
    remaining_budget: dict[str, Decimal],
    per_side_reward: dict[str, Decimal],
    burn_mccc: Decimal,
    gate_ok: bool,
    event_started_at: Optional[datetime] = None,
) -> tuple[bool, dict]:
    """Validate and record a Trading Event payout for both partners with wash-trade, duration & 5/7d caps."""
    if not gate_ok:
        return False, {"error": "Trading-Gate preconditions are not satisfied."}
    if int(user_a_id) == int(user_b_id):
        return False, {"error": "Self-trading (wash trade) is not eligible."}
    now = _utcnow()
    if event_started_at is not None:
        if now < event_started_at or now > (event_started_at + timedelta(days=TRADING_EVENT_DAYS)):
            return False, {"error": f"Trading Event window ({TRADING_EVENT_DAYS} days) is not active."}

    claimed, _ = acquire_reward_idempotency_key(
        session,
        scope="trading_event",
        idempotency_key=f"{event_id}:{trade_id}",
        user_id=int(user_a_id),
        event_type="trading_event_payout",
    )
    if not claimed:
        return False, {"error": "Duplicate trade payout rejected."}

    # Rolling 7-day cap of max 5 incentivized trades per user (row-locked)
    window_start = now - timedelta(days=TRADING_EVENT_ROLLING_WINDOW_DAYS)
    for uid in (int(user_a_id), int(user_b_id)):
        rows = (
            session.query(TradingEventParticipation)
            .filter(
                TradingEventParticipation.event_id == event_id,
                TradingEventParticipation.created_at >= window_start,
                (TradingEventParticipation.user_a_id == uid) | (TradingEventParticipation.user_b_id == uid),
            )
            .with_for_update()
            .all()
        )
        if len(rows) >= TRADING_EVENT_MAX_INCENTIVIZED_PER_WINDOW:
            return False, {"error": f"User {uid} reached max {TRADING_EVENT_MAX_INCENTIVIZED_PER_WINDOW} incentivized trades in 7 days."}

    # Pair wash-trade check within same event in last 24h (row-locked)
    lo, hi = sorted([int(user_a_id), int(user_b_id)])
    pair_recent = (
        session.query(TradingEventParticipation)
        .filter(
            TradingEventParticipation.event_id == event_id,
            TradingEventParticipation.created_at >= (now - timedelta(hours=24)),
            ((TradingEventParticipation.user_a_id == lo) & (TradingEventParticipation.user_b_id == hi))
            | ((TradingEventParticipation.user_a_id == hi) & (TradingEventParticipation.user_b_id == lo)),
        )
        .with_for_update()
        .first()
    )
    if pair_recent is not None:
        return False, {"error": "Repeated pair trade within 24h flagged as wash-trade ineligible."}

    # Fixed event budget check (both sides receive per_side_reward) & atomic budget deduction
    total_mccc = per_side_reward.get("mccc", Decimal("0")) * 2
    total_fuel = per_side_reward.get("fuel", Decimal("0")) * 2
    total_gas = per_side_reward.get("gas", Decimal("0")) * 2
    if (
        remaining_budget.get("mccc", Decimal("0")) < total_mccc
        or remaining_budget.get("fuel", Decimal("0")) < total_fuel
        or remaining_budget.get("gas", Decimal("0")) < total_gas
    ):
        return False, {"error": "Trading Event fixed budget exhausted."}

    remaining_budget["mccc"] = remaining_budget.get("mccc", Decimal("0")) - total_mccc
    remaining_budget["fuel"] = remaining_budget.get("fuel", Decimal("0")) - total_fuel
    remaining_budget["gas"] = remaining_budget.get("gas", Decimal("0")) - total_gas

    row = TradingEventParticipation(
        event_id=event_id,
        trade_id=trade_id,
        user_a_id=int(user_a_id),
        user_b_id=int(user_b_id),
        mccc_reward=str(per_side_reward.get("mccc", Decimal("0"))),
        fuel_reward=str(per_side_reward.get("fuel", Decimal("0"))),
        gas_reward=str(per_side_reward.get("gas", Decimal("0"))),
        burn_mccc=str(burn_mccc),
    )
    session.add(row)
    session.flush()
    _append_audit_entry(
        session,
        event_type="trading_event.payout",
        actor_user_id=int(user_a_id),
        payload={"event_id": event_id, "trade_id": trade_id, "partner_id": int(user_b_id)},
    )
    return True, {
        "event_id": event_id,
        "trade_id": trade_id,
        "partner_rewards": {k: str(v) for k, v in per_side_reward.items()},
        "burn_mccc": str(burn_mccc),
    }
