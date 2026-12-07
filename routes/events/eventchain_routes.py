"""EventChain routes: Genesis Waves, GC-0001..GC-0331 Badges, Trading Gate & Audit Journal."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import func

from extensions import db
from models import Track, User
from musicchain.events.event_chain_foundation import (
    CREATOR_GENESIS_MAX_BADGES,
    MAX_FEATURED_BADGES,
    EventBadgeAuditEntry,
    EventBadgeAward,
    TradingEventParticipation,
    build_genesis_wave_schedule,
    gate_community_genesis_waves,
    build_trading_event_window,
    check_trading_gate,
    issue_creator_genesis_badge,
    resolve_genesis_wave_start,
    resolve_trading_event_start,
    set_featured_badges,
    verify_audit_journal_chain,
)
from routes.helpers.helpers_complete import safe_commit

eventchain_bp = Blueprint("eventchain", __name__)


def _serialize_dt(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _serialize_badge(badge: EventBadgeAward) -> dict:
    return {
        "id": int(badge.id),
        "user_id": int(badge.user_id),
        "collection_slug": badge.collection_slug,
        "badge_code": badge.badge_code,
        "serial_number": int(badge.serial_number),
        "is_featured": bool(badge.is_featured),
        "show_in_musicchain": bool(badge.show_in_musicchain),
        "show_in_stream": bool(badge.show_in_stream),
        "awarded_at": _serialize_dt(badge.awarded_at),
    }


def _serialize_audit_entry(entry: EventBadgeAuditEntry) -> dict:
    return {
        "id": int(entry.id),
        "event_type": entry.event_type,
        "actor_user_id": int(entry.actor_user_id),
        "payload": entry.payload_json or {},
        "prev_hash": entry.prev_hash,
        "entry_hash": entry.entry_hash,
        "created_at": _serialize_dt(entry.created_at),
    }


def _serialize_participation(row: TradingEventParticipation) -> dict:
    return {
        "id": int(row.id),
        "event_id": row.event_id,
        "trade_id": row.trade_id,
        "user_a_id": int(row.user_a_id),
        "user_b_id": int(row.user_b_id),
        "mccc_reward": row.mccc_reward,
        "fuel_reward": row.fuel_reward,
        "gas_reward": row.gas_reward,
        "burn_mccc": row.burn_mccc,
        "created_at": _serialize_dt(row.created_at),
    }


def _compute_live_trading_gate() -> dict:
    """Evaluate check_trading_gate against live DB reserves without failing on missing tables."""
    completed_genesis_blocks = 0
    fuel_reserve = Decimal("0")
    gas_reserve = Decimal("0")
    treasury_audit_passed = False
    try:
        from sqlalchemy import text

        row = db.session.execute(
            text(
                "SELECT COUNT(*) AS cnt FROM i3_main_block"
            )
        ).first()
        if row:
            completed_genesis_blocks = int(row[0] or 0)
    except Exception:
        current_app.logger.debug("EventChain i3_main_block count skipped", exc_info=True)

    try:
        from sqlalchemy import text

        res = db.session.execute(
            text(
                "SELECT COALESCE(SUM(fuel_balance), 0), COALESCE(SUM(gas_balance), 0) "
                "FROM user WHERE is_deleted = 0"
            )
        ).first()
        if res:
            fuel_reserve = Decimal(str(res[0] or 0))
            gas_reserve = Decimal(str(res[1] or 0))
        treasury_audit_passed = fuel_reserve > 0 and gas_reserve > 0
    except Exception:
        current_app.logger.debug("EventChain reserve query skipped", exc_info=True)

    passed, reasons = check_trading_gate(
        completed_genesis_blocks=completed_genesis_blocks,
        fuel_reserve=fuel_reserve,
        gas_reserve=gas_reserve,
        treasury_audit_passed=treasury_audit_passed,
    )
    return {
        "passed": passed,
        "reasons": reasons,
        "completed_genesis_blocks": completed_genesis_blocks,
        "fuel_reserve": str(fuel_reserve),
        "gas_reserve": str(gas_reserve),
        "treasury_audit_passed": treasury_audit_passed,
    }


def _user_track_count(user_id: int) -> int:
    try:
        q = db.session.query(func.count(Track.id)).filter(Track.user_id == int(user_id))
        if hasattr(Track, "is_deleted"):
            q = q.filter(Track.is_deleted == False)  # noqa: E712
        return int(q.scalar() or 0)
    except Exception:
        return 0



def _published_creator_count() -> int | None:
    """Count unique creators, rather than uploads, accounts, or badge holders."""
    try:
        return int(
            db.session.query(func.count(func.distinct(Track.user_id)))
            .join(User, User.id == Track.user_id)
            .filter(
                Track.is_deleted.is_(False),
                User.is_deleted.is_(False),
                Track.audio_filename.isnot(None),
                func.trim(Track.audio_filename) != "",
            )
            .scalar() or 0
        )
    except Exception:
        current_app.logger.warning("EventChain published creator count unavailable", exc_info=True)
        return None


def _build_eventchain_payload(target_user: User | None, *, is_owner: bool) -> dict:
    genesis_start = resolve_genesis_wave_start(db.session)
    schedule = gate_community_genesis_waves(
        build_genesis_wave_schedule(creator_start=genesis_start),
        published_creator_count=_published_creator_count(),
    )
    trading_gate = _compute_live_trading_gate()
    trading_event_start = resolve_trading_event_start(db.session) if trading_gate["passed"] else None
    trading_event_config = build_trading_event_window(
        gate_passed=bool(trading_gate["passed"]),
        event_start=trading_event_start,
    )
    total_creator_badges = int(
        db.session.query(func.count(EventBadgeAward.id))
        .filter_by(collection_slug="creator_genesis")
        .scalar()
        or 0
    )

    badges: list[dict] = []
    participations: list[dict] = []
    can_claim_creator_genesis = False
    track_count = 0

    if target_user is not None:
        badge_query = EventBadgeAward.query.filter_by(user_id=int(target_user.id))
        if not is_owner:
            badge_query = badge_query.filter_by(show_in_musicchain=True)
        badge_rows = badge_query.order_by(
            EventBadgeAward.is_featured.desc(),
            EventBadgeAward.serial_number.asc(),
            EventBadgeAward.id.asc(),
        ).all()
        badges = [_serialize_badge(b) for b in badge_rows]

        has_creator_genesis = any(b["collection_slug"] == "creator_genesis" for b in badges)
        if is_owner:
            track_count = _user_track_count(int(target_user.id))
            can_claim_creator_genesis = (
                not has_creator_genesis
                and track_count > 0
                and total_creator_badges < CREATOR_GENESIS_MAX_BADGES
            )

        part_rows = (
            TradingEventParticipation.query.filter(
                (TradingEventParticipation.user_a_id == int(target_user.id))
                | (TradingEventParticipation.user_b_id == int(target_user.id))
            )
            .order_by(TradingEventParticipation.created_at.desc())
            .limit(25)
            .all()
        )
        participations = [_serialize_participation(p) for p in part_rows]

    audit_rows = (
        EventBadgeAuditEntry.query.order_by(EventBadgeAuditEntry.id.desc()).limit(30).all()
    )
    audit_valid = verify_audit_journal_chain(db.session)

    return {
        "target_user": (
            {
                "id": int(target_user.id),
                "username": target_user.username,
            }
            if target_user is not None
            else None
        ),
        "is_owner": bool(is_owner),
        "genesis_schedule": schedule,
        "creator_genesis_issued": total_creator_badges,
        "creator_genesis_cap": CREATOR_GENESIS_MAX_BADGES,
        "max_featured_badges": MAX_FEATURED_BADGES,
        "trading_event_config": trading_event_config,
        "trading_gate": trading_gate,
        "badges": badges,
        "track_count": track_count,
        "can_claim_creator_genesis": can_claim_creator_genesis,
        "participations": participations,
        "audit_journal": {
            "chain_valid": bool(audit_valid),
            "entries": [_serialize_audit_entry(e) for e in audit_rows],
        },
    }


def _resolve_target_user(user_id: int | None) -> tuple[User | None, bool]:
    if user_id is not None:
        target = db.session.get(User, int(user_id))
        is_owner = bool(
            current_user.is_authenticated and target is not None and int(current_user.id) == int(target.id)
        )
        return target, is_owner
    if current_user.is_authenticated:
        return current_user, True
    return None, False


@eventchain_bp.route("/eventchain")
@eventchain_bp.route("/eventchain/")
@eventchain_bp.route("/eventchain/user/<int:user_id>")
def eventchain_page(user_id: int | None = None):
    target_user, is_owner = _resolve_target_user(user_id)
    payload = _build_eventchain_payload(target_user, is_owner=is_owner)
    return render_template("eventchain.html", eventchain=payload)


@eventchain_bp.route("/api/eventchain")
@eventchain_bp.route("/api/eventchain/user/<int:user_id>")
def eventchain_api(user_id: int | None = None):
    target_user, is_owner = _resolve_target_user(user_id)
    if user_id is not None and target_user is None:
        return jsonify({"ok": False, "error": "User not found"}), 404
    return jsonify({"ok": True, **_build_eventchain_payload(target_user, is_owner=is_owner)})


@eventchain_bp.route("/api/eventchain/claim-creator-genesis", methods=["POST"])
@login_required
def claim_creator_genesis_api():
    track_count = _user_track_count(int(current_user.id))
    if track_count < 1:
        return (
            jsonify(
                {
                    "ok": False,
                    "error": "Upload at least 1 track to claim a Creator Genesis badge.",
                }
            ),
            400,
        )
    ok, result = issue_creator_genesis_badge(db.session, user_id=int(current_user.id))
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, **result}), 409
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not save badge claim."}), 500
    return jsonify({"ok": True, **result})


@eventchain_bp.route("/api/eventchain/featured", methods=["POST"])
@login_required
def update_featured_badges_api():
    data = request.get_json(silent=True) or {}
    raw_ids = data.get("badge_ids") or []
    try:
        badge_ids = [int(x) for x in raw_ids]
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid badge_ids list."}), 400

    show_in_musicchain = data.get("show_in_musicchain")
    show_in_stream = data.get("show_in_stream")
    ok, message = set_featured_badges(
        db.session,
        user_id=int(current_user.id),
        badge_ids=badge_ids,
        show_in_musicchain=show_in_musicchain,
        show_in_stream=show_in_stream,
    )
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": message}), 400
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not update featured badges."}), 500
    return jsonify({"ok": True, "message": message})
