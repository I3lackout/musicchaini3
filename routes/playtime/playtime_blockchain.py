"""Record track listening playtime on the I3 blockchain (BlockModel + pentapool)."""
import json
import logging
from datetime import datetime
from uuid import uuid4

from flask import current_app

from extensions import db
from blockchain_models import (
    TransactionModel,
    BlockModel as _BlockModel,
)
from blockchain_base import BlockchainBlock
from routes.helpers.blockchain_helpers import safe_get_hash, get_previous_hash_from_chain
from routes.helpers.helpers_complete import safe_commit, format_resource
from musicchain.core.listen_triad import build_listen_triad, build_mccc_genealogy_metadata
from musicchain.economics.layer_ledger import EconomicLayer

logger = logging.getLogger(__name__)

try:
    from i3_blockchain_pipeline import process_mined_pentablock
except ImportError:
    process_mined_pentablock = None


def _triad_common_data(triad) -> dict:
    base = triad.to_chain_dict()
    base["emoji_triad"] = "🔺"
    return base


def _tx_layer_tag(tx_type: str) -> str:
    if tx_type == "listen_chain":
        return EconomicLayer.SETTLEMENT.value
    if tx_type in ("listen_listener", "listen_creator", "listen_summary"):
        return EconomicLayer.RUNTIME_TFPS.value
    return EconomicLayer.RUNTIME_TFPS.value


