"""MusicChain Option A settlement:
- Resource purchases: 33% off-chain burn into MusicChain + I3SubBlock/Pentablock pipeline;
  67% directly into MusicChainOnchainTreasury (reserved on-chain, NOT fed into ITC subblocks).
- Money/Fiat purchases: 100% into MusicChain.musicchain_balance_money (0% burn) + 0-token audit shop pentablock.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

RESOURCE_BURN_SHARE = 0.33


def _utcnow_naive(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if now.tzinfo is not None:
        return now.astimezone(timezone.utc).replace(tzinfo=None)
    return now


def settle_resource_payment_into_musicchain(
    session,
    *,
    resource_key: str,
    total_cost: float,
    sku: str,
    user_id: int | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Split a resource purchase (Option A):
    - 33% off-chain burn into MusicChain (+ MusicChainLog), also feeding Pentablock/I3SubBlock pipeline
    - 67% into MusicChainOnchainTreasury (held on-chain, excluded from ITC subblock pipeline)
    """
    res_key = str(resource_key or "").strip().lower()
    total = round(float(total_cost or 0.0), 4)
    burned = round(total * RESOURCE_BURN_SHARE, 4)
    onchain_treasury = round(total - burned, 4)
    now_naive = _utcnow_naive(now)

    split = {
        "burn_pct": 33,
        "onchain_treasury_pct": 67,
        "treasury_pct": 67,
        "resource": res_key,
        "total_cost": total,
        "burned_amount": burned,
        "onchain_treasury_amount": onchain_treasury,
        "treasury_amount": onchain_treasury,
    }

    # 1. Off-chain burn leg (33%) -> MusicChain + MusicChainLog
    try:
        from blockchain_models import MusicChain, MusicChainLog

        with session.begin_nested():
            mc = session.query(MusicChain).first()
            if mc is not None:
                pool_attr = f"musicchain_balance_{res_key}"
                burn_attr = f"burned_{res_key}"
                if hasattr(mc, pool_attr):
                    curr_pool = float(getattr(mc, pool_attr, 0.0) or 0.0)
                    setattr(mc, pool_attr, round(curr_pool + burned, 8))
                if hasattr(mc, burn_attr):
                    curr_burn = float(getattr(mc, burn_attr, 0.0) or 0.0)
                    setattr(mc, burn_attr, round(curr_burn + burned, 8))
                if hasattr(mc, "burned_total"):
                    curr_total_burn = float(getattr(mc, "burned_total", 0.0) or 0.0)
                    setattr(mc, "burned_total", round(curr_total_burn + burned, 8))
                mc.last_updated = now_naive
                mc.notes = (
                    f"Eco purchase {sku} ({res_key.upper()}): "
                    f"33% off-chain burn ({burned}) / 67% on-chain treasury ({onchain_treasury})"
                )

        with session.begin_nested():
            session.add(
                MusicChainLog(
                    user_id=user_id,
                    timestamp=now_naive,
                    reason="burned_eco_purchase",
                    mccc_delta=Decimal(str(burned)) if res_key == "mccc" else Decimal("0"),
                    fuel_delta=Decimal(str(burned)) if res_key == "fuel" else Decimal("0"),
                    gas_delta=Decimal(str(burned)) if res_key == "gas" else Decimal("0"),
                    data=json.dumps({"sku": sku, "resource": res_key, "burned": burned, "onchain_treasury": onchain_treasury}),
                )
            )
    except Exception:
        pass

    # 2. On-chain treasury leg (67%) -> MusicChainOnchainTreasury
    try:
        from blockchain_models import MusicChainOnchainTreasury

        bind = session.get_bind()
        if bind is not None:
            MusicChainOnchainTreasury.__table__.create(bind=bind, checkfirst=True)
        with session.begin_nested():
            onchain = session.query(MusicChainOnchainTreasury).order_by(MusicChainOnchainTreasury.id.asc()).first()
            if onchain is None:
                onchain = MusicChainOnchainTreasury()
                session.add(onchain)
                session.flush()
            onchain_attr = f"balance_{res_key}"
            if hasattr(onchain, onchain_attr):
                curr_bal = Decimal(str(getattr(onchain, onchain_attr, 0) or 0))
                setattr(onchain, onchain_attr, curr_bal + Decimal(str(onchain_treasury)))
                onchain.updated_at = now_naive
    except Exception:
        pass

    return split


