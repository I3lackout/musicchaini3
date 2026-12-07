"""
UserChain TrustLedger — composite reliability field over triad roles.

Trust = predictability of economic + behavioral signals (not social reputation).

Components (13-day rolling window):
  ES  Engagement Stability      30%
  EC  Economic Coherence         30%
  CVA Chain Validation Alignment 25%
  IR  Interaction Reciprocity    15%

Verification (email, identity, 2FA, i3 verified state) boosts CVA alignment cap.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

TRUST_WINDOW_DAYS = 13
TRUST_POLICY_VERSION = "userchain-trust-v2"
WEIGHT_ES = 0.30
WEIGHT_EC = 0.30
WEIGHT_CVA = 0.25
WEIGHT_IR = 0.15

ROLE_ICONS = {
    "activist": "🎧",
    "creator": "🎨",
    "contributor": "🤝",
}

TRUST_TIERS = {
    1: {"key": "stable_core", "label": "Tier 1 — Stable Core Actor", "badge": "🧊"},
    2: {"key": "active_explorer", "label": "Tier 2 — Active Explorer", "badge": "🌊"},
    3: {"key": "speculative", "label": "Tier 3 — Speculative / Volatile", "badge": "⚡"},
    4: {"key": "noise", "label": "Tier 4 — Noise / Anomaly", "badge": "🌫️"},
}


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _pearson(a: List[float], b: List[float]) -> float:
    if len(a) < 2 or len(b) < 2 or len(a) != len(b):
        return 0.5
    n = len(a)
    mean_a = sum(a) / n
    mean_b = sum(b) / n
    num = sum((a[i] - mean_a) * (b[i] - mean_b) for i in range(n))
    den_a = math.sqrt(sum((x - mean_a) ** 2 for x in a))
    den_b = math.sqrt(sum((x - mean_b) ** 2 for x in b))
    if den_a < 1e-12 or den_b < 1e-12:
        return 0.5
    return _clamp01((num / (den_a * den_b) + 1.0) / 2.0)


def _engagement_stability(values: List[float]) -> float:
    total = sum(values)
    if total <= 0:
        return 0.0
    # Inverse squared coefficient of variation, expressed as a score.
    return total ** 2 / (len(values) * sum(value ** 2 for value in values))


def _model_has_column(model, column_name: str) -> bool:
    """True when an ORM model exposes a mapped column (schema-safe for TrustLedger)."""
    try:
        from sqlalchemy import inspect as sa_inspect

        return column_name in sa_inspect(model).columns
    except Exception:
        return hasattr(model, column_name)


def compute_verification_score(user, i3_profile=None) -> Tuple[float, List[str]]:
    """Verification / trusted-account signals (0–1)."""
    flags: List[str] = []
    score = 0.0
    if getattr(user, "email_verified", False):
        score += 0.25
        flags.append("email_verified")
    if getattr(user, "is_verified", False):
        score += 0.30
        flags.append("identity_verified")
    if getattr(user, "twofa_enabled", False):
        score += 0.15
        flags.append("twofa_enabled")
    if i3_profile and (i3_profile.state or "").lower() == "verified":
        score += 0.30
        flags.append("i3_verified")
    return _clamp01(score), flags


def resolve_user_triad_roles(session, user_id: int, *, days: int = TRUST_WINDOW_DAYS) -> Dict[str, Any]:
    """Activist / creator / contributor partition for one user."""
    from blockchain_models import Track, TInteraction, UserListening
    from musicchain.core.network_terminal import (
        NETWORK_WINDOW_DAYS,
        ROLE_DEFINITIONS,
        ROLE_ICONS as NT_ICONS,
        _activist_behavior_ids,
        _creator_ids,
        _partition_triad_roles,
    )

    window = int(days or NETWORK_WINDOW_DAYS)
    since = _utcnow_naive() - timedelta(days=window)
    creators = _creator_ids(session, Track, since=None)
    behavior = _activist_behavior_ids(session, UserListening, TInteraction, since=since)
    _, contributors, activists = _partition_triad_roles(creators, behavior)

    uid = int(user_id)
    roles: List[str] = []
    if uid in contributors:
        roles = ["creator", "contributor"]
        primary = "contributor"
    elif uid in activists:
        roles = ["activist"]
        primary = "activist"
    elif uid in creators:
        roles = ["creator"]
        primary = "creator"
    else:
        primary = None

    return {
        "user_id": uid,
        "primary_role": primary,
        "roles": roles,
        "role_icons": {r: NT_ICONS.get(r, ROLE_ICONS.get(r, "")) for r in roles},
        "definitions": {k: ROLE_DEFINITIONS.get(k, "") for k in roles},
        "is_contributor": uid in contributors,
        "is_activist": uid in activists,
        "is_creator": uid in creators,
    }


def _daily_listen_counts(session, user_id: int, since: datetime, until: datetime) -> List[float]:
    from blockchain_models import BlockModel, UserListening
    from sqlalchemy import func

    day = func.date(BlockModel.timestamp)
    rows = (
        session.query(day, func.count(BlockModel.id))
        .filter(
            BlockModel.user_id == user_id,
            BlockModel.timestamp >= since,
            BlockModel.timestamp < until,
            BlockModel.block_type == "listenings",
            BlockModel.is_mined.is_(True),
            BlockModel.is_phantom.is_not(True),
            BlockModel.committed_playtime > 0,
        )
        .group_by(day)
        .all()
    )
    if not rows:
        # Legacy listens without a corresponding mined block. One row can
        # contain many plays, so its latest timestamp contributes one event.
        listened_at = func.coalesce(UserListening.listened_at, UserListening.timestamp)
        day = func.date(listened_at)
        rows = (
            session.query(day, func.count(UserListening.id))
            .filter(
                UserListening.user_id == user_id,
                UserListening.listenings > 0,
                listened_at >= since,
                listened_at < until,
            )
            .group_by(day)
            .all()
        )
    by_day = {str(day): float(count) for day, count in rows}
    return [
        by_day.get((until.date() - timedelta(days=offset)).isoformat(), 0.0)
        for offset in reversed(range((until.date() - since.date()).days + 1))
    ]


def _activity_aggregates(session, user_id: int, since: datetime, until: datetime) -> Dict[str, int]:
    from blockchain_models import Track, TInteraction, UserListening
    from sqlalchemy import func, or_

    listen_ts = func.coalesce(UserListening.listened_at, UserListening.timestamp)
    listens = (
        session.query(func.coalesce(func.sum(UserListening.listenings), 0))
        .filter(
            UserListening.user_id == user_id,
            listen_ts >= since,
            listen_ts < until,
        )
        .scalar()
    )
    likes = (
        session.query(func.count(TInteraction.id))
        .filter(
            TInteraction.user_id == user_id,
            TInteraction.interaction_type == "like",
            TInteraction.timestamp >= since,
            TInteraction.timestamp < until,
        )
        .scalar()
    )
    boosts = (
        session.query(func.count(TInteraction.id))
        .filter(
            TInteraction.user_id == user_id,
            TInteraction.interaction_type == "boost",
            TInteraction.timestamp >= since,
            TInteraction.timestamp < until,
        )
        .scalar()
    )
    interactions = (
        session.query(func.count(TInteraction.id))
        .filter(
            TInteraction.user_id == user_id,
            TInteraction.timestamp >= since,
            TInteraction.timestamp < until,
        )
        .scalar()
    )
    uploads = (
        session.query(func.count(Track.id))
        .filter(
            Track.user_id == user_id,
            Track.uploaded_at >= since,
            Track.uploaded_at < until,
            or_(Track.is_deleted == False, Track.is_deleted.is_(None)),  # noqa: E712
        )
        .scalar()
    )
    interactions_received = (
        session.query(func.count(TInteraction.id))
        .filter(
            TInteraction.track_owner_id == user_id,
            TInteraction.user_id != user_id,
            TInteraction.timestamp >= since,
            TInteraction.timestamp < until,
        )
        .scalar()
    )
    listens_received = (
        session.query(func.coalesce(func.sum(UserListening.listenings), 0))
        .join(Track, UserListening.track_id == Track.id)
        .filter(
            Track.user_id == user_id,
            UserListening.user_id != user_id,
            listen_ts >= since,
            listen_ts < until,
        )
        .scalar()
    )
    return {
        "listens": int(listens or 0),
        "likes": int(likes or 0),
        "boosts": int(boosts or 0),
        "interactions": int(interactions or 0),
        "uploads": int(uploads or 0),
        "interactions_received": int(interactions_received or 0),
        "listens_received": int(listens_received or 0),
    }


def _economy_deltas(session, user_id: int, since: datetime, until: datetime) -> Dict[str, float]:
    from blockchain_models import User
    from sqlalchemy import func

    user = session.get(User, user_id)
    if not user:
        return {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "source": "none"}

    try:
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        since_aware = since.replace(tzinfo=timezone.utc)
        until_aware = until.replace(tzinfo=timezone.utc)
        rows = (
            session.query(
                func.coalesce(func.sum(EconomicLayerEventRow.mccc_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.fuel_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.gas_delta), 0),
            )
            .filter(
                EconomicLayerEventRow.user_id == user_id,
                EconomicLayerEventRow.committed_at >= since_aware,
                EconomicLayerEventRow.committed_at < until_aware,
            )
            .first()
        )
        if rows and any(abs(float(x or 0)) > 1e-12 for x in rows):
            return {
                "mccc": float(rows[0] or 0),
                "fuel": float(rows[1] or 0),
                "gas": float(rows[2] or 0),
                "source": "economic_layer_events",
            }
    except Exception:
        pass

    return {
        "mccc": float(getattr(user, "generated_mccc", 0) or 0) * 0.01,
        "fuel": float(getattr(user, "generated_fuel", 0) or 0) * 0.01,
        "gas": float(getattr(user, "generated_gas", 0) or 0) * 0.01,
        "source": "user_balance_proxy",
    }


def _chain_alignment(session, user_id: int, since: datetime, until: datetime) -> Tuple[float, List[str]]:
    from blockchain_models import UserListening
    from sqlalchemy import func

    listen_ts = func.coalesce(UserListening.listened_at, UserListening.timestamp)
    flags: List[str] = []
    total = (
        session.query(func.count(UserListening.id))
        .filter(
            UserListening.user_id == user_id,
            listen_ts >= since,
            listen_ts < until,
        )
        .scalar()
    ) or 0
    if total <= 0:
        return 0.5, ["no_listen_events"]

    repaired = 0
    if _model_has_column(UserListening, "repaired"):
        repaired = (
            session.query(func.count(UserListening.id))
            .filter(
                UserListening.user_id == user_id,
                listen_ts >= since,
                listen_ts < until,
                UserListening.repaired.is_(True),
            )
            .scalar()
        ) or 0

    pending_heavy = 0
    if _model_has_column(UserListening, "paused_pending_playtime") and _model_has_column(
        UserListening, "committed_playtime"
    ):
        pending_heavy = (
            session.query(func.count(UserListening.id))
            .filter(
                UserListening.user_id == user_id,
                UserListening.timestamp >= since,
                UserListening.timestamp < until,
                UserListening.paused_pending_playtime > UserListening.committed_playtime,
            )
            .scalar()
        ) or 0

    invalid = int(repaired) + int(pending_heavy)
    if repaired:
        flags.append(f"repaired_sessions:{repaired}")
    if pending_heavy:
        flags.append(f"pending_pressure:{pending_heavy}")

    cva = 1.0 - (invalid / max(total, 1))
    return _clamp01(cva), flags


def compute_trust_signals(
    session,
    user_id: int,
    *,
    days: int = TRUST_WINDOW_DAYS,
    verification_score: float = 0.0,
    as_of: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Compute ES / EC / CVA / IR and composite trust score."""
    until = as_of if as_of is not None else _utcnow_naive()
    if until.tzinfo is not None:
        until = until.astimezone(timezone.utc).replace(tzinfo=None)
    since = until - timedelta(days=int(days))

    # Use exactly N UTC calendar days, including the current partial day.
    engagement_start = until.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=int(days) - 1)
    daily = _daily_listen_counts(session, user_id, engagement_start, until)
    es = _engagement_stability(daily)

    activity = _activity_aggregates(session, user_id, since, until)
    economy = _economy_deltas(session, user_id, since, until)

    activity_vec = [
        float(activity["listens"]),
        float(activity["likes"]),
        float(activity["boosts"]),
        float(activity["uploads"]),
        float(activity["interactions"]),
    ]
    economy_vec = [
        abs(float(economy["mccc"])),
        abs(float(economy["fuel"])),
        abs(float(economy["gas"])),
    ]
    # pad economy vector for correlation proxy
    while len(economy_vec) < len(activity_vec):
        economy_vec.append(economy_vec[-1] if economy_vec else 0.0)
    ec = _pearson(activity_vec[:5], economy_vec[:5])

    ledger_flags: List[str] = []
    try:
        from blockchain_models import User
        from musicchain.economics.user_resource_distribution import (
            build_user_resource_distribution,
            ledger_wallet_coherence,
            membership_adjusted_wallet,
        )

        user = session.get(User, user_id)
        if user:
            wallet = {
                "itc": float(getattr(user, "itc_balance", 0) or 0),
                "mccc": float(getattr(user, "mccc_balance", 0) or 0),
                "fuel": float(getattr(user, "fuel_balance", 0) or 0),
                "gas": float(getattr(user, "gas_balance", 0) or 0),
            }
            wallet = membership_adjusted_wallet(wallet, user, until)
            dist = build_user_resource_distribution(session, trust_as_of=until)
            ledger_ec, ledger_flags = ledger_wallet_coherence(wallet, dist)
            ec = _clamp01(ec * 0.82 + ledger_ec * 0.18)
    except Exception as exc:
        logger.debug("ledger EC blend skipped: %s", exc)

    cva, anomaly_flags = _chain_alignment(session, user_id, since, until)
    if ledger_flags:
        anomaly_flags = list(anomaly_flags) + ledger_flags
    cva = _clamp01(cva + 0.12 * verification_score)

    listener_leg = float(activity["listens"] + activity["likes"] + activity["boosts"])
    creator_leg = float(
        activity["uploads"]
        + activity.get("interactions_received", 0)
        + activity.get("listens_received", 0) * 0.5
        + activity["interactions"] * 0.25
    )
    if listener_leg <= 0 and creator_leg <= 0:
        ir = 0.0
    else:
        ir = _clamp01(min(listener_leg, creator_leg) / max(listener_leg, creator_leg, 1.0))

    trust_score = (
        WEIGHT_ES * es
        + WEIGHT_EC * ec
        + WEIGHT_CVA * cva
        + WEIGHT_IR * ir
    )
    trust_score = _clamp01(trust_score * (0.88 + 0.12 * verification_score))

    tier = _classify_trust_tier(trust_score, es=es, ec=ec, cva=cva, ir=ir)

    return {
        "policy_version": TRUST_POLICY_VERSION,
        "window_days": days,
        "timestamp_start": since.isoformat(),
        "timestamp_end": until.isoformat(),
        "activity": activity,
        "economy": economy,
        "engagement_stability": round(es, 4),
        "engagement_active_days": sum(count > 0 for count in daily),
        "engagement_listening_events": int(sum(daily)),
        "economic_coherence": round(ec, 4),
        "chain_alignment": round(cva, 4),
        "interaction_reciprocity": round(ir, 4),
        "verification_score": round(verification_score, 4),
        "trust_score": round(trust_score, 4),
        "trust_tier": tier,
        "trust_tier_meta": TRUST_TIERS[tier],
        "anomaly_flags": anomaly_flags,
        "formula": (
            f"Trust = {WEIGHT_ES}·ES + {WEIGHT_EC}·EC + {WEIGHT_CVA}·CVA + {WEIGHT_IR}·IR "
            f"(× verification blend)"
        ),
    }