def _build_listening_transactions(
    *,
    track,
    listener,
    track_owner,
    commit_seconds: float,
    rewards_flat: dict,
    rewards_formatted_flat: dict,
    tx_timestamp: datetime,
    listener_is_founding: bool = False,
    event_id=None,
):
    """Build listener/creator/chain/summary TransactionModel rows for a play commit."""
    triad = build_listen_triad(
        track_id=track.id,
        listener_id=listener.id,
        creator_id=track_owner.id,
        seconds=commit_seconds,
        rewards_flat=rewards_flat,
        listener_is_founding=listener_is_founding,
        event_id=event_id,
    )
    triad_data = _triad_common_data(triad)
    txs = []

    listener_tx = TransactionModel(
        from_user=None,
        to_user=listener.id,
        track_id=track.id,
        amount=rewards_flat["listener_mccc"],
        tx_type="listen_listener",
        user_id=listener.id,
        block_id=None,
        data=json.dumps({
            **triad_data,
            "economic_layer": _tx_layer_tag("listen_listener"),
            "leg": "activist",
            "listener_fuel": rewards_flat["listener_fuel"],
            "listener_gas": rewards_flat["listener_gas"],
            "listener_mccc": rewards_flat["listener_mccc"],
            "listener_fuel_fmt": rewards_formatted_flat["listener_fuel"],
            "listener_gas_fmt": rewards_formatted_flat["listener_gas"],
            "listener_mccc_fmt": rewards_formatted_flat["listener_mccc"],
            "emoji": "🎧",
            "track_id": track.id,
            "playtime_seconds": commit_seconds,
            "playtime_seconds_fmt": format_resource(commit_seconds),
        }),
        timestamp=tx_timestamp,
    )
    txs.append(listener_tx)

    creator_tx = TransactionModel(
        from_user=None,
        to_user=track_owner.id,
        track_id=track.id,
        amount=rewards_flat["creator_mccc"],
        tx_type="listen_creator",
        user_id=track_owner.id,
        block_id=None,
        data=json.dumps({
            **triad_data,
            "economic_layer": _tx_layer_tag("listen_creator"),
            "leg": "creator",
            "creator_fuel": rewards_flat["creator_fuel"],
            "creator_gas": rewards_flat["creator_gas"],
            "creator_mccc": rewards_flat["creator_mccc"],
            "creator_fuel_fmt": rewards_formatted_flat["creator_fuel"],
            "creator_gas_fmt": rewards_formatted_flat["creator_gas"],
            "creator_mccc_fmt": rewards_formatted_flat["creator_mccc"],
            "emoji": "🔥",
            "track_id": track.id,
            "playtime_seconds": commit_seconds,
            "playtime_seconds_fmt": format_resource(commit_seconds),
        }),
        timestamp=tx_timestamp,
    )
    txs.append(creator_tx)

    chain_tx = TransactionModel(
        from_user=None,
        to_user=None,
        track_id=track.id,
        amount=rewards_flat["chain_mccc"],
        tx_type="listen_chain",
        user_id=None,
        block_id=None,
        data=json.dumps({
            **triad_data,
            "economic_layer": _tx_layer_tag("listen_chain"),
            "leg": "bridge",
            "chain_fuel": rewards_flat["chain_fuel"],
            "chain_gas": rewards_flat["chain_gas"],
            "chain_mccc": rewards_flat["chain_mccc"],
            "chain_fuel_fmt": rewards_formatted_flat["chain_fuel"],
            "chain_gas_fmt": rewards_formatted_flat["chain_gas"],
            "chain_mccc_fmt": rewards_formatted_flat["chain_mccc"],
            "emoji": "🔗",
            "track_id": track.id,
            "playtime_seconds": commit_seconds,
            "playtime_seconds_fmt": format_resource(commit_seconds),
        }),
        timestamp=tx_timestamp,
    )
    txs.append(chain_tx)

    listener_mccc = rewards_flat["listener_mccc"]
    creator_mccc = rewards_flat["creator_mccc"]
    chain_mccc = rewards_flat["chain_mccc"]
    listener_fuel = rewards_flat["listener_fuel"]
    creator_fuel = rewards_flat["creator_fuel"]
    chain_fuel = rewards_flat["chain_fuel"]
    listener_gas = rewards_flat["listener_gas"]
    creator_gas = rewards_flat["creator_gas"]
    chain_gas = rewards_flat["chain_gas"]

    total_mccc_value = listener_mccc + creator_mccc + chain_mccc
    total_fuel_value = listener_fuel + creator_fuel + chain_fuel
    total_gas_value = listener_gas + creator_gas + chain_gas

    summary_payload = {
        **triad_data,
        "economic_layer": _tx_layer_tag("listen_summary"),
        "track_id": track.id,
        "listener_id": listener.id,
        "creator_id": track_owner.id,
        "delta_playtime": commit_seconds,
        "listener_mccc": listener_mccc,
        "creator_mccc": creator_mccc,
        "chain_mccc": chain_mccc,
        "listener_fuel": listener_fuel,
        "creator_fuel": creator_fuel,
        "chain_fuel": chain_fuel,
        "listener_gas": listener_gas,
        "creator_gas": creator_gas,
        "chain_gas": chain_gas,
        "McCC": total_mccc_value,
        "FUEL": total_fuel_value,
        "GAS": total_gas_value,
        "total_mccc": total_mccc_value,
        "total_fuel": total_fuel_value,
        "total_gas": total_gas_value,
        "emoji": "📊",
        "type": "listen_summary",
        "tx_type_alias": "listen_triad",
        "timestamp": tx_timestamp.isoformat(),
        "delta_playtime_fmt": format_resource(commit_seconds),
        "genealogy": build_mccc_genealogy_metadata(triad),
    }
    summary_payload["formatted"] = {
        "listener_mccc": rewards_formatted_flat["listener_mccc"],
        "creator_mccc": rewards_formatted_flat["creator_mccc"],
        "chain_mccc": rewards_formatted_flat["chain_mccc"],
        "listener_fuel": rewards_formatted_flat["listener_fuel"],
        "creator_fuel": rewards_formatted_flat["creator_fuel"],
        "chain_fuel": rewards_formatted_flat["chain_fuel"],
        "listener_gas": rewards_formatted_flat["listener_gas"],
        "creator_gas": rewards_formatted_flat["creator_gas"],
        "chain_gas": rewards_formatted_flat["chain_gas"],
        "McCC": format_resource(summary_payload["McCC"]),
        "FUEL": format_resource(summary_payload["FUEL"]),
        "GAS": format_resource(summary_payload["GAS"]),
        "total_mccc": format_resource(summary_payload["total_mccc"]),
        "total_fuel": format_resource(summary_payload["total_fuel"]),
        "total_gas": format_resource(summary_payload["total_gas"]),
    }

    summary_tx = TransactionModel(
        from_user=None,
        to_user=None,
        track_id=track.id,
        amount=summary_payload["McCC"],
        tx_type="listen_summary",
        user_id=listener.id,
        block_id=None,
        data=json.dumps(summary_payload),
        timestamp=tx_timestamp,
    )
    txs.append(summary_tx)

    return txs, summary_payload, triad


