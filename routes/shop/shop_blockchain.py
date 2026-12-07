"""Record shop bundle purchases on the I3 blockchain (BlockModel + pentapool)."""
import json
import logging
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from flask import current_app

from extensions import db
from blockchain_models import BlockModel as _BlockModel, BlockchainBlock
from routes.helpers.blockchain_helpers import safe_get_hash, get_previous_hash_from_chain

logger = logging.getLogger(__name__)

try:
    from i3_blockchain_pipeline import I3SubBlock, process_mined_pentablock
except ImportError:
    I3SubBlock = None
    process_mined_pentablock = None


def record_shop_blockchain(tx, creator_user_id, bundle, bundle_name):
    """
    Create a shop block, attach block_id to tx, and optionally feed I3SubBlock pipeline.
    Must run before tx is added to the session (production DB requires block_id NOT NULL).
    """
    if tx is None:
        return None

    blockchain = getattr(current_app, "blockchain", None)
    block_model = None
    tx_timestamp = tx.timestamp or datetime.utcnow()

    try:
        tx_payload = json.loads(tx.data) if isinstance(tx.data, str) else dict(tx.data or {})
    except (TypeError, ValueError):
        tx_payload = {}
    tx_payload.setdefault("emoji", "🛒")
    block_transactions = [tx.to_dict() if hasattr(tx, "to_dict") else tx_payload]

    if blockchain:
        try:
            try:
                previous_hash = get_previous_hash_from_chain(blockchain, db.session)
            except ValueError:
                previous_hash = "0"

            try:
                last_block = blockchain.get_last_block()
            except IndexError:
                last_block = None

            last_proof = last_block.proof if last_block else 0
            chain_index = (last_block.index + 1) if last_block else 1

            new_block = BlockchainBlock(
                index=chain_index,
                timestamp=tx_timestamp,
                transactions=block_transactions,
                previous_hash=previous_hash,
                proof=blockchain.proof_of_work(last_proof),
                block_type="shop",
                creator_id=creator_user_id,
            )
            new_block.hash = new_block.compute_hash()
            blockchain.add_block(new_block)

            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            new_index = (latest_db_block.index + 1) if latest_db_block else 1

            block_model = _BlockModel(
                index=new_index,
                timestamp=new_block.timestamp,
                previous_hash=new_block.previous_hash,
                proof=new_block.proof,
                block_type=new_block.block_type,
                creator_id=new_block.creator_id,
                hash=safe_get_hash(new_block),
                data=json.dumps(new_block.to_dict()),
            )
            db.session.add(block_model)
            db.session.flush()

            tx.block_id = block_model.id
            db.session.add(tx)

            if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                blockchain.pentapool = {
                    "listenings": [],
                    "interactions": [],
                    "generations": [],
                    "trades": [],
                    "shop": [],
                    "advertising": [],
                    "live_sessions": [],
                }
            blockchain.pentapool.setdefault("shop", [])
            blockchain.pentapool["shop"].append(block_transactions[0])

            logger.info(
                "Shop blockchain commit | creator=%s | block_index=%s | bundle=%s",
                creator_user_id,
                block_model.index,
                bundle_name,
            )
        except Exception as chain_exc:
            logger.exception("Shop blockchain pipeline failure: %s", chain_exc)
            block_model = None

    if block_model is None:
        latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
        fallback_index = (latest_db_block.index + 1) if latest_db_block else 1
        try:
            previous_hash = get_previous_hash_from_chain(blockchain, db.session)
        except (ValueError, TypeError):
            previous_hash = "0"

        block_model = _BlockModel(
            index=fallback_index,
            timestamp=tx_timestamp,
            previous_hash=previous_hash,
            proof="0",
            block_type="shop",
            creator_id=creator_user_id,
            hash=str(uuid4()),
            data=json.dumps({
                "transactions": [tx_payload],
                "previous_hash": previous_hash,
                "fallback": True,
            }),
        )
        db.session.add(block_model)
        db.session.flush()
        tx.block_id = block_model.id
        db.session.add(tx)
        logger.info(
            "Shop fallback block created | creator=%s | db_index=%s | bundle=%s",
            creator_user_id,
            block_model.index,
            bundle_name,
        )

    if blockchain and hasattr(blockchain, "try_auto_mine"):
        try:
            blockchain.try_auto_mine()
        except Exception as auto_exc:
            logger.exception("Auto-mine after shop purchase failed: %s", auto_exc)

    _feed_shop_i3_pipeline(block_model, bundle, bundle_name, creator_user_id)
    return block_model


def _feed_shop_i3_pipeline(block_model, bundle, bundle_name, user_id):
    if not block_model or I3SubBlock is None:
        return

    total_mccc = bundle.get("mccc_balance", 0) or 0
    total_fuel = bundle.get("fuel_balance", 0) or 0
    total_gas = bundle.get("gas_balance", 0) or 0
    if total_mccc <= 0 and total_fuel <= 0 and total_gas <= 0:
        return

    try:
        i3_subblock = I3SubBlock(
            pentablock_id=block_model.id,
            mc_used=Decimal(str(total_mccc)),
            fuel_used=Decimal(str(total_fuel)),
            gas_used=Decimal(str(total_gas)),
            meta={
                "user_id": user_id,
                "bundle_name": bundle_name,
                "timestamp": datetime.utcnow().isoformat(),
                "PIA": bundle.get("pinteractions", 0),
                "TIA": bundle.get("tinteractions", 0),
                "source": "shop",
                "linked_block_id": block_model.id,
            },
        )
        db.session.add(i3_subblock)
        db.session.flush()
        if process_mined_pentablock:
            process_mined_pentablock(block_model)
    except Exception as exc:
        logger.exception("Failed to feed shop purchase into i3 pipeline: %s", exc)