def _classify_trust_tier(
    trust_score: float,
    *,
    es: float,
    ec: float,
    cva: float,
    ir: float,
) -> int:
    if trust_score >= 0.75 and cva >= 0.80 and es >= 0.55:
        return 1
    if ir >= 0.45 and trust_score >= 0.50:
        return 2
    if trust_score < 0.40 or cva < 0.45 or ec < 0.30:
        return 4
    return 3


def _trust_block_hash(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


def ensure_user_trust_ledger_table(session=None) -> bool:
    """Create user_trust_ledger_block if missing (safe no-op when table exists)."""
    try:
        from extensions import db
        from blockchain_models import UserTrustLedgerBlock

        bind = session.get_bind() if session is not None else db.engine
        UserTrustLedgerBlock.__table__.create(bind=bind, checkfirst=True)
        return True
    except Exception as exc:
        logger.warning("TrustLedger table ensure failed: %s", exc)
        return False


def _load_trust_ledger_history(session, user_id: int, *, limit: int = 12) -> List[Dict[str, Any]]:
    try:
        from blockchain_models import UserTrustLedgerBlock

        rows = (
            session.query(UserTrustLedgerBlock)
            .filter_by(user_id=user_id)
            .order_by(UserTrustLedgerBlock.block_index.desc())
            .limit(limit + 1)
            .all()
        )
        history = [row.to_dict() for row in reversed(rows)]
        components = {
            "ES": "engagement_stability",
            "EC": "economic_coherence",
            "CVA": "chain_alignment",
            "IR": "interaction_reciprocity",
        }
        for previous, current in zip(history, history[1:]):
            current["component_deltas"] = {
                label: round(current[field] - previous[field], 4)
                for label, field in components.items()
            }
        return history[-limit:]
    except Exception as exc:
        logger.debug("TrustLedger history unavailable for user %s: %s", user_id, exc)
        return []


def build_user_trust_profile(session, user_id: int, *, persist: bool = True) -> Dict[str, Any]:
    """Full TrustLedger profile: triad roles + latest trust block."""
    from blockchain_models import User, UserI3Profile

    user = session.get(User, user_id)
    if not user:
        return {"error": "user_not_found", "user_id": user_id}

    ensure_user_trust_ledger_table(session)

    i3_profile = session.get(UserI3Profile, user_id)
    verification_score, verification_flags = compute_verification_score(user, i3_profile)
    triad = resolve_user_triad_roles(session, user_id)
    signals = compute_trust_signals(
        session,
        user_id,
        verification_score=verification_score,
    )

    prev_block = None
    persist_note = None
    try:
        from blockchain_models import UserTrustLedgerBlock

        prev_block = (
            session.query(UserTrustLedgerBlock)
            .filter_by(user_id=user_id)
            .order_by(UserTrustLedgerBlock.block_index.desc())
            .first()
        )
    except Exception as exc:
        persist = False
        persist_note = f"ledger_read_failed: {exc}"
        logger.warning("TrustLedger read skipped for user %s: %s", user_id, exc)
        try:
            session.rollback()
        except Exception:
            pass

    prev_trust = float(prev_block.trust_score or 0) if prev_block else None
    momentum = (
        round(signals["trust_score"] - prev_trust, 4)
        if prev_trust is not None
        else 0.0
    )
    signals["trust_momentum"] = momentum

    block_index = int(prev_block.block_index + 1) if prev_block else 0
    tier_meta = signals["trust_tier_meta"]
    block_payload = {
        "user_id": user_id,
        "block_index": block_index,
        **signals,
        "triad_roles": triad["roles"],
    }
    block_hash = _trust_block_hash(block_payload)
    previous_hash = prev_block.block_hash if prev_block else None

    ledger_block = None
    if persist:
        try:
            from blockchain_models import UserTrustLedgerBlock

            since = datetime.fromisoformat(signals["timestamp_start"])
            until = datetime.fromisoformat(signals["timestamp_end"])
            reuse = (
                prev_block is not None
                and prev_block.created_at
                and prev_block.created_at.date() == until.date()
            )
            if reuse:
                ledger_block = prev_block
            else:
                ledger_block = UserTrustLedgerBlock(
                    user_id=user_id,
                    block_index=block_index,
                    window_days=TRUST_WINDOW_DAYS,
                    timestamp_start=since,
                    timestamp_end=until,
                    listens=signals["activity"]["listens"],
                    likes=signals["activity"]["likes"],
                    boosts=signals["activity"]["boosts"],
                    uploads=signals["activity"]["uploads"],
                    interactions=signals["activity"]["interactions"],
                    delta_mccc=signals["economy"]["mccc"],
                    delta_fuel=signals["economy"]["fuel"],
                    delta_gas=signals["economy"]["gas"],
                    engagement_stability=signals["engagement_stability"],
                    economic_coherence=signals["economic_coherence"],
                    chain_alignment=signals["chain_alignment"],
                    interaction_reciprocity=signals["interaction_reciprocity"],
                    verification_score=verification_score,
                    trust_score=signals["trust_score"],
                    trust_momentum=momentum,
                    trust_tier=signals["trust_tier"],
                    trust_tier_label=tier_meta["label"],
                    triad_roles=triad["roles"],
                    anomaly_flags=signals["anomaly_flags"] + verification_flags,
                    block_hash=block_hash,
                    previous_hash=previous_hash,
                )
                session.add(ledger_block)
            session.flush()

            if i3_profile:
                i3_profile.trust_score = round(signals["trust_score"] * 10.0, 2)
                i3_profile.updated_at = _utcnow_naive()
        except Exception as exc:
            persist_note = persist_note or f"ledger_persist_failed: {exc}"
            logger.warning("TrustLedger persist skipped for user %s: %s", user_id, exc)
            try:
                session.rollback()
            except Exception:
                pass

    history = _load_trust_ledger_history(session, user_id)

    return {
        "user_id": user_id,
        "username": user.username,
        "triad": triad,
        "verification": {
            "score": verification_score,
            "flags": verification_flags,
            "email_verified": bool(user.email_verified),
            "identity_verified": bool(user.is_verified),
            "twofa_enabled": bool(user.twofa_enabled),
            "i3_state": i3_profile.state if i3_profile else None,
        },
        "trust": signals,
        "ledger_block": ledger_block.to_dict() if ledger_block else None,
        "ledger_history": history,
        "persist_note": persist_note,
        "layer": "TrustLedger",
        "window_days": TRUST_WINDOW_DAYS,
    }


__all__ = [
    "TRUST_WINDOW_DAYS",
    "TRUST_TIERS",
    "ROLE_ICONS",
    "compute_verification_score",
    "resolve_user_triad_roles",
    "compute_trust_signals",
    "ensure_user_trust_ledger_table",
    "build_user_trust_profile",
]