def record_listening_blockchain(
    *,
    track,
    listener,
    track_owner,
    commit_seconds: float,
    rewards_flat: dict,
    rewards_formatted_flat: dict,
    economic_snapshot: dict = None,
    listener_is_founding: bool = False,
    event_id=None,
):
    """
    Persist a listenings BlockModel + TransactionModels and append to pentapool.

    Returns:
        (block_model, chain_block, pentapool_size, summary_payload) or (None, None, 0, None)
    """
    blockchain = getattr(current_app, "blockchain", None)
    tx_timestamp = datetime.utcnow()
    txs, summary_payload, triad = _build_listening_transactions(
        track=track,
        listener=listener,
        track_owner=track_owner,
        commit_seconds=commit_seconds,
        rewards_flat=rewards_flat,
        rewards_formatted_flat=rewards_formatted_flat,
        tx_timestamp=tx_timestamp,
        listener_is_founding=listener_is_founding,
        event_id=event_id,
    )
    if economic_snapshot:
        summary_tx = next((tx for tx in txs if tx.tx_type == "listen_summary"), None)
        if summary_tx:
            try:
                summary_data = json.loads(summary_tx.data or "{}") if isinstance(summary_tx.data, str) else dict(summary_tx.data or {})
            except (TypeError, ValueError):
                summary_data = {}
            summary_data["membership_economics_snapshot"] = economic_snapshot
            summary_tx.data = json.dumps(summary_data, default=str)
            summary_payload["membership_economics_snapshot"] = economic_snapshot
    block_model = None
    new_block = None
    pentapool_size = 0

    block_transactions = [(tx.to_dict() if hasattr(tx, "to_dict") else tx) for tx in txs]

    def _block_field(block, name, default=0):
        if block is None:
            return default
        if isinstance(block, dict):
            return block.get(name, default)
        return getattr(block, name, default)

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

            last_proof = _block_field(last_block, "proof", 0)
            chain_index = int(_block_field(last_block, "index", 0) or 0) + 1

            new_block = BlockchainBlock(
                index=chain_index,
                timestamp=tx_timestamp,
                transactions=block_transactions,
                previous_hash=previous_hash,
                proof=blockchain.proof_of_work(last_proof),
                block_type="listenings",
                creator_id=listener.id,
            )
            new_block.hash = new_block.compute_hash()
            blockchain.add_block(new_block)

            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            new_index = (latest_db_block.index + 1) if latest_db_block else 1

            block_model = _BlockModel(
                index=new_index,
                timestamp=new_block.timestamp,
                previous_hash=new_block.previous_hash,
                proof=str(new_block.proof),
                block_type="listenings",
                pentablock_type="PENTABLOCK_LISTENINGS",
                is_pentablock=True,
                is_mined=True,
                creator_id=new_block.creator_id,
                committed_playtime=float(commit_seconds),
                playtime_contributed=float(commit_seconds),
                playtime_rounded=int(round(float(commit_seconds))),
                track_id=track.id,
                user_id=listener.id,
                hash=safe_get_hash(new_block),
                data=json.dumps(new_block.to_dict(), default=str),
            )
            db.session.add(block_model)
            db.session.flush()

            for tx in txs:
                tx.block_id = block_model.id
            db.session.add_all(txs)

            new_block.transactions = block_transactions
            block_model.data = json.dumps(new_block.to_dict(), default=str)
            safe_commit(db.session)

            # Block already persisted — do not also queue pentapool (avoids duplicate mining).
            pentapool_size = len(txs)

            logger.info(
                "Listening blockchain commit | track=%s | listener=%s | block_index=%s | txs=%d",
                track.id,
                listener.id,
                block_model.index,
                len(txs),
            )
        except Exception as chain_exc:
            logger.exception("Listening blockchain pipeline failure: %s", chain_exc)
            block_model = None
            new_block = None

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
            block_type="listenings",
            pentablock_type="PENTABLOCK_LISTENINGS",
            is_pentablock=True,
            is_mined=True,
            creator_id=listener.id,
            committed_playtime=float(commit_seconds),
            playtime_contributed=float(commit_seconds),
            playtime_rounded=int(round(float(commit_seconds))),
            track_id=track.id,
            user_id=listener.id,
            hash=str(uuid4()),
            data=json.dumps({
                "transactions": block_transactions,
                "previous_hash": previous_hash,
                "fallback": True,
                "playtime_seconds": float(commit_seconds),
            }, default=str),
        )
        db.session.add(block_model)
        db.session.flush()
        for tx in txs:
            tx.block_id = block_model.id
        db.session.add_all(txs)
        safe_commit(db.session)
        logger.info(
            "Listening fallback block created | track=%s | db_index=%s",
            track.id,
            block_model.index,
        )

    if blockchain and hasattr(blockchain, "try_auto_mine"):
        try:
            mined_block = blockchain.try_auto_mine()
            if mined_block and process_mined_pentablock:
                process_mined_pentablock(mined_block)
        except Exception as auto_exc:
            logger.exception("Auto-mine after listening failed: %s", auto_exc)

    return block_model, new_block, pentapool_size, summary_payload, triad