def settle_money_payment_into_musicchain(
    session,
    *,
    order,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Credit 100% of money/fiat order value to MusicChain treasury (no burn on money)."""
    amount_eur = round((int(getattr(order, "amount_minor", 0) or 0)) / 100.0, 2)
    settlement = {
        "burn_pct": 0,
        "burned_amount": 0.0,
        "treasury_eur": amount_eur,
        "currency": str(getattr(order, "currency", "EUR") or "EUR"),
    }

    try:
        from blockchain_models import MusicChain

        with session.begin_nested():
            mc = session.query(MusicChain).first()
            if mc is not None:
                curr_money = float(getattr(mc, "musicchain_balance_money", 0.0) or 0.0)
                setattr(mc, "musicchain_balance_money", round(curr_money + amount_eur, 4))
                mc.last_updated = _utcnow_naive(now)
                mc.notes = f"Eco fiat treasury credit {order.reference}: EUR {amount_eur:.2f}"
    except Exception:
        pass

    return settlement


def record_eco_shop_pentablock(
    session,
    *,
    order,
    product,
    payment_mode: str,
    burn_split: dict[str, Any] | None = None,
    treasury_settlement: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Create a legacy-compatible shop BlockModel + TransactionModel + I3SubBlock.

    Option A: only the 33% burned portion of a resource purchase feeds I3SubBlock /
    process_mined_pentablock; the 67% on-chain treasury allocation stays out of subblocks.
    Money purchases emit a 0-resource audit shop pentablock.
    """
    now_naive = _utcnow_naive(now)
    snapshot = getattr(order, "pricing_snapshot", None) or {}
    payload = getattr(product, "fulfillment_json", None) or {}
    resources_granted = payload.get("resources") or {}

    res_key = str((burn_split or {}).get("resource") or snapshot.get("resource") or "").lower()
    burned_amount = float((burn_split or {}).get("burned_amount") or 0.0)
    mc_pipeline = burned_amount if res_key == "mccc" else 0.0
    fuel_pipeline = burned_amount if res_key == "fuel" else 0.0
    gas_pipeline = burned_amount if res_key == "gas" else 0.0
    tx_amount = burned_amount if res_key else round((int(getattr(order, "amount_minor", 0) or 0)) / 100.0, 2)

    tx_meta = {
        "source": "eco_shop",
        "order_reference": order.reference,
        "sku": product.sku,
        "product_name": product.name,
        "payment_mode": payment_mode,
        "from_user_display": f"user:{order.user_id}",
        "McCC": mc_pipeline,
        "FUEL": fuel_pipeline,
        "GAS": gas_pipeline,
        "burn_split": burn_split or {},
        "treasury": treasury_settlement or {},
        "timestamp": now_naive.isoformat(),
    }

    try:
        from blockchain_models import BlockModel, TransactionModel, User

        with session.begin_nested():
            latest_block = session.query(BlockModel).order_by(BlockModel.index.desc()).first()
            new_index = int(latest_block.index) + 1 if latest_block is not None else 1
            prev_hash = (latest_block.hash if latest_block is not None and latest_block.hash else "0")[:64]

            tx_id = f"eco_{order.reference}_{uuid4().hex[:8]}"
            block_payload = {
                "index": new_index,
                "timestamp": now_naive.isoformat(),
                "block_type": "shop",
                "pentablock_type": "ECO_SHOP_PURCHASE",
                "transactions": [
                    {
                        "tx_id": tx_id,
                        "tx_type": "eco_shop_purchase",
                        "user_id": order.user_id,
                        "amount": tx_amount,
                        "data": tx_meta,
                    }
                ],
                "previous_hash": prev_hash,
            }
            block_hash = hashlib.sha256(
                json.dumps(block_payload, sort_keys=True, default=str).encode("utf-8")
            ).hexdigest()

            creator_exists = session.get(User, order.user_id) is not None
            fk_user_id = order.user_id if creator_exists else None

            block_model = BlockModel(
                index=new_index,
                timestamp=now_naive,
                previous_hash=prev_hash,
                proof="eco-shop-pentablock",
                hash=block_hash,
                block_type="shop",
                pentablock_type="ECO_SHOP_PURCHASE",
                is_pentablock=True,
                creator_id=fk_user_id,
                user_id=fk_user_id,
                data=json.dumps(block_payload, default=str),
            )
            session.add(block_model)
            session.flush()

            tx_model = TransactionModel(
                from_user=fk_user_id,
                to_user=None,
                track_id=snapshot.get("track_id"),
                amount=tx_amount,
                tx_type="eco_shop_purchase",
                timestamp=now_naive,
                tx_id=tx_id,
                data=json.dumps(tx_meta, default=str),
                user_id=order.user_id,
                block_id=block_model.id,
            )
            session.add(tx_model)

            subblock_id = None
            try:
                from i3_blockchain_pipeline import I3SubBlock

                with session.begin_nested():
                    subblock = I3SubBlock(
                        pentablock_id=block_model.id,
                        mc_used=mc_pipeline,
                        fuel_used=fuel_pipeline,
                        gas_used=gas_pipeline,
                        meta={
                            "user_id": order.user_id,
                            "bundle_name": product.name,
                            "sku": product.sku,
                            "order_reference": order.reference,
                            "timestamp": now_naive.isoformat(),
                            "PIA": float(resources_granted.get("pinteractions", 0) or 0),
                            "TIA": float(resources_granted.get("tinteractions", 0) or 0),
                            "source": "eco_shop",
                            "payment_mode": payment_mode,
                            "burn_split": burn_split or {},
                            "treasury": treasury_settlement or {},
                            "linked_block_id": block_model.id,
                        },
                    )
                    session.add(subblock)
                    session.flush()
                    subblock_id = subblock.id
            except Exception:
                subblock_id = None

            try:
                from flask import current_app
                from i3_blockchain_pipeline import process_mined_pentablock

                if current_app:
                    process_mined_pentablock(block_model)
            except Exception:
                pass

            return {
                "block_id": block_model.id,
                "block_index": block_model.index,
                "block_hash": block_model.hash,
                "tx_id": tx_id,
                "i3_subblock_id": subblock_id,
                "pipeline_resources": {
                    "mccc": mc_pipeline,
                    "fuel": fuel_pipeline,
                    "gas": gas_pipeline,
                },
            }
    except Exception:
        return None
