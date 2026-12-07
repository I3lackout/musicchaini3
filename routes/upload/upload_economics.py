"""
Track upload resource economics — wallet, ledger, and scoreboard.

Upload converts FUEL → GAS per tier (TIER_UPLOAD_RULES). Mirrors interaction
economics: user balances are authoritative; MusicChainLog + TransactionModel
feed scoreboard / resource tracker.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from routes.helpers.helpers import safe_float

logger = logging.getLogger(__name__)


def resolve_upload_tier(user) -> Tuple[str, Dict[str, Any]]:
    from blockchain_models import TIER_UPLOAD_RULES, _tier_name_for_membership

    tier = _tier_name_for_membership(getattr(user, "badge", None))
    rules = TIER_UPLOAD_RULES.get(tier, TIER_UPLOAD_RULES["Iron"])
    return tier, rules


def build_upload_resource_deltas(tier_rules: Dict[str, Any]) -> Dict[str, float]:
    return {
        "pinteraction": float(tier_rules["pinteraction_balance"]),
        "tinteraction": float(tier_rules["tinteraction_balance"]),
        "fuel": -float(tier_rules["fuel_cost"]),
        "gas": float(tier_rules["gas_gain"]),
    }


def build_upload_cost_breakdown(tier_rules: Dict[str, Any], user_tier: str) -> Dict[str, Any]:
    return {
        "pia_paid": abs(float(tier_rules["pinteraction_balance"])),
        "tia_paid": abs(float(tier_rules["tinteraction_balance"])),
        "fuel_consumed": float(tier_rules["fuel_cost"]),
        "gas_received": float(tier_rules["gas_gain"]),
        "chain_fee": 0.0,
        "tier": user_tier,
    }


def apply_track_upload_economics(
    user,
    track_id: int,
    *,
    tier_rules: Dict[str, Any],
    user_tier: str,
    resource_deltas: Optional[Dict[str, float]] = None,
    cost_breakdown: Optional[Dict[str, Any]] = None,
) -> Dict[str, float]:
    """
    Debit FUEL, credit GAS, adjust PIA/TIA, and persist ledger rows.

    Caller must commit the session (often together with ActionBlock + enrich txs).
    """
    from extensions import db
    from blockchain_models import MusicChain, MusicChainLog, TransactionModel, User

    if resource_deltas is None:
        resource_deltas = build_upload_resource_deltas(tier_rules)
    if cost_breakdown is None:
        cost_breakdown = build_upload_cost_breakdown(tier_rules, user_tier)

    fuel_cost = float(tier_rules["fuel_cost"])
    gas_gain = float(tier_rules["gas_gain"])
    now = datetime.now(timezone.utc)

    uid = int(user.id)
    db_user = db.session.get(User, uid)
    if db_user is None:
        raise ValueError(f"User {uid} not found for upload economics")

    db_user.pinteraction_balance = int((db_user.pinteraction_balance or 0) + tier_rules["pinteraction_balance"])
    db_user.tinteraction_balance = int((db_user.tinteraction_balance or 0) + tier_rules["tinteraction_balance"])
    db_user.fuel_balance = safe_float(db_user.fuel_balance) - fuel_cost
    db_user.gas_balance = safe_float(db_user.gas_balance) + gas_gain

    musicchain = db.session.query(MusicChain).first()
    if musicchain is not None:
        musicchain.musicchain_balance_fuel = safe_float(musicchain.musicchain_balance_fuel) + fuel_cost

    db.session.add(
        MusicChainLog(
            user_id=uid,
            track_id=track_id,
            fuel_delta=fuel_cost,
            gas_delta=0.0,
            mccc_delta=0.0,
            itc_delta=0.0,
            reason="track_upload",
            timestamp=now,
        )
    )

    tx_row = TransactionModel(
        from_user=uid,
        to_user=uid,
        track_id=track_id,
        amount=0.0,
        tx_type="track_upload",
        user_id=uid,
        data=json.dumps(
            {
                "economic_layer": "creation",
                "resource_deltas": resource_deltas,
                "cost_breakdown": cost_breakdown,
                "tier": user_tier,
                "track_id": track_id,
            }
        ),
        timestamp=now.replace(tzinfo=None),
    )
    db.session.add(tx_row)
    db.session.flush()

    try:
        from musicchain.economics.event_store import emit_upload_layer_event

        emit_upload_layer_event(
            db.session,
            user_id=uid,
            track_id=int(track_id),
            fuel_delta=float(resource_deltas.get("fuel") or -fuel_cost),
            gas_delta=float(resource_deltas.get("gas") or gas_gain),
            mccc_delta=float(resource_deltas.get("mccc") or 0.0),
            tier=user_tier,
            source_id=f"upload:{track_id}",
            committed_at=now,
        )
    except Exception as exc:
        logger.debug("economic layer upload emit skipped: %s", exc)

    logger.info(
        "Upload economics user_id=%s track_id=%s fuel=%.8f gas=%.8f tier=%s",
        uid,
        track_id,
        -fuel_cost,
        gas_gain,
        user_tier,
    )
    return resource_deltas


def append_action_block_to_pentapool(action_block) -> None:
    """Best-effort pentapool mirror (same as ActionBlockFactory.commit_action_block)."""
    try:
        from flask import current_app

        blockchain = getattr(current_app, "blockchain", None)
        if not blockchain or not hasattr(blockchain, "pentapool"):
            return
        blockchain.pentapool.setdefault("actions", [])
        blockchain.pentapool["actions"].append(
            {
                "type": "action_block",
                "action_type": action_block.action_type,
                "action_id": action_block.id,
                "actor_user_id": action_block.actor_user_id,
                "target_user_id": action_block.target_user_id,
                "payload": action_block.payload_json,
                "created_at": action_block.created_at.isoformat() if action_block.created_at else None,
                "confirmation_hash": action_block.confirmation_hash,
                "block_hash": action_block.block_hash,
                "prev_hash": action_block.prev_hash,
                "block_number": action_block.block_number,
            }
        )
    except Exception as exc:
        logger.warning("Pentapool append failed for upload ActionBlock: %s", exc)
