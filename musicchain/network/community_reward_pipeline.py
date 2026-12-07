"""Mint Seed-a-Node / Test Pilot rewards from Isystem3 with txs, logs, I3 subblocks, ActionBlocks."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any

logger = logging.getLogger(__name__)

RESOURCE_LABELS = {
    "mccc": "McCC",
    "itc": "ITC",
    "fuel": "Fuel",
    "gas": "Gas",
}

# Logged when Isystem3 mints seed-node / network growth / test-pilot rewards
COMMUNITY_REWARD_REASONS = (
    "network.node_validated",
    "network.node_cascade",
    "network.node_rooted",
    "network.top313_milestone",
    "test_pilot.contribution",
    "test_pilot.campaign_join",
    "test_pilot.survey",
    "growth.qualified_referral",
)

TEST_PILOT_CONTRIBUTION_REWARDS = {
    "bug": {"mccc": "0.02", "fuel": "0.01", "gas": "0.008"},
    "improvement": {"mccc": "0.015", "fuel": "0.008", "gas": "0.006"},
    "ui": {"mccc": "0.01", "fuel": "0.006", "gas": "0.005"},
    "performance": {"mccc": "0.018", "fuel": "0.01", "gas": "0.008"},
    "blockchain": {"mccc": "0.025", "fuel": "0.012", "gas": "0.01"},
}

TEST_PILOT_SURVEY_REWARD = {"mccc": "0.008", "fuel": "0.004", "gas": "0.003"}

# Treasury mirror / mint wallets — excluded from “users” circulation on iThree totals.
SYSTEM_CIRCULATION_EXCLUDE_USERNAMES = frozenset({"MusicChain", "Isystem3"})


def system_user(session):
    """Treasury sender for community rewards (Isystem3 → user)."""
    from blockchain_models import User
    from routes.helpers.helpers_complete import ensure_musicchain_user

    for username in ("Isystem3", "MusicChain"):
        row = session.query(User).filter_by(username=username).first()
        if row:
            return row
    row = ensure_musicchain_user()
    if row:
        return row
    return session.get(User, 1)


def normalize_amounts(amounts: dict[str, Any]) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for key, val in (amounts or {}).items():
        if val is None:
            continue
        dec = Decimal(str(val))
        if dec > 0:
            out[str(key)] = dec
    return out


def format_reward_alert(amounts: dict[str, Any], *, prefix: str = "") -> str:
    """Human-readable reward line for notifications."""
    try:
        from routes.helpers.helpers_complete import format_signed
    except Exception:
        format_signed = lambda v: str(v)  # noqa: E731

    norm = normalize_amounts(amounts)
    parts: list[str] = []
    for key in ("itc", "mccc", "fuel", "gas"):
        val = norm.get(key)
        if val:
            parts.append(f"{format_signed(val)} {RESOURCE_LABELS[key]}")
    if not parts:
        return prefix or "Community reward recorded"
    line = " · ".join(parts)
    core = f"+ {line} from Isystem3"
    return f"{prefix}{core}" if prefix else core


def apply_balances(user, amounts: dict[str, Decimal]) -> None:
    if amounts.get("mccc"):
        user.mccc_balance = float(Decimal(str(user.mccc_balance or 0)) + amounts["mccc"])
    if amounts.get("itc"):
        user.itc_balance = float(Decimal(str(user.itc_balance or 0)) + amounts["itc"])
    if amounts.get("fuel"):
        user.fuel_balance = float(Decimal(str(user.fuel_balance or 0)) + amounts["fuel"])
    if amounts.get("gas"):
        user.gas_balance = float(Decimal(str(user.gas_balance or 0)) + amounts["gas"])


def _record_musicchain_log(session, user_id: int, reason: str, amounts: dict[str, Decimal], payload: dict) -> None:
    try:
        from blockchain_models import MusicChainLog

        with session.begin_nested():
            session.add(
                MusicChainLog(
                    user_id=int(user_id),
                    mccc_delta=float(amounts.get("mccc") or 0),
                    fuel_delta=float(amounts.get("fuel") or 0),
                    gas_delta=float(amounts.get("gas") or 0),
                    itc_delta=float(amounts.get("itc") or 0),
                    reason=reason,
                    timestamp=datetime.utcnow(),
                    data=json.dumps(payload, default=str),
                )
            )
    except Exception:
        logger.warning("MusicChainLog for %s skipped", reason, exc_info=True)


def _record_isystem3_transactions(
    session,
    user,
    amounts: dict[str, Decimal],
    *,
    reason: str,
    role: str = "",
    extra: dict | None = None,
) -> None:
    from blockchain_models import TransactionModel

    treasury = system_user(session)
    if not treasury:
        return

    now = datetime.utcnow()
    reason_key = reason.replace(".", "_")
    base_extra = dict(extra or {})
    base_extra.setdefault("role", role)

    for resource, amt in amounts.items():
        with session.begin_nested():
            session.add(
                TransactionModel(
                    from_user=int(treasury.id),
                    to_user=int(user.id),
                    track_id=None,
                    amount=float(amt),
                    tx_type=f"reward_{reason_key}_{resource}",
                    user_id=int(user.id),
                    data=json.dumps(
                        {
                            "source": reason,
                            "resource": resource,
                            "from_user_display": "Isystem3",
                            **base_extra,
                        },
                        default=str,
                    ),
                    timestamp=now,
                )
            )


def _program_for_reason(reason: str) -> str:
    if reason.startswith("test_pilot."):
        return "test_pilot"
    if reason.startswith("network."):
        return "seed_node"
    return "community"


def _resolve_i3_subblock_model():
    try:
        from i3_blockchain_pipeline import I3SubBlock

        return I3SubBlock
    except ImportError:
        logger.debug("i3_blockchain_pipeline.I3SubBlock unavailable", exc_info=True)
        return None


def try_derive_community_subblocks() -> bool:
    """Roll hidden Isystem3 I3SubBlocks into ITC / I3 blocks when pool thresholds are met."""
    try:
        from i3_blockchain_pipeline import _derive_i3_blocks_after_subblocks

        _derive_i3_blocks_after_subblocks()
        return True
    except Exception as exc:
        logger.warning("Community subblock derivation skipped: %s", exc)
        return False


def _record_i3_subblock(
    session,
    user_id: int,
    amounts: dict[str, Decimal],
    *,
    reason: str,
    meta: dict | None = None,
) -> int | None:
    mc = float(amounts.get("mccc") or 0)
    fuel = float(amounts.get("fuel") or 0)
    gas = float(amounts.get("gas") or 0)
    if mc <= 0 and fuel <= 0 and gas <= 0:
        return None

    I3SubBlock = _resolve_i3_subblock_model()
    if I3SubBlock is None:
        return None

    payload = {
        "interaction_type": reason,
        "program": _program_for_reason(reason),
        "user_id": int(user_id),
        "source": "Isystem3",
    }
    if meta:
        payload.update(meta)

    try:
        from i3_blockchain_pipeline import _compute_subblock_hash

        with session.begin_nested():
            last = I3SubBlock.query.order_by(I3SubBlock.id.desc()).first()
            previous_hash = getattr(last, "hash", None) if last else "0" * 64
            subblock = I3SubBlock(
                pentablock_id=None,
                mc_used=mc,
                fuel_used=fuel,
                gas_used=gas,
                meta=payload,
                previous_hash=previous_hash,
            )
            session.add(subblock)
            session.flush()
            subblock.hash = _compute_subblock_hash(
                subblock.id,
                previous_hash,
                subblock.mc_used,
                subblock.fuel_used,
                subblock.gas_used,
            )
            return int(subblock.id)
    except Exception:
        logger.warning("I3SubBlock for %s skipped", reason, exc_info=True)
        return None


def stage_action_block(session, action_block) -> bool:
    """Persist ActionBlock in the current session (no separate commit)."""
    try:
        from action_block_factory import ActionBlockFactory

        ok, _, err = ActionBlockFactory.stage_action_block(session, action_block)
        if not ok:
            logger.warning("ActionBlock stage failed: %s", err)
        return ok
    except Exception:
        logger.warning("ActionBlock stage skipped", exc_info=True)
        return False


def mint_community_reward(
    session,
    user,
    amounts: dict[str, Any],
    *,
    reason: str,
    role: str = "",
    invitation_id: int | None = None,
    extra: dict | None = None,
    action_block=None,
) -> dict[str, str]:
    """
    Credit user balances and record Isystem3-origin chain artifacts.

    Returns stringified amounts dict for JSON storage.
    """
    norm = normalize_amounts(amounts)
    if not norm:
        return {}

    apply_balances(user, norm)

    payload = {
        "user_id": int(user.id),
        "role": role,
        "invitation_id": invitation_id,
        "amounts": {k: str(v) for k, v in norm.items()},
    }
    if extra:
        payload.update(extra)

    tx_extra = dict(extra or {})
    if invitation_id is not None:
        tx_extra.setdefault("invitation_id", int(invitation_id))
    if role:
        tx_extra.setdefault("role", role)

    _record_isystem3_transactions(session, user, norm, reason=reason, role=role, extra=tx_extra)
    _record_musicchain_log(session, int(user.id), reason, norm, payload)
    _record_i3_subblock(session, int(user.id), norm, reason=reason, meta=payload)

    try:
        from routes.helpers.helpers_complete import log_track_event

        log_track_event(reason, **payload)
    except Exception:
        logger.debug("track event log skipped for %s", reason, exc_info=True)

    if action_block is not None:
        stage_action_block(session, action_block)

    return {k: str(v) for k, v in norm.items()}


def mint_test_pilot_contribution_reward(session, user, contribution, *, action_block=None) -> dict[str, str]:
    kind = (getattr(contribution, "kind", None) or "improvement").strip().lower()
    amounts = TEST_PILOT_CONTRIBUTION_REWARDS.get(kind, TEST_PILOT_CONTRIBUTION_REWARDS["improvement"])
    return mint_community_reward(
        session,
        user,
        amounts,
        reason="test_pilot.contribution",
        role="pilot",
        extra={
            "contribution_id": int(contribution.id),
            "kind": kind,
            "title": getattr(contribution, "title", ""),
        },
        action_block=action_block,
    )


def mint_test_pilot_campaign_join_reward(session, user, campaign, *, action_block=None) -> dict[str, str]:
    mccc = Decimal(str(getattr(campaign, "reward_mccc", None) or "0.01"))
    itc = Decimal(str(getattr(campaign, "reward_itc", None) or "0"))
    fuel = (mccc * Decimal("0.35")).quantize(Decimal("0.000000001"))
    gas = (mccc * Decimal("0.30")).quantize(Decimal("0.000000001"))
    return mint_community_reward(
        session,
        user,
        {"mccc": mccc, "itc": itc, "fuel": fuel, "gas": gas},
        reason="test_pilot.campaign_join",
        role="pilot",
        extra={
            "campaign_id": int(campaign.id),
            "mission_number": int(getattr(campaign, "mission_number", 0) or 0),
            "title": getattr(campaign, "title", ""),
        },
        action_block=action_block,
    )


def mint_test_pilot_survey_reward(session, user, *, campaign_id=None) -> dict[str, str]:
    return mint_community_reward(
        session,
        user,
        TEST_PILOT_SURVEY_REWARD,
        reason="test_pilot.survey",
        role="pilot",
        extra={"campaign_id": int(campaign_id) if campaign_id else None},
    )


def aggregate_community_subblock_totals(session) -> dict[str, Any]:
    """McCC/FUEL/GAS sitting in the I3 subblock pipeline from Isystem3 community mints."""
    I3SubBlock = _resolve_i3_subblock_model()
    if I3SubBlock is None:
        return {
            "hidden": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0},
            "itc_subblocks": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0},
        }

    try:
        from i3_blockchain_pipeline import ITCSubBlock
    except ImportError:
        ITCSubBlock = None

    hidden_rows = (
        I3SubBlock.query.outerjoin(ITCSubBlock, ITCSubBlock.pentablock_id == I3SubBlock.id)
        .filter(ITCSubBlock.id.is_(None))
        .all()
        if ITCSubBlock is not None
        else I3SubBlock.query.all()
    )
    hidden = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0}
    for row in hidden_rows:
        meta = row.meta if isinstance(row.meta, dict) else {}
        if meta.get("source") != "Isystem3":
            continue
        hidden["mccc"] += float(row.mc_used or 0)
        hidden["fuel"] += float(row.fuel_used or 0)
        hidden["gas"] += float(row.gas_used or 0)
        hidden["count"] += 1

    itc_totals = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0}
    if ITCSubBlock is not None:
        itc_rows = ITCSubBlock.query.filter(
            ITCSubBlock.meta.isnot(None),
        ).all()
        for row in itc_rows:
            meta = row.meta if isinstance(row.meta, dict) else {}
            if meta.get("source") not in ("hidden_subblocks",) and meta.get("program") not in (
                "seed_node",
                "test_pilot",
                "community",
            ):
                if not any(
                    str(meta.get("interaction_type") or "").startswith(prefix)
                    for prefix in ("network.", "test_pilot.")
                ):
                    continue
            itc_totals["mccc"] += float(row.mc_used or 0)
            itc_totals["fuel"] += float(row.fuel_used or 0)
            itc_totals["gas"] += float(row.gas_used or 0)
            itc_totals["count"] += 1

    return {"hidden": hidden, "itc_subblocks": itc_totals}


def _positive_sum(val) -> float:
    try:
        return max(float(val or 0), 0.0)
    except (TypeError, ValueError):
        return 0.0


def _community_tx_types_for_resource(resource: str) -> tuple[str, ...]:
    """Isystem3 reward tx types, e.g. reward_network_node_validated_itc."""
    suffix = f"_{resource}"
    return tuple(
        f"reward_{reason.replace('.', '_')}{suffix}" for reason in COMMUNITY_REWARD_REASONS
    )


def _sum_community_tx_resource_between(session, start, end, resource: str) -> float:
    """Sum community mint amounts from TransactionModel (fallback when log deltas missing)."""
    from sqlalchemy import func

    from blockchain_models import TransactionModel

    tx_types = _community_tx_types_for_resource(resource)
    if not tx_types:
        return 0.0
    total = (
        session.query(func.coalesce(func.sum(TransactionModel.amount), 0))
        .filter(
            TransactionModel.tx_type.in_(tx_types),
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        )
        .scalar()
    )
    return _positive_sum(total)


def _sum_community_tx_resource_for_reason(session, reason: str, resource: str) -> float:
    """All-time tx sum for one community reason + resource."""
    from sqlalchemy import func

    from blockchain_models import TransactionModel

    tx_type = f"reward_{str(reason).replace('.', '_')}_{resource}"
    total = (
        session.query(func.coalesce(func.sum(TransactionModel.amount), 0))
        .filter(TransactionModel.tx_type == tx_type)
        .scalar()
    )
    return _positive_sum(total)


def _merged_community_resource(log_val, tx_val) -> float:
    """Prefer MusicChainLog; use tx ledger when log under-reports (common for ITC)."""
    log_v = _positive_sum(log_val)
    tx_v = _positive_sum(tx_val)
    return max(log_v, tx_v)


def sum_community_rewards_between(session, start, end) -> dict[str, Any]:
    """Community mint totals (Seed-a-Node, cascade, rooted, Top313) in a time window."""
    from sqlalchemy import func

    from blockchain_models import MusicChainLog

    row = (
        session.query(
            func.coalesce(func.sum(MusicChainLog.itc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
            func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
            func.count(MusicChainLog.id),
        )
        .filter(
            MusicChainLog.reason.in_(COMMUNITY_REWARD_REASONS),
            MusicChainLog.timestamp >= start,
            MusicChainLog.timestamp < end,
        )
        .first()
    )
    itc, mccc, fuel, gas, events = row or (0, 0, 0, 0, 0)
    tx_itc = _sum_community_tx_resource_between(session, start, end, "itc")
    tx_mccc = _sum_community_tx_resource_between(session, start, end, "mccc")
    tx_fuel = _sum_community_tx_resource_between(session, start, end, "fuel")
    tx_gas = _sum_community_tx_resource_between(session, start, end, "gas")
    return {
        "itc": _merged_community_resource(itc, tx_itc),
        "mccc": _merged_community_resource(mccc, tx_mccc),
        "fuel": _merged_community_resource(fuel, tx_fuel),
        "gas": _merged_community_resource(gas, tx_gas),
        "events": int(events or 0),
    }


def count_seed_node_validations_between(session, start, end) -> int:
    """Nodes that completed Phase 1 validation in [start, end)."""
    try:
        from sqlalchemy import func

        from musicchain.models.network_node_store import NetworkNodeInvitation

        return int(
            session.query(func.count(NetworkNodeInvitation.id))
            .filter(
                NetworkNodeInvitation.validated_at.isnot(None),
                NetworkNodeInvitation.validated_at >= start,
                NetworkNodeInvitation.validated_at < end,
            )
            .scalar()
            or 0
        )
    except Exception:
        logger.debug("Seed-node validation count skipped", exc_info=True)
        return 0


def aggregate_community_reward_totals(session) -> dict[str, Any]:
    """Sum Isystem3 community mints (Seed-a-Node, cascade, rooted, Top313)."""
    from sqlalchemy import func

    from blockchain_models import MusicChainLog

    totals = {"itc": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0, "events": 0}
    by_reason: dict[str, dict[str, float]] = {}

    rows = (
        session.query(
            MusicChainLog.reason,
            func.coalesce(func.sum(MusicChainLog.itc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
            func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
            func.count(MusicChainLog.id),
        )
        .filter(MusicChainLog.reason.in_(COMMUNITY_REWARD_REASONS))
        .group_by(MusicChainLog.reason)
        .all()
    )

    for reason, itc, mccc, fuel, gas, cnt in rows:
        entry = {
            "itc": _merged_community_resource(
                itc,
                _sum_community_tx_resource_for_reason(session, reason, "itc"),
            ),
            "mccc": _positive_sum(mccc),
            "fuel": _positive_sum(fuel),
            "gas": _positive_sum(gas),
            "events": int(cnt or 0),
        }
        by_reason[str(reason)] = entry
        totals["itc"] += entry["itc"]
        totals["mccc"] += entry["mccc"]
        totals["fuel"] += entry["fuel"]
        totals["gas"] += entry["gas"]
        totals["events"] += entry["events"]

    validated_nodes = rooted_nodes = 0
    try:
        from musicchain.models.network_node_store import NetworkNodeInvitation

        validated_nodes = int(
            session.query(func.count(NetworkNodeInvitation.id))
            .filter(NetworkNodeInvitation.state.in_(("validated", "rooted", "dormant")))
            .scalar()
            or 0
        )
        rooted_nodes = int(
            session.query(func.count(NetworkNodeInvitation.id))
            .filter(NetworkNodeInvitation.state == "rooted")
            .scalar()
            or 0
        )
    except Exception:
        logger.debug("Network node counts skipped", exc_info=True)

    return {
        "totals": totals,
        "by_reason": by_reason,
        "validated_nodes": validated_nodes,
        "rooted_nodes": rooted_nodes,
        "subblock_chain": aggregate_community_subblock_totals(session),
    }


def dashboard_seed_node_stats(session) -> dict[str, Any]:
    """Platform-wide Seed-a-Node counts + Isystem3 reward breakdown for dashboard."""
    from sqlalchemy import func

    pending_nodes = validated_nodes = rooted_nodes = total_invitations = 0
    try:
        from musicchain.models.network_node_store import NetworkNodeInvitation

        pending_nodes = int(
            session.query(func.count(NetworkNodeInvitation.id))
            .filter(NetworkNodeInvitation.state == "pending")
            .scalar()
            or 0
        )
        validated_nodes = int(
            session.query(func.count(NetworkNodeInvitation.id))
            .filter(NetworkNodeInvitation.state.in_(("validated", "rooted", "dormant")))
            .scalar()
            or 0
        )
        rooted_nodes = int(
            session.query(func.count(NetworkNodeInvitation.id))
            .filter(NetworkNodeInvitation.state == "rooted")
            .scalar()
            or 0
        )
        total_invitations = int(session.query(func.count(NetworkNodeInvitation.id)).scalar() or 0)
    except Exception:
        logger.debug("Dashboard seed-node counts skipped", exc_info=True)

    community = aggregate_community_reward_totals(session)
    totals = community.get("totals") or {}
    subblock_chain = aggregate_community_subblock_totals(session)

    return {
        "pending": pending_nodes,
        "validated": validated_nodes,
        "rooted": rooted_nodes,
        "total_invitations": total_invitations,
        "rewards": {
            "itc": float(totals.get("itc") or 0),
            "mccc": float(totals.get("mccc") or 0),
            "fuel": float(totals.get("fuel") or 0),
            "gas": float(totals.get("gas") or 0),
            "events": int(totals.get("events") or 0),
        },
        "by_reason": community.get("by_reason") or {},
        "subblock_chain": subblock_chain,
    }


def aggregate_system_resource_totals(session, *, treasury: dict[str, float]) -> dict[str, Any]:
    """Treasury + member user wallets = total resources in the MusicChain system.

    The MusicChain / Isystem3 system users mirror treasury balances (often negative
    fuel/gas liabilities). They are counted under ``treasury`` only, not ``circulation``.
    """
    from sqlalchemy import func

    from blockchain_models import User

    member_query = session.query(User)
    if SYSTEM_CIRCULATION_EXCLUDE_USERNAMES:
        member_query = member_query.filter(
            ~User.username.in_(tuple(SYSTEM_CIRCULATION_EXCLUDE_USERNAMES))
        )

    sums = member_query.with_entities(
        func.coalesce(func.sum(User.itc_balance), 0),
        func.coalesce(func.sum(User.mccc_balance), 0),
        func.coalesce(func.sum(User.fuel_balance), 0),
        func.coalesce(func.sum(User.gas_balance), 0),
        func.count(User.id),
    ).first()
    circulation = {
        "itc": float(sums[0] or 0),
        "mccc": float(sums[1] or 0),
        "fuel": float(sums[2] or 0),
        "gas": float(sums[3] or 0),
        "users": int(sums[4] or 0),
    }
    treas = {
        "itc": float(treasury.get("itc") or 0),
        "mccc": float(treasury.get("mccc") or 0),
        "fuel": float(treasury.get("fuel") or 0),
        "gas": float(treasury.get("gas") or 0),
    }
    total = {
        key: circulation[key] + treas[key]
        for key in ("itc", "mccc", "fuel", "gas")
    }
    return {
        "circulation": circulation,
        "treasury": treas,
        "total": total,
    }
