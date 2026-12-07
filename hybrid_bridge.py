# musicchaini3/ix3/hybrid_bridge.py
import hashlib
import json
import logging
import secrets
import time
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from typing import Optional

from flask import current_app
from sqlalchemy import case, func

from extensions import db
from hybrid_bridge_models import (
    BridgeTransaction,
    IX3ConsensusEvent,
    IX3ConsensusNode,
    IX3RuleSet,
    IX3SmartContract,
    IX3TunnelExchange,
    IX3ChunkTracker,
    IX3ChunkRecord,
    IX3SwapLog,
    IX3ChunkAuditLog,
)
from blockchain_models import User, MusicChainLog, MusicChain, MusicChainOnchainTreasury, BlockModel as _BlockModel, TransactionModel  # MusicChainLog now using stub class
from blockchain_models_onchain import (
    UserActiveChainBlock,
    UserPassiveChainBlock,
    MusicChainGlobalBlock,
)
from i3_blockchain_pipeline import (
    SUBBLOCK_REQUIREMENTS,
    iThreeBlock_REQUIREMENTS,
    ITC_SUBBLOCKS_PER_BLOCK,
    ITC_BLOCKS_PER_MAIN_BLOCK,
    i3_resource_pool,
    get_main_block_progress,
)
from ix3_sim import log_event, show_log
from sqlalchemy.exc import (
    SQLAlchemyError,
    OperationalError,
    InternalError,
    IntegrityError,
)

logger = logging.getLogger(__name__)

MCCC_PER_ITC = iThreeBlock_REQUIREMENTS["McCC"]
FUEL_PER_ITC = iThreeBlock_REQUIREMENTS["FUEL"]
GAS_PER_ITC = iThreeBlock_REQUIREMENTS["GAS"]
IX3_ENTRY_FEE_RATE = Decimal("0.01")  # 1% contribution into the bridge pool
IX3_ITC_FEE_RATE = Decimal("0.0025")  # 0.25% of ITC routed back into McCC
IX3_MIN_CONVERT_MCCC = Decimal("7")
IX3_ITC_EUR_VALUE = Decimal("1862.03")
FUEL_PER_MCCC_RATIO = FUEL_PER_ITC / MCCC_PER_ITC
GAS_PER_MCCC_RATIO = GAS_PER_ITC / MCCC_PER_ITC
IX3_DECIMAL_STEP = Decimal("0.0000001")
IX3_CRYPTO_PRICES_EUR = {
    "BTC": Decimal("62000"),
    "ETH": Decimal("3200"),
    "SOL": Decimal("150"),
    "USDT": Decimal("1"),
    "USDC": Decimal("1"),
}
IX3_ACTIVIST_CHUNK_TARGET = 13000
IX3_ARTIST_CHUNK_TARGET = 31000
IX3_CHAIN_CHUNK_TARGET = 103000
STACKING_TIERS = [
    {"label": "Spark", "threshold": Decimal("5"), "bonus": "+0.5% passive yield"},
    {"label": "Pulse", "threshold": Decimal("25"), "bonus": "+1.5% swap efficiency"},
    {"label": "Flux", "threshold": Decimal("75"), "bonus": "+3% live flow rewards"},
    {"label": "Nexus", "threshold": Decimal("150"), "bonus": "+5% governance sway"},
]


def _d(value) -> Decimal:
    return Decimal(str(value or 0))


def _q(value: Decimal) -> Decimal:
    if not isinstance(value, Decimal):
        value = _d(value)
    return value.quantize(IX3_DECIMAL_STEP, rounding=ROUND_HALF_UP)


def _push_pool(mc=0, fuel=0, gas=0):
    if mc:
        i3_resource_pool["McCC"] += _d(mc)
    if fuel:
        i3_resource_pool["FUEL"] += _d(fuel)
    if gas:
        i3_resource_pool["GAS"] += _d(gas)


def _log_musicchain_entry(user_id, mccc_delta, fuel_delta, gas_delta, itc_delta, reason, payload):
    entry = MusicChainLog(
        user_id=user_id,
        track_id=None,
        mccc_delta=float(mccc_delta or 0),
        fuel_delta=float(fuel_delta or 0),
        gas_delta=float(gas_delta or 0),
        itc_delta=float(itc_delta or 0),
        timestamp=datetime.utcnow(),
        reason=reason,
        data=json.dumps(payload, default=str),
    )
    db.session.add(entry)


def _get_musicchain_account(lock: bool = False):
    query = MusicChain.query.order_by(MusicChain.id.asc())
    if lock:
        query = query.with_for_update()
    musicchain = query.first()
    if not musicchain:
        musicchain = MusicChain(id=1)
        db.session.add(musicchain)
        db.session.flush()
    return musicchain


def _treasury_itc_available(musicchain) -> Decimal:
    return _d(getattr(musicchain, "musicchain_balance_itc", 0) or 0)


def _debit_treasury_itc(musicchain, itc_amount: Decimal) -> Decimal:
    """Pull ITC from MusicChain treasury when a user acquires ITC."""
    itc_amount = _d(itc_amount)
    if itc_amount <= 0:
        return _treasury_itc_available(musicchain)
    available = _treasury_itc_available(musicchain)
    if available < itc_amount:
        raise ValueError(
            f"Not enough ITC available in MusicChain reserves ({_decimal_str(available)} ITC remaining)."
        )
    remaining = available - itc_amount
    musicchain.musicchain_balance_itc = float(remaining)
    activated = _d(getattr(musicchain, "musicchain_activated_itc", 0) or 0)
    musicchain.musicchain_activated_itc = float(activated + itc_amount)
    db.session.add(musicchain)
    return remaining


def _credit_treasury_itc(musicchain, itc_amount: Decimal) -> Decimal:
    """Return ITC to MusicChain treasury when a user sells or converts ITC back."""
    itc_amount = _d(itc_amount)
    if itc_amount <= 0:
        return _treasury_itc_available(musicchain)
    available = _treasury_itc_available(musicchain)
    remaining = available + itc_amount
    musicchain.musicchain_balance_itc = float(remaining)
    activated = _d(getattr(musicchain, "musicchain_activated_itc", 0) or 0)
    musicchain.musicchain_activated_itc = float(max(Decimal("0"), activated - itc_amount))
    db.session.add(musicchain)
    return remaining


def _credit_treasury_mccc(musicchain, mccc_amount: Decimal) -> None:
    """Move spent McCC into the MusicChain treasury ledger."""
    mccc_amount = _d(mccc_amount)
    if mccc_amount <= 0:
        return
    musicchain.musicchain_balance_mccc = _quantize_treasury(
        float(_d(getattr(musicchain, "musicchain_balance_mccc", 0) or 0) + mccc_amount)
    )
    db.session.add(musicchain)


def _debit_treasury_mccc(musicchain, mccc_amount: Decimal) -> Decimal:
    """Pull McCC from MusicChain treasury when converting ITC back to McCC."""
    mccc_amount = _d(mccc_amount)
    if mccc_amount <= 0:
        return _d(getattr(musicchain, "musicchain_balance_mccc", 0) or 0)
    available = _d(getattr(musicchain, "musicchain_balance_mccc", 0) or 0)
    if available < mccc_amount:
        raise ValueError(
            f"Not enough McCC available in MusicChain reserves ({_decimal_str(available)} McCC remaining)."
        )
    remaining = available - mccc_amount
    musicchain.musicchain_balance_mccc = _quantize_treasury(float(remaining))
    db.session.add(musicchain)
    return remaining


def _get_onchain_treasury():
    try:
        MusicChainOnchainTreasury.__table__.create(bind=db.engine, checkfirst=True)
    except Exception:
        pass
    treasury = MusicChainOnchainTreasury.query.first()
    if not treasury:
        treasury = MusicChainOnchainTreasury()
        db.session.add(treasury)
        db.session.flush()
    return treasury


def _sync_onchain_treasury():
    """Return the persistent On-Chain Treasury row without overwriting it with i3_resource_pool.

    Under Option A settlement, i3_resource_pool holds pending burned resources
    waiting to assemble I3SubBlocks, whereas MusicChainOnchainTreasury holds the
    reserved 67% on-chain treasury allocation separately.
    """
    treasury = _get_onchain_treasury()
    pool_itc = _d(i3_resource_pool.get("ITC", 0))
    if pool_itc > _d(getattr(treasury, "balance_itc", 0) or 0):
        treasury.balance_itc = pool_itc
        db.session.add(treasury)
    return treasury


def _get_total_mc_supply() -> Decimal:
    total = (
        db.session.query(func.coalesce(func.sum(User.mc_balance), 0))
        .scalar()
    )
    return _d(total or 0)


def _transactions_for_block(block, payload):
    """Resolve tx list from block JSON, with TransactionModel fallback."""
    transactions = []
    if isinstance(payload, list):
        transactions = payload
    elif isinstance(payload, dict):
        transactions = payload.get("transactions") or []

    if transactions:
        return transactions

    block_id = getattr(block, "id", None)
    if not block_id:
        return []

    try:
        rows = TransactionModel.query.filter_by(block_id=block_id).all()
        return [row.to_dict() for row in rows if hasattr(row, "to_dict")]
    except Exception:
        return []


def _record_block_chunks(block) -> int:
    if not block or not getattr(block, "id", None):
        return 0
    _ensure_ix3_chunk_tables()
    if IX3ChunkAuditLog.query.get(block.id):
        return 0
    try:
        payload = json.loads(block.data or "{}")
    except (TypeError, ValueError):
        payload = {}

    transactions = _transactions_for_block(block, payload)

    def _synth_event_from_block_payload(block_payload: dict) -> dict:
        event = {
            "block_id": block.id,
            "pentablock_type": block.block_type or "canonical_block",
            "type": block.block_type or "canonical_block",
        }
        creator_id = getattr(block, "creator_id", None)
        if creator_id:
            event["source_user"] = creator_id
            event["user_id"] = creator_id
        if not isinstance(block_payload, dict):
            return event

        # ActionBlock canonical payload shape
        actor = block_payload.get("actor_user_id")
        target = block_payload.get("target_user_id")
        if actor:
            event["source_user"] = actor
        if target:
            event["target_user"] = target

        # TrackBlock canonical payload shape
        track_id = block_payload.get("track_id")
        if track_id:
            event["track_id"] = track_id
            try:
                from blockchain_models import Track
                track_row = Track.query.get(track_id)
                if track_row and getattr(track_row, "user_id", None):
                    event["track_owner_id"] = track_row.user_id
            except Exception:
                pass

        # If this canonical block was created from an ActionBlock, prefer a stable event type
        if block_payload.get("action_type"):
            event["pentablock_type"] = f"action_{str(block_payload.get('action_type')).lower()}"
            event["type"] = event["pentablock_type"]

        return event

    processed = 0
    if transactions:
        for tx in transactions:
            event = _normalize_chunk_event(dict(tx or {}))
            event.setdefault("block_id", block.id)
            record_ix3_chunk_from_event(event)
            processed += 1
    else:
        # Canonical chain blocks (ActionBlock/TrackBlock) store metadata instead of a tx list.
        # Synthesize one event so they still contribute to chunk progress.
        event = _normalize_chunk_event(
            _synth_event_from_block_payload(payload if isinstance(payload, dict) else {})
        )
        record_ix3_chunk_from_event(event)
        processed = 1
    db.session.add(IX3ChunkAuditLog(block_id=block.id))
    try:
        safe_commit(db.session)
    except Exception as exc:
        db.session.rollback()
        try:
            current_app.logger.exception("Chunk audit commit failed for block %s: %s", block.id, exc)
        except RuntimeError:
            print(f"Chunk audit commit failed for block {block.id}: {exc}")
        raise
    return processed


def sync_chunk_backlog(limit=200, finalize_batches=10):
    """
    Ensure IX3 tables exist, replay pending BlockModel rows into chunk trackers,
    and finalize any trackers that crossed their thresholds.

  Intended for background jobs / admin scripts — not HTTP page loads.
    """
    _ensure_ix3_chunk_tables()
    try:
        replayed = replay_pending_chunk_blocks(limit=limit)
        finalized = process_ix3_chunk_backlog(max_batches=finalize_batches)
        pending = (
            db.session.query(func.count(_BlockModel.id))
            .outerjoin(IX3ChunkAuditLog, IX3ChunkAuditLog.block_id == _BlockModel.id)
            .filter(IX3ChunkAuditLog.block_id.is_(None))
            .scalar()
        ) or 0
        return {
            "blocks_replayed": replayed,
            "trackers_finalized": finalized,
            "pending_blocks": int(pending),
            "chunk_progress": _compute_chunk_progress(),
        }
    except Exception:
        db.session.rollback()
        raise


def replay_pending_chunk_blocks(limit=100):
    """
    Scan BlockModel rows that have not yet been replicated into IX3 chunks and process them.
    Also ensures genesis blocks are processed for MusicChain passive chunks.
    """
    _ensure_ix3_chunk_tables()
    # Ensure genesis blocks are chunked first (critical for chain integrity)
    ensure_genesis_blocks_chunked()
    
    limit = max(1, min(int(limit or 0), 500))
    pending_blocks = (
        _BlockModel.query
        .outerjoin(IX3ChunkAuditLog, IX3ChunkAuditLog.block_id == _BlockModel.id)
        .filter(IX3ChunkAuditLog.block_id.is_(None))
        .order_by(_BlockModel.id.asc())
        .limit(limit)
        .all()
    )
    processed = 0
    for block in pending_blocks:
        try:
            _record_block_chunks(block)
            processed += 1
        except Exception as exc:
            db.session.rollback()
            try:
                current_app.logger.exception("Chunk replay failed for block %s: %s", block.id, exc)
            except RuntimeError:
                print(f"Chunk replay failed for block {block.id}: {exc}")
    return processed


def ensure_genesis_blocks_chunked():
    """
    Ensure genesis blocks (index 0, 1, 2) are processed for MusicChain passive chunks.
    Genesis blocks are critical for chain integrity and should always contribute to chunk progress.
    """
    try:
        IX3ChunkAuditLog.__table__.create(bind=db.engine, checkfirst=True)
    except Exception:
        pass
    
    genesis_indices = [0, 1, 2]
    genesis_blocks = (
        _BlockModel.query
        .filter(_BlockModel.index.in_(genesis_indices))
        .all()
    )
    
    processed = 0
    for block in genesis_blocks:
        # Check if already processed
        if IX3ChunkAuditLog.query.get(block.id):
            continue
        
        try:
            _record_block_chunks(block)
            processed += 1
            try:
                current_app.logger.info("Processed genesis block %s (index %s) for MusicChain chunks", block.id, block.index)
            except RuntimeError:
                print(f"Processed genesis block {block.id} (index {block.index}) for MusicChain chunks")
        except Exception as exc:
            try:
                current_app.logger.exception("Genesis block chunk replay failed for block %s: %s", block.id, exc)
            except RuntimeError:
                print(f"Genesis block chunk replay failed for block {block.id}: {exc}")
    
    return processed


def record_chunks_for_block(block):
    return _record_block_chunks(block)


def _itc_eur_value():
    try:
        cfg_value = current_app.config.get("ITC_EUR_VALUE")
        if cfg_value is not None:
            return _d(cfg_value)
    except RuntimeError:
        # Flask app context not available, use default
        pass
    return Decimal("1862.03")


def _simulate_convert(amount: Decimal, ruleset) -> dict:
    amount = _d(amount)
    entry_fee = _q(amount * IX3_ENTRY_FEE_RATE)
    net_amount = amount - entry_fee
    if net_amount <= 0:
        raise ValueError("Contribution too small after fees")
    minted_itc_raw = _q(net_amount / MCCC_PER_ITC)
    itc_fee = _q(minted_itc_raw * IX3_ITC_FEE_RATE)
    minted_itc = minted_itc_raw - itc_fee
    minted_mc = _q(minted_itc * (ruleset.mc_mint_ratio or Decimal("1")))

    alpha = _d(ruleset.alpha_ratio or 0)
    beta = _d(ruleset.beta_ratio or 0)
    gamma = _d(ruleset.gamma_ratio or 0)

    base_resource = minted_itc * MCCC_PER_ITC
    pool_mc = entry_fee + (itc_fee * MCCC_PER_ITC) + (base_resource * alpha)
    pool_fuel = base_resource * beta
    pool_gas = base_resource * gamma

    fuel_required = _q(minted_itc * FUEL_PER_ITC)
    gas_required = _q(minted_itc * GAS_PER_ITC)

    return {
        "amount_in": amount,
        "entry_fee": entry_fee,
        "net_amount": net_amount,
        "minted_itc": minted_itc,
        "minted_mc": minted_mc,
        "itc_fee": itc_fee,
        "pool": {"mccc": pool_mc, "fuel": pool_fuel, "gas": pool_gas},
        "fuel_required": fuel_required,
        "gas_required": gas_required,
    }


CHUNK_THRESHOLDS = {
    "activist": IX3_ACTIVIST_CHUNK_TARGET,
    "artist": IX3_ARTIST_CHUNK_TARGET,
    "musicchain": IX3_CHAIN_CHUNK_TARGET,
}


def _get_chunk_threshold(role):
    return CHUNK_THRESHOLDS.get(role)


def _empty_chunk_progress_entry(role):
    target = _get_chunk_threshold(role) or 0
    return {
        "current": 0,
        "target": target,
        "chunks_completed": 0,
        "buffer": 0,
        "percent": 0,
    }


def _empty_chunk_tracker_stats(role, user_id=None):
    target = _get_chunk_threshold(role) or 0
    stats = {
        "role": role,
        "current_total": 0,
        "buffer": 0,
        "chunks_completed": 0,
        "target": target,
        "percent": 0,
        "totals_mccc": "0",
        "totals_fuel": "0",
        "totals_gas": "0",
        "event_types": {},
        "last_updated": None,
    }
    if user_id is not None:
        stats["user_id"] = user_id
    return stats


def _user_is_creator(user_id):
    """True when the user has uploaded at least one non-deleted track."""
    if not user_id:
        return False
    try:
        from blockchain_models import Track

        return (
            db.session.query(Track.id)
            .filter(Track.user_id == user_id, Track.is_deleted == False)
            .limit(1)
            .scalar()
            is not None
        )
    except Exception:
        return False


def _compute_chunk_progress():
    progress = {}
    for role, target in CHUNK_THRESHOLDS.items():
        query = IX3ChunkTracker.query.filter_by(role=role)
        totals = query.with_entities(
            func.coalesce(func.sum(IX3ChunkTracker.current_count), 0),
            func.coalesce(func.sum(IX3ChunkTracker.chunks_completed), 0),
        ).first()
        current_chunks = int(totals[1] or 0)
        buffer = int(totals[0] or 0)
        current = current_chunks * target + buffer
        progress[role] = {
            "current": current,
            "target": target,
            "chunks_completed": current_chunks,
            "buffer": buffer,
        }
    return progress


def get_chunk_progress_snapshot():
    _ensure_ix3_chunk_tables()
    return _compute_chunk_progress()


def get_user_chunk_progress_snapshot(user_id):
    """Per-user activist/artist progress; MusicChain passive stays system-wide."""
    _ensure_ix3_chunk_tables()
    return _compute_user_chunk_progress(user_id)


def _chunk_progress_entry(stats):
    return {
        "current": stats["current_total"],
        "target": stats["target"],
        "chunks_completed": stats["chunks_completed"],
        "buffer": stats["buffer"],
        "percent": stats["percent"],
    }


def _compute_user_chunk_progress(user_id):
    progress = {}
    for role in ("activist", "artist"):
        if role == "artist" and not _user_is_creator(user_id):
            progress[role] = _empty_chunk_progress_entry(role)
            continue
        tracker = IX3ChunkTracker.query.filter_by(role=role, user_id=user_id).first()
        stats = _serialize_chunk_tracker_progress(role, tracker, user_id=user_id)
        progress[role] = _chunk_progress_entry(stats)
    global_progress = _compute_chunk_progress()
    mc = global_progress.get("musicchain") or {}
    mc_target = mc.get("target") or _get_chunk_threshold("musicchain") or 0
    mc_buffer = int(mc.get("buffer") or 0)
    progress["musicchain"] = {
        "current": mc.get("current", 0),
        "target": mc_target,
        "chunks_completed": mc.get("chunks_completed", 0),
        "buffer": mc_buffer,
        "percent": round((mc_buffer / mc_target) * 100, 2) if mc_target else 0,
    }
    return progress


def _estimate_user_role_units(user_id, role):
    """Floor chunk units from profile + interaction tables when tracker rows lag."""
    if not user_id or role not in ("activist", "artist"):
        return 0
    if role == "artist" and not _user_is_creator(user_id):
        return 0

    threshold = _get_chunk_threshold(role) or 0
    tracker = IX3ChunkTracker.query.filter_by(role=role, user_id=user_id).first()
    tracker_units = 0
    if tracker:
        tracker_units = int(tracker.chunks_completed or 0) * threshold + int(tracker.current_count or 0)

    user = User.query.get(user_id)
    profile_units = 0
    if user:
        if role == "activist":
            profile_units = int(getattr(user, "user_total_given_listenings", 0) or 0)
        else:
            profile_units = int(getattr(user, "user_total_received_listenings", 0) or 0)

    interaction_units = 0
    try:
        if role == "activist":
            from blockchain_models import TInteraction, PInteraction, UserListening

            t_count = (
                db.session.query(func.count(TInteraction.id))
                .filter(TInteraction.user_id == user_id)
                .scalar()
            ) or 0
            p_count = (
                db.session.query(func.coalesce(func.sum(PInteraction.pinteraction_count), 0))
                .filter(PInteraction.user_id == user_id)
                .scalar()
            ) or 0
            listen_sum = (
                db.session.query(func.coalesce(func.sum(UserListening.listenings), 0))
                .filter(UserListening.user_id == user_id)
                .scalar()
            ) or 0
            interaction_units = int(t_count) + int(p_count) + int(listen_sum)
        else:
            from blockchain_models import Track

            received = (
                db.session.query(func.coalesce(func.sum(Track.listenings), 0))
                .filter(Track.user_id == user_id)
                .scalar()
            ) or 0
            interaction_units = int(received)
    except Exception:
        interaction_units = 0

    return max(tracker_units, profile_units, interaction_units)


def _apply_role_unit_floor(stats, user_id):
    """Raise displayed chunk units when tracker rows lag behind profile activity."""
    if not user_id or stats.get("role") not in ("activist", "artist"):
        return stats

    target = int(stats.get("target") or 0)
    if not target:
        return stats

    estimate = _estimate_user_role_units(user_id, stats["role"])
    recorded = int(stats.get("chunks_completed") or 0) * target + int(stats.get("buffer") or 0)
    if estimate <= recorded:
        return stats

    chunks_completed = estimate // target
    buffer = estimate % target
    updated = dict(stats)
    updated.update({
        "current_total": estimate,
        "chunks_completed": chunks_completed,
        "buffer": buffer,
        "percent": round((buffer / target) * 100, 2) if target else 0,
        "reconciled": True,
    })
    return updated


def _maybe_sync_user_chunk_tracker(user_id, role):
    """Persist tracker buffer when profile/interaction totals outpace stored counts."""
    if not user_id or role not in ("activist", "artist"):
        return

    threshold = _get_chunk_threshold(role) or 0
    if not threshold:
        return

    estimate = _estimate_user_role_units(user_id, role)
    tracker = IX3ChunkTracker.query.filter_by(role=role, user_id=user_id).first()
    recorded = 0
    if tracker:
        recorded = int(tracker.chunks_completed or 0) * threshold + int(tracker.current_count or 0)
    if estimate <= recorded:
        return

    if not tracker:
        tracker = IX3ChunkTracker(role=role, user_id=user_id)
        db.session.add(tracker)
        db.session.flush()

    completed = int(tracker.chunks_completed or 0)
    tracker.current_count = max(0, estimate - completed * threshold)
    tracker.updated_at = datetime.utcnow()
    db.session.add(tracker)

    while int(tracker.current_count or 0) >= threshold:
        try:
            with db.session.begin_nested():
                _finalize_chunk_record(tracker)
        except Exception as exc:
            try:
                current_app.logger.warning(
                    "Chunk tracker sync finalization skipped role=%s user=%s: %s",
                    role,
                    user_id,
                    exc,
                )
            except RuntimeError:
                print(f"Chunk tracker sync finalization skipped: {exc}")
            break


def reconcile_user_chunk_trackers(user_id, *, commit=True):
    """Backfill activist/artist tracker buffers from profile + interaction totals."""
    if not user_id:
        return
    _ensure_ix3_chunk_tables()
    for role in ("activist", "artist"):
        _maybe_sync_user_chunk_tracker(user_id, role)
    if commit:
        try:
            safe_commit(db.session)
        except Exception:
            db.session.rollback()
            raise


def _serialize_chunk_tracker_progress(role, tracker, user_id=None):
    target = _get_chunk_threshold(role) or 0
    stats = {
        "role": role,
        "current_total": 0,
        "buffer": 0,
        "chunks_completed": 0,
        "target": target,
        "percent": 0,
        "totals_mccc": "0",
        "totals_fuel": "0",
        "totals_gas": "0",
        "event_types": {},
        "last_updated": None,
    }
    if not tracker:
        stats = _apply_role_unit_floor(stats, user_id)
        return stats

    buffer = int(tracker.current_count or 0)
    chunks_completed = int(tracker.chunks_completed or 0)
    current_total = chunks_completed * target + buffer if target else buffer
    percent = round((buffer / target) * 100, 2) if target else 0

    stats.update({
        "current_total": current_total,
        "buffer": buffer,
        "chunks_completed": chunks_completed,
        "percent": percent,
        "totals_mccc": str(tracker.totals_mccc or 0),
        "totals_fuel": str(tracker.totals_fuel or 0),
        "totals_gas": str(tracker.totals_gas or 0),
        "event_types": tracker.event_types or {},
        "last_updated": tracker.updated_at.isoformat() if tracker.updated_at else None,
    })
    return _apply_role_unit_floor(stats, user_id)


def _merge_event_type_counts(*maps):
    merged = {}
    for event_types in maps:
        if not isinstance(event_types, dict):
            continue
        for key, count in event_types.items():
            merged[key] = int(merged.get(key, 0)) + int(count or 0)
    return merged


def _aggregate_musicchain_tracker_stats():
    """Match _compute_chunk_progress() by summing every musicchain tracker row."""
    target = _get_chunk_threshold("musicchain") or 0
    trackers = IX3ChunkTracker.query.filter_by(role="musicchain").all()
    if not trackers:
        return _serialize_chunk_tracker_progress("musicchain", None)

    buffer = sum(int(tracker.current_count or 0) for tracker in trackers)
    chunks_completed = sum(int(tracker.chunks_completed or 0) for tracker in trackers)
    totals_mccc = sum(_d(tracker.totals_mccc or 0) for tracker in trackers)
    totals_fuel = sum(_d(tracker.totals_fuel or 0) for tracker in trackers)
    totals_gas = sum(_d(tracker.totals_gas or 0) for tracker in trackers)
    event_types = _merge_event_type_counts(*(tracker.event_types or {} for tracker in trackers))
    last_updated = None
    for tracker in trackers:
        if tracker.updated_at and (last_updated is None or tracker.updated_at > last_updated):
            last_updated = tracker.updated_at

    current_total = chunks_completed * target + buffer if target else buffer
    percent = round((buffer / target) * 100, 2) if target else 0
    return {
        "role": "musicchain",
        "current_total": current_total,
        "buffer": buffer,
        "chunks_completed": chunks_completed,
        "target": target,
        "percent": percent,
        "totals_mccc": _decimal_str(totals_mccc),
        "totals_fuel": _decimal_str(totals_fuel),
        "totals_gas": _decimal_str(totals_gas),
        "event_types": event_types,
        "last_updated": last_updated.isoformat() if last_updated else None,
        "user_id": None,
    }


def _build_user_chunk_breakdown(user_id, base_progress=None):
    breakdown = {}
    for role in ("activist", "artist"):
        if role == "artist" and not _user_is_creator(user_id):
            breakdown[role] = _empty_chunk_tracker_stats(role, user_id=user_id)
            continue
        tracker = IX3ChunkTracker.query.filter_by(role=role, user_id=user_id).first()
        stats = _serialize_chunk_tracker_progress(role, tracker, user_id=user_id)
        stats["user_id"] = user_id
        breakdown[role] = stats

    breakdown["musicchain"] = _aggregate_musicchain_tracker_stats()
    return breakdown


def _clean_token_str(value, places: int = 6) -> str:
    """Format float/Decimal token balances cleanly without 32-bit IEEE-754 float noise."""
    if value is None:
        return "0"
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value))
        step = Decimal("1").scaleb(-int(places))
        quantized = dec.quantize(step, rounding=ROUND_HALF_UP)
        formatted = format(quantized, "f")
        cleaned = formatted.rstrip("0").rstrip(".")
        return "0" if cleaned in ("", "-0") else cleaned
    except Exception:
        return _decimal_str(value)


def _build_stacking_dashboard(user_id=None):
    mc_supply = _get_total_mc_supply()
    query = (
        db.session.query(
            User.id,
            User.username,
            func.coalesce(User.mc_balance, 0).label("mc_balance"),
            func.coalesce(User.itc_balance, 0).label("itc_balance"),
        )
        .filter(User.is_deleted == False)
    )
    if hasattr(User, 'economic_node_state'):
        query = query.filter(User.economic_node_state.notin_(["ghost", "soft_disabled", "banned"]))
    leaderboard_rows = (
        query
        .order_by(func.coalesce(User.mc_balance, 0).desc(), func.coalesce(User.itc_balance, 0).desc())
        .limit(20)
        .all()
    )
    leaderboard = [
        {
            "user_id": row.id,
            "username": row.username,
            "mc": _clean_token_str(row.mc_balance or 0),
            "itc": _clean_token_str(row.itc_balance or 0),
        }
        for row in leaderboard_rows
    ]
    user_entry = next((row for row in leaderboard_rows if user_id and row.id == user_id), None)
    if not user_entry and user_id:
        user_entry = (
            db.session.query(
                User.id,
                User.username,
                func.coalesce(User.mc_balance, 0).label("mc_balance"),
                func.coalesce(User.itc_balance, 0).label("itc_balance"),
            )
            .filter(User.id == user_id)
            .first()
        )
    user_stats = None
    if user_entry:
        user_stats = {
            "user_id": user_entry.id,
            "username": user_entry.username,
            "mc": _clean_token_str(user_entry.mc_balance or 0),
            "itc": _clean_token_str(user_entry.itc_balance or 0),
        }
        balance_mc = _d(user_entry.mc_balance or 0)
        achieved_tier = None
        for tier in STACKING_TIERS:
            if balance_mc >= tier["threshold"]:
                achieved_tier = tier
        user_stats["tier"] = achieved_tier["label"] if achieved_tier else "Unranked"
        user_stats["next_threshold"] = None
        for tier in STACKING_TIERS:
            if balance_mc < tier["threshold"]:
                user_stats["next_threshold"] = _clean_token_str(tier["threshold"])
                break
    tiers_payload = [
        {
            "label": tier["label"],
            "threshold": _clean_token_str(tier["threshold"]),
            "bonus": tier["bonus"],
        }
        for tier in STACKING_TIERS
    ]
    return {
        "mc_supply": _clean_token_str(mc_supply),
        "leaderboard": leaderboard,
        "tiers": tiers_payload,
        "user": user_stats,
    }


def get_stacking_dashboard(user_id=None):
    return _build_stacking_dashboard(user_id)


def _categorize_chunk_event_types(event_types: Optional[dict]) -> dict:
    counts = {"tia": 0, "pia": 0, "sia": 0, "aia": 0, "other": 0}
    if not event_types:
        counts["total"] = 0
        return counts

    def _matches(label: str, *keywords: str) -> bool:
        return any(keyword in label for keyword in keywords)

    for raw_label, value in event_types.items():
        try:
            count = int(value or 0)
        except (TypeError, ValueError):
            count = 0
        label = str(raw_label or "").upper()
        if not label:
            counts["other"] += count
            continue
        if _matches(label, "TIA", "TRACK", "TINTERACTION"):
            counts["tia"] += count
        elif _matches(label, "PIA", "PINTERACTION", "PROFILE"):
            counts["pia"] += count
        elif _matches(label, "SIA", "LIVE_SESSION", "STREAM_INTERACTION"):
            counts["sia"] += count
        elif _matches(label, "AIA", "ADVERT", "ADVERTISING"):
            counts["aia"] += count
        else:
            counts["other"] += count

    counts["total"] = counts["tia"] + counts["pia"] + counts["sia"] + counts["aia"] + counts["other"]
    return counts


def _compute_worth_from_totals(mccc=0, fuel=0, gas=0) -> Decimal:
    """Signed McCC-equivalent: mccc + fuel/3 + gas/12 (matches energy_bundle)."""
    return _d(
        float(mccc or 0)
        + float(fuel or 0) / 3.0
        + float(gas or 0) / 12.0
    )


def _compute_chunk_worth(record: IX3ChunkRecord) -> Decimal:
    return _compute_worth_from_totals(
        record.totals_mccc,
        record.totals_fuel,
        record.totals_gas,
    )


def _serialize_chunk_record_summary(record: IX3ChunkRecord) -> dict:
    ia_counts = _categorize_chunk_event_types(record.event_types or {})
    worth_value = _compute_chunk_worth(record)
    return {
        "id": record.id,
        "role": record.role,
        "chunk_index": record.chunk_index,
        "event_count": record.event_count,
        "proof_ref": record.proof_ref,
        "user_id": record.user_id,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "totals": {
            "mccc": _decimal_str(record.totals_mccc),
            "fuel": _decimal_str(record.totals_fuel),
            "gas": _decimal_str(record.totals_gas),
        },
        "event_types": record.event_types or {},
        "ia_counts": ia_counts,
        "worth": _decimal_str(worth_value),
        "worth_value": float(worth_value),
    }


def _serialize_user_chain_block_summary(block, role: str) -> dict:
    ia_counts = _categorize_chunk_event_types(block.event_types or {})
    return {
        "id": block.id,
        "role": role,
        "chunk_index": block.block_index,
        "event_count": block.event_count,
        "proof_ref": block.proof_ref,
        "user_id": block.user_id,
        "created_at": block.created_at.isoformat() if block.created_at else None,
        "block_hash": block.block_hash,
        "source": "user_chain",
        "pending": False,
        "totals": {
            "mccc": _decimal_str(block.totals_mccc),
            "fuel": _decimal_str(block.totals_fuel),
            "gas": _decimal_str(block.totals_gas),
        },
        "event_types": block.event_types or {},
        "ia_counts": ia_counts,
    }


def _pending_chunk_entry(role, user_breakdown):
    stats = (user_breakdown or {}).get(role) or {}
    buffer = int(stats.get("buffer") or 0)
    if buffer <= 0:
        return None
    target = int(stats.get("target") or 0)
    chunks_completed = int(stats.get("chunks_completed") or 0)
    worth_value = _compute_worth_from_totals(
        stats.get("totals_mccc", 0),
        stats.get("totals_fuel", 0),
        stats.get("totals_gas", 0),
    )
    return {
        "id": None,
        "role": role,
        "chunk_index": chunks_completed + 1,
        "event_count": buffer,
        "proof_ref": None,
        "user_id": stats.get("user_id"),
        "created_at": stats.get("last_updated"),
        "block_hash": None,
        "source": "tracker",
        "pending": True,
        "progress_label": f"In progress ({buffer}/{target})" if target else f"In progress ({buffer} events)",
        "totals": {
            "mccc": stats.get("totals_mccc", "0"),
            "fuel": stats.get("totals_fuel", "0"),
            "gas": stats.get("totals_gas", "0"),
        },
        "event_types": stats.get("event_types") or {},
        "ia_counts": _categorize_chunk_event_types(stats.get("event_types") or {}),
        "worth": _decimal_str(worth_value),
        "worth_value": float(worth_value),
    }


def build_pending_chunk_records(
    user_id=None,
    username=None,
    include_all_users=False,
    include_own_artist_passive=True,
):
    """In-progress tracker rows formatted for chunk ledger UIs."""
    _ensure_ix3_chunk_tables()
    pending_records = []

    if include_all_users:
        trackers = (
            IX3ChunkTracker.query
            .filter(IX3ChunkTracker.current_count > 0)
            .order_by(IX3ChunkTracker.updated_at.desc())
            .all()
        )
        seen_musicchain = False
        for tracker in trackers:
            if tracker.role == "musicchain":
                if seen_musicchain:
                    continue
                seen_musicchain = True
                stats = _aggregate_musicchain_tracker_stats()
            else:
                stats = _serialize_chunk_tracker_progress(tracker.role, tracker, user_id=tracker.user_id)
                stats["user_id"] = tracker.user_id
            entry = _pending_chunk_entry(tracker.role, {tracker.role: stats})
            if not entry:
                continue
            if tracker.role == "musicchain":
                entry["username"] = None
            elif tracker.user_id:
                user = User.query.get(tracker.user_id)
                entry["username"] = user.username if user else tracker.user_id
            pending_records.append(entry)
        return pending_records

    breakdown = _build_user_chunk_breakdown(user_id)
    for role in ("activist", "artist", "musicchain"):
        if role in ("activist", "artist") and not user_id:
            continue
        if role == "artist" and not include_own_artist_passive:
            continue
        entry = _pending_chunk_entry(role, breakdown)
        if not entry:
            continue
        if role == "musicchain":
            entry["username"] = None
        elif username:
            entry["username"] = username
        pending_records.append(entry)
    return pending_records


def _build_chunk_history(
    user_id=None,
    user_breakdown=None,
    limit_per_role: int = 4,
    *,
    include_own_artist_passive=True,
) -> dict:
    history = {}
    user_breakdown = user_breakdown or {}

    if user_id:
        active_blocks = (
            UserActiveChainBlock.query.filter_by(user_id=user_id)
            .order_by(UserActiveChainBlock.block_index.desc())
            .limit(limit_per_role)
            .all()
        )
        history["activist"] = [_serialize_user_chain_block_summary(b, "activist") for b in active_blocks]
        pending = _pending_chunk_entry("activist", user_breakdown)
        if pending:
            history["activist"].insert(0, pending)

        if include_own_artist_passive and _user_is_creator(user_id):
            passive_blocks = (
                UserPassiveChainBlock.query.filter_by(user_id=user_id)
                .order_by(UserPassiveChainBlock.block_index.desc())
                .limit(limit_per_role)
                .all()
            )
            history["artist"] = [_serialize_user_chain_block_summary(b, "artist") for b in passive_blocks]
            pending = _pending_chunk_entry("artist", user_breakdown)
            if pending:
                history["artist"].insert(0, pending)
        else:
            history["artist"] = []
    else:
        for role in ("activist", "artist"):
            records = (
                IX3ChunkRecord.query.filter_by(role=role)
                .order_by(IX3ChunkRecord.chunk_index.desc())
                .limit(limit_per_role)
                .all()
            )
            history[role] = [_serialize_chunk_record_summary(record) for record in records]

    records = (
        IX3ChunkRecord.query.filter_by(role="musicchain")
        .order_by(IX3ChunkRecord.chunk_index.desc())
        .limit(limit_per_role)
        .all()
    )
    history["musicchain"] = [_serialize_chunk_record_summary(record) for record in records]
    pending = _pending_chunk_entry("musicchain", user_breakdown)
    if pending:
        history["musicchain"].insert(0, pending)

    return history


def serialize_chunk_record(record: IX3ChunkRecord) -> dict:
    return _serialize_chunk_record_summary(record)


def _chunk_event_data(event):
    data = (event or {}).get("data")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except (TypeError, ValueError):
            data = {}
    return data if isinstance(data, dict) else {}


def _safe_user_id(value):
    if value in (None, "", "null", "None"):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _first_numeric(*values):
    for value in values:
        uid = _safe_user_id(value)
        if uid is not None:
            return uid
    return None


def _event_resource_amounts(event):
    """Resolve McCC/FUEL/GAS from flat or nested tx payloads."""
    event = event or {}
    data = _chunk_event_data(event)

    def _pick(*keys):
        for key in keys:
            if key in event and event.get(key) not in (None, ""):
                try:
                    return float(event.get(key) or 0)
                except (TypeError, ValueError):
                    continue
            if key in data and data.get(key) not in (None, ""):
                try:
                    return float(data.get(key) or 0)
                except (TypeError, ValueError):
                    continue
        return 0.0

    mccc = _pick("mccc", "McCC", "viewer_mccc", "listener_mccc", "amount_mccc")
    fuel = _pick("fuel", "FUEL", "viewer_fuel", "listener_fuel")
    gas = _pick("gas", "GAS", "viewer_gas", "listener_gas")

    for nested_key in ("resource_deltas", "rewards", "viewer_deltas", "host_deltas", "deltas"):
        nested = data.get(nested_key)
        if not isinstance(nested, dict):
            continue
        try:
            mccc = mccc or float(nested.get("mccc") or nested.get("McCC") or 0)
            fuel = fuel or float(nested.get("fuel") or nested.get("FUEL") or 0)
            gas = gas or float(nested.get("gas") or nested.get("GAS") or 0)
        except (TypeError, ValueError):
            pass

    return mccc, fuel, gas


def _enrich_chunk_event_users(event):
    """Hoist nested pentablock user ids so activist/artist trackers receive events."""
    event = dict(event or {})
    data = _chunk_event_data(event)

    if not _first_numeric(event.get("source_user"), event.get("user_id")):
        source = _first_numeric(
            event.get("viewer_id"),
            event.get("watcher_id"),
            event.get("listener_id"),
            event.get("from_user"),
            event.get("actor_user_id"),
            data.get("source_user"),
            data.get("user_id"),
            data.get("viewer_id"),
            data.get("watcher_id"),
            data.get("listener_id"),
            data.get("from_user"),
            data.get("actor_user_id"),
        )
        if source is not None:
            event["source_user"] = source
            event.setdefault("user_id", source)

    if not _first_numeric(
        event.get("recipient_user"),
        event.get("recipient_id"),
        event.get("track_owner_id"),
        event.get("to_user"),
    ):
        recipient = _first_numeric(
            event.get("host_id"),
            event.get("creator_id"),
            event.get("artist_id"),
            event.get("owner_id"),
            event.get("target_user"),
            event.get("to_user"),
            data.get("recipient_user"),
            data.get("recipient_id"),
            data.get("host_id"),
            data.get("creator_id"),
            data.get("artist_id"),
            data.get("owner_id"),
            data.get("target_user"),
            data.get("track_owner_id"),
            data.get("to_user"),
        )
        if recipient is not None:
            event["recipient_user"] = recipient
            event.setdefault("recipient_id", recipient)

    return event


def _normalize_chunk_event(event):
    normalized = _enrich_chunk_event_users(dict(event or {}))
    normalized.setdefault(
        "pentablock_type",
        normalized.get("pentablock_type")
        or normalized.get("type")
        or normalized.get("tx_type")
        or normalized.get("category")
        or "unknown",
    )
    mccc, fuel, gas = _event_resource_amounts(normalized)
    if mccc:
        normalized["mccc"] = mccc
    if fuel:
        normalized["fuel"] = fuel
    if gas:
        normalized["gas"] = gas
    return normalized


def _extract_source_user_id(event):
    event = event or {}
    data = _chunk_event_data(event)
    return _first_numeric(
        event.get("source_user"),
        event.get("user_id"),
        event.get("viewer_id"),
        event.get("watcher_id"),
        event.get("listener_id"),
        event.get("from_user"),
        event.get("actor_user_id"),
        data.get("source_user"),
        data.get("user_id"),
        data.get("viewer_id"),
        data.get("watcher_id"),
        data.get("listener_id"),
        data.get("from_user"),
        data.get("actor_user_id"),
    )


def _extract_recipient_user_id(event):
    event = event or {}
    data = _chunk_event_data(event)
    recipient = _first_numeric(
        event.get("recipient_user"),
        event.get("recipient_id"),
        event.get("to_user"),
        event.get("host_id"),
        event.get("creator_id"),
        event.get("artist_id"),
        event.get("owner_id"),
        event.get("track_owner_id"),
        event.get("target_user"),
        data.get("recipient_user"),
        data.get("recipient_id"),
        data.get("host_id"),
        data.get("creator_id"),
        data.get("artist_id"),
        data.get("target_user"),
        data.get("owner_id"),
        data.get("track_owner_id"),
        data.get("to_user"),
    )
    if recipient is not None:
        return recipient

    track_id = event.get("track_id") or data.get("track_id")
    if track_id:
        try:
            from blockchain_models import Track
            track_row = Track.query.get(track_id)
            if track_row:
                return _first_numeric(
                    getattr(track_row, "artist_id", None),
                    getattr(track_row, "user_id", None),
                )
        except Exception:
            pass
    return None


def _reset_tracker(tracker):
    tracker.current_count = 0
    tracker.totals_mccc = Decimal("0")
    tracker.totals_fuel = Decimal("0")
    tracker.totals_gas = Decimal("0")
    tracker.event_types = {}
    tracker.interaction_hashes_json = []


def _record_manual_chunk_event(role, user_id, mccc=0, fuel=0, gas=0, event_type="manual_bridge"):
    payload = {
        "pentablock_type": event_type,
        "mccc": float(mccc or 0),
        "fuel": float(fuel or 0),
        "gas": float(gas or 0),
    }
    _record_chunk_event(role, user_id, payload)


def _append_user_chain_block(model, user_id, chunk_record):
    if not user_id:
        return
    last_block = (
        model.query.filter_by(user_id=user_id)
        .order_by(model.block_index.desc())
        .first()
    )
    block_index = (last_block.block_index if last_block else 0) + 1
    block = model(
        user_id=user_id,
        block_index=block_index,
        previous_hash=last_block.block_hash if last_block else None,
        event_count=chunk_record.event_count,
        totals_mccc=chunk_record.totals_mccc,
        totals_fuel=chunk_record.totals_fuel,
        totals_gas=chunk_record.totals_gas,
        event_types=chunk_record.event_types,
        chunk_record_id=chunk_record.id,
        proof_ref=chunk_record.proof_ref,
    )
    block.block_hash = block.compute_hash()
    db.session.add(block)


def _append_musicchain_block(chunk_record):
    last_block = (
        MusicChainGlobalBlock.query
        .order_by(MusicChainGlobalBlock.block_index.desc())
        .first()
    )
    block_index = (last_block.block_index if last_block else 0) + 1
    block = MusicChainGlobalBlock(
        block_index=block_index,
        previous_hash=last_block.block_hash if last_block else None,
        role_source=chunk_record.role,
        user_id=chunk_record.user_id,
        event_count=chunk_record.event_count,
        totals_mccc=chunk_record.totals_mccc,
        totals_fuel=chunk_record.totals_fuel,
        totals_gas=chunk_record.totals_gas,
        event_types=chunk_record.event_types,
        chunk_record_id=chunk_record.id,
        proof_ref=chunk_record.proof_ref,
    )
    block.block_hash = block.compute_hash()
    db.session.add(block)


def _finalize_chunk_record(tracker):
    from musicchain.economics.layer_identity import compute_chunk_hash, resource_state
    from musicchain.economics.state_transition import (
        build_operations_from_event_types,
        build_state_transition,
    )

    sequence = tracker.chunks_completed + 1
    last_chunk = (
        IX3ChunkRecord.query.filter_by(role=tracker.role, user_id=tracker.user_id)
        .order_by(IX3ChunkRecord.chunk_index.desc())
        .first()
    )
    previous_hash = getattr(last_chunk, "chunk_hash", None) if last_chunk else None
    state_before = (
        dict(last_chunk.state_after_json)
        if last_chunk and last_chunk.state_after_json
        else resource_state()
    )
    operations = build_operations_from_event_types(
        tracker.event_types or {},
        net_mccc=tracker.totals_mccc,
        net_fuel=tracker.totals_fuel,
        net_gas=tracker.totals_gas,
    )
    state_after = resource_state(
        mccc=tracker.totals_mccc,
        fuel=tracker.totals_fuel,
        gas=tracker.totals_gas,
    )
    state_transition = build_state_transition(
        before=state_before,
        operations=operations,
        after=state_after,
    )

    interaction_hashes = list(getattr(tracker, "interaction_hashes_json", None) or [])
    record = IX3ChunkRecord(
        user_id=tracker.user_id,
        role=tracker.role,
        chunk_index=sequence,
        event_count=tracker.current_count,
        totals_mccc=_d(tracker.totals_mccc or 0),
        totals_fuel=_d(tracker.totals_fuel or 0),
        totals_gas=_d(tracker.totals_gas or 0),
        event_types=tracker.event_types or {},
        proof_ref=hashlib.sha256(
            f"{tracker.role}:{tracker.user_id}:{sequence}:{time.time()}".encode()
        ).hexdigest()[:32],
        previous_chunk_hash=previous_hash,
        state_before_json=state_transition.get("state_before"),
        state_after_json=state_transition.get("state_after"),
        operations_json=state_transition.get("operations"),
        interaction_hashes_json=interaction_hashes,
    )
    record.chunk_hash = compute_chunk_hash(
        role=tracker.role,
        chunk_index=sequence,
        previous_hash=previous_hash,
        child_hashes=interaction_hashes,
        state_transition=state_transition,
    )
    db.session.add(record)
    db.session.flush()

    tracker.chunks_completed = sequence
    tracker.interaction_hashes_json = []

    if tracker.role == "activist" and tracker.user_id:
        _append_user_chain_block(UserActiveChainBlock, tracker.user_id, record)
    elif tracker.role == "artist" and tracker.user_id:
        _append_user_chain_block(UserPassiveChainBlock, tracker.user_id, record)
    elif tracker.role == "musicchain":
        _append_musicchain_block(record)

    _deploy_chunk_contract(tracker.role, sequence, tracker.user_id, _get_chunk_threshold(tracker.role))
    _reset_tracker(tracker)


def _record_chunk_event(role, user_id, event):
    threshold = _get_chunk_threshold(role)
    if not threshold:
        return
    event = _normalize_chunk_event(event)
    tracker = IX3ChunkTracker.query.filter_by(role=role, user_id=user_id).first()
    if not tracker:
        tracker = IX3ChunkTracker(role=role, user_id=user_id)
        db.session.add(tracker)
        db.session.flush()

    tracker.current_count = int(tracker.current_count or 0) + 1
    mccc, fuel, gas = _event_resource_amounts(event)
    tracker.totals_mccc = _d(tracker.totals_mccc or 0) + _d(mccc)
    tracker.totals_fuel = _d(tracker.totals_fuel or 0) + _d(fuel)
    tracker.totals_gas = _d(tracker.totals_gas or 0) + _d(gas)
    event_types = tracker.event_types or {}
    etype = event.get("pentablock_type") or event.get("type") or "unknown"
    event_types[etype] = event_types.get(etype, 0) + 1
    tracker.event_types = event_types
    from musicchain.economics.interaction_identity import hash_interaction_event

    interaction_hashes = list(getattr(tracker, "interaction_hashes_json", None) or [])
    interaction_hashes.append(hash_interaction_event(event))
    tracker.interaction_hashes_json = interaction_hashes
    tracker.updated_at = datetime.utcnow()
    db.session.add(tracker)

    if tracker.current_count >= threshold:
        try:
            with db.session.begin_nested():
                _finalize_chunk_record(tracker)
        except Exception as exc:
            try:
                current_app.logger.exception(
                    "IX3 chunk finalization skipped for role=%s user=%s: %s",
                    role,
                    user_id,
                    exc,
                )
            except RuntimeError:
                print(f"IX3 chunk finalization skipped: {exc}")


def record_ix3_chunk_from_event(event):
    try:
        event = _normalize_chunk_event(event)
        _record_chunk_event("musicchain", None, event)
        source_user = _extract_source_user_id(event)
        if source_user is not None:
            _record_chunk_event("activist", source_user, event)
        recipient = _extract_recipient_user_id(event)
        if recipient is not None:
            _record_chunk_event("artist", recipient, event)
        db.session.flush()
    except Exception as exc:
        try:
            current_app.logger.exception("IX3 chunk recording failed: %s", exc)
        except RuntimeError:
            print(f"IX3 chunk recording failed: {exc}")


def process_ix3_chunk_backlog(max_batches=None):
    """
    Background-friendly helper that scans IX3 chunk trackers and finalizes any
    trackers that crossed their thresholds (13k/31k/103k). This allows a
    scheduler or worker to mint chunk records even if no live event triggered
    the finalization step (e.g., after bulk imports or repaired pentablocks).
    """
    trackers = (
        IX3ChunkTracker.query
        .order_by(IX3ChunkTracker.updated_at.asc())
        .all()
    )
    processed = 0
    for tracker in trackers:
        threshold = _get_chunk_threshold(tracker.role)
        current_count = int(tracker.current_count or 0)
        if not threshold or current_count < threshold:
            continue
        try:
            _finalize_chunk_record(tracker)
            processed += 1
            if max_batches and processed >= max_batches:
                break
        except Exception as exc:
            db.session.rollback()
            try:
                current_app.logger.exception(
                    "IX3 chunk finalization failed for role=%s user=%s: %s",
                    tracker.role,
                    tracker.user_id,
                    exc,
                )
            except RuntimeError:
                print(f"IX3 chunk finalization failed for role={tracker.role} user={tracker.user_id}: {exc}")
    if processed:
        safe_commit(db.session)
    return processed


def _deploy_chunk_contract(chunk_type, sequence, user_id, target):
    owner = user_id or 1
    metadata = {
        "chunk_type": chunk_type,
        "sequence": sequence,
        "target": target,
    }
    deploy_ix3_contract(
        user_id=owner,
        contract_type=f"chunk_{chunk_type}",
        pow_difficulty=max(1, sequence),
        pos_requirement=Decimal(str(target)),
        metadata=metadata,
    )
def _maybe_spawn_chunk_contracts(trigger_user_id=None):
    progress = _compute_chunk_progress()
    mapping = {
        "activist": (
            progress["activist"]["current"],
            IX3_ACTIVIST_CHUNK_TARGET,
            "chunk_activist",
        ),
        "artist": (
            progress["artist"]["current"],
            IX3_ARTIST_CHUNK_TARGET,
            "chunk_artist",
        ),
        "musicchain": (
            progress["musicchain"]["current"],
            IX3_CHAIN_CHUNK_TARGET,
            "chunk_musicchain",
        ),
    }

    for chunk_key, (current, target, contract_type) in mapping.items():
        if target <= 0:
            continue
        needed = current // target
        existing = (
            IX3SmartContract.query.filter(IX3SmartContract.contract_type == contract_type).count()
        )
        while existing < needed:
            existing += 1
            _deploy_chunk_contract(chunk_key, existing, trigger_user_id, target)


def safe_commit(session, retries=3, delay=0.3):
    """Commit session with retries in case of deadlocks (1213 errors)."""
    for attempt in range(retries):
        try:
            session.commit()
            return True
        except (OperationalError, InternalError) as e:
            # MySQL deadlock error code 1213
            if "1213" in str(e):
                session.rollback()
                time.sleep(delay * (attempt + 1))  # exponential backoff
                continue
            raise
    # if it still fails after retries
    session.rollback()
    raise RuntimeError("Deadlock could not be resolved after retries.")

# In-memory store for demo
bridge_state = {}


def hybrid_user_state(user_id):
    """Return current user’s in-memory state."""
    state = bridge_state.get(user_id)
    if state is None:
        user = User.query.get(user_id)
        if user:
            mc_balance = getattr(user, "mc_balance", None)
            state = {
                "mccc": Decimal(str(user.mccc_balance or 0)),
                "itc": Decimal(str(user.itc_balance or 0)),
                "mc": Decimal(str(mc_balance or 0)),
                "fuel": Decimal(str(user.fuel_balance or 0)),
                "gas": Decimal(str(user.gas_balance or 0)),
            }
        else:
            state = {"mccc": Decimal("0"), "itc": Decimal("0"), "mc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0")}
        bridge_state[user_id] = state
    return state


def update_user_state(user_id, **kwargs):
    """Helper to mutate user state."""
    state = hybrid_user_state(user_id).copy()
    for k, v in kwargs.items():
        state[k] = Decimal(str(v))
    bridge_state[user_id] = state
    return state


def _get_ruleset():
    ruleset = IX3RuleSet.query.order_by(IX3RuleSet.updated_at.desc()).first()
    if not ruleset:
        ruleset = IX3RuleSet()
        db.session.add(ruleset)
        safe_commit(db.session)
    return ruleset


def _decimal_str(value):
    if value is None:
        return "0"
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


# ⚙️ Conversion MCCC → ITC
def hybrid_convert_mccc_to_itc(user_id, amount=None):
    db_user = db.session.query(User).filter(User.id == int(user_id)).with_for_update().first()
    if not db_user:
        return {"error": "User not found"}
    musicchain = _get_musicchain_account(lock=True)
    ruleset = _get_ruleset()
    state_before = hybrid_user_state(user_id)
    available_mccc = _d(db_user.mccc_balance)
    available_fuel = _d(db_user.fuel_balance)
    available_gas = _d(db_user.gas_balance)
    if available_mccc <= 0:
        return {"error": "Not enough McCC"}
    if amount is None:
        amount = available_mccc
    amount = _d(amount)
    if amount <= 0:
        return {"error": "Amount must be positive"}
    if amount < IX3_MIN_CONVERT_MCCC:
        return {"error": f"Minimum lot is {IX3_MIN_CONVERT_MCCC} McCC"}
    if amount > available_mccc:
        return {"error": "Insufficient McCC balance"}

    conversion = _simulate_convert(amount, ruleset)
    minted_itc = conversion["minted_itc"]
    minted_mc = conversion["minted_mc"]
    fuel_required = conversion["fuel_required"]
    gas_required = conversion["gas_required"]

    if available_fuel < fuel_required:
        return {"error": "Not enough FUEL"}
    if available_gas < gas_required:
        return {"error": "Not enough GAS"}
    try:
        treasury_before = _treasury_itc_available(musicchain)
        _debit_treasury_itc(musicchain, minted_itc)
        _credit_treasury_mccc(musicchain, amount)
    except ValueError as exc:
        return {"error": str(exc)}

    current_mc = _d(getattr(db_user, "mc_balance", 0))
    new_mc_balance = current_mc + minted_mc
    db_user.mccc_balance = float(available_mccc - amount)
    db_user.fuel_balance = float(available_fuel - fuel_required)
    db_user.gas_balance = float(available_gas - gas_required)
    db_user.itc_balance = float(_d(db_user.itc_balance) + minted_itc)
    db_user.mc_balance = float(new_mc_balance)
    db.session.add(db_user)

    update_user_state(
        user_id,
        mccc=_d(db_user.mccc_balance),
        itc=_d(db_user.itc_balance),
        mc=new_mc_balance,
        fuel=_d(db_user.fuel_balance),
        gas=_d(db_user.gas_balance),
    )

    musicchain.musicchain_balance_fuel = float(
        _d(musicchain.musicchain_balance_fuel) + fuel_required
    )
    musicchain.musicchain_balance_gas = float(
        _d(musicchain.musicchain_balance_gas) + gas_required
    )
    db.session.add(musicchain)

    # Log in DB
    tx = BridgeTransaction(
        user_id=user_id,
        direction="ascend",
        mccc_used=amount,
        itc_generated=minted_itc,
        mc_generated=minted_mc,
    )
    db.session.add(tx)
    _log_musicchain_entry(
        user_id,
        mccc_delta=-amount,
        fuel_delta=-fuel_required,
        gas_delta=-gas_required,
        itc_delta=minted_itc,
        reason="ix3_bridge_convert",
        payload={
            "mccc_used": str(amount),
            "itc_minted": str(minted_itc),
            "mc_generated": str(minted_mc),
            "fuel_required": str(fuel_required),
            "gas_required": str(gas_required),
            "treasury_itc_before": str(treasury_before),
            "treasury_itc_after": str(_treasury_itc_available(musicchain)),
            "source": "hybrid_convert_mccc_to_itc",
        },
    )
    safe_commit(db.session)
    log_event(
        "convert.ascend",
        {
            "user_id": user_id,
            "itc": _decimal_str(minted_itc),
            "mc": _decimal_str(minted_mc),
            "fuel_required": _decimal_str(fuel_required),
            "gas_required": _decimal_str(gas_required),
        },
    )
    _record_manual_chunk_event("activist", user_id, mccc=amount, event_type="bridge_convert_ascend")
    _record_manual_chunk_event("musicchain", None, mccc=amount, fuel=fuel_required, gas=gas_required, event_type="bridge_convert_ascend")
    _maybe_spawn_chunk_contracts(user_id)
    return {
        "mccc_to_itc": str(minted_itc),
        "mccc_used": str(amount),
        "mc_generated": str(minted_mc),
        "fuel_required": str(fuel_required),
        "gas_required": str(gas_required),
        "treasury_itc": _decimal_str(_treasury_itc_available(musicchain)),
    }


# 🔁 Conversion ITC → MCCC
def hybrid_convert_itc_to_mccc(user_id, amount=None):
    db_user = db.session.query(User).filter(User.id == int(user_id)).with_for_update().first()
    if not db_user:
        return {"error": "User not found"}
    musicchain = _get_musicchain_account(lock=True)
    ruleset = _get_ruleset()
    available_itc = _d(db_user.itc_balance)
    if available_itc <= 0:
        return {"error": "Not enough ITC"}
    if amount is None:
        amount = available_itc
    amount = _d(amount)
    if amount <= 0:
        return {"error": "Amount must be positive"}
    if amount > available_itc:
        return {"error": "Insufficient ITC balance"}

    recovered_mccc = _q(amount * MCCC_PER_ITC)
    mc_ratio = _d(getattr(ruleset, "mc_mint_ratio", Decimal("1")) or Decimal("1"))
    current_mc = _d(getattr(db_user, "mc_balance", 0) or 0)
    mc_burned = min(current_mc, _q(amount * mc_ratio))
    new_mc_balance = max(Decimal("0"), current_mc - mc_burned)

    try:
        # Conserve McCC & ITC across user + treasury (never double-count McCC or mint FUEL/GAS).
        _debit_treasury_mccc(musicchain, recovered_mccc)
        treasury_after = _credit_treasury_itc(musicchain, amount)
    except ValueError as exc:
        return {"error": str(exc)}
    db_user.itc_balance = float(available_itc - amount)
    db_user.mccc_balance = float(_d(db_user.mccc_balance) + recovered_mccc)
    db_user.mc_balance = float(new_mc_balance)
    db.session.add(db_user)
    db.session.add(musicchain)

    update_user_state(
        user_id,
        itc=_d(db_user.itc_balance),
        mccc=_d(db_user.mccc_balance),
        mc=new_mc_balance,
        fuel=_d(db_user.fuel_balance),
        gas=_d(db_user.gas_balance),
    )
    tx = BridgeTransaction(user_id=user_id, direction="return", mccc_used=recovered_mccc, itc_generated=amount)
    db.session.add(tx)
    _log_musicchain_entry(
        user_id,
        mccc_delta=recovered_mccc,
        fuel_delta=0,
        gas_delta=0,
        itc_delta=-amount,
        reason="ix3_bridge_return",
        payload={
            "itc_used": str(amount),
            "mccc_recovered": str(recovered_mccc),
            "mc_burned": str(mc_burned),
            "treasury_itc_after": str(treasury_after),
            "source": "hybrid_convert_itc_to_mccc",
        },
    )
    safe_commit(db.session)
    log_event(
        "convert.return",
        {
            "user_id": user_id,
            "mccc": _decimal_str(recovered_mccc),
            "mc_burned": _decimal_str(mc_burned),
            "fuel_credit": "0",
            "gas_credit": "0",
        },
    )
    _record_manual_chunk_event("activist", user_id, mccc=recovered_mccc, event_type="bridge_convert_return")
    _record_manual_chunk_event("musicchain", None, mccc=recovered_mccc, event_type="bridge_convert_return")
    _maybe_spawn_chunk_contracts(user_id)
    return {
        "itc_to_mccc": str(recovered_mccc),
        "itc_used": str(amount),
        "mc_burned": str(mc_burned),
        "fuel_credit": "0",
        "gas_credit": "0",
        "treasury_itc": _decimal_str(treasury_after),
    }


# 💱 AMM Swap (ITC ↔ MC)
def hybrid_swap(user_id, from_symbol, to_symbol, amount):
    state = hybrid_user_state(user_id)
    amount = Decimal(str(amount))

    if amount <= 0:
        return {"error": "Amount must be positive"}

    db_user = User.query.get(user_id)
    if not db_user:
        return {"error": "User not found"}
    musicchain = _get_musicchain_account()

    mc_supply_before = _get_total_mc_supply()

    if from_symbol == "ITC" and to_symbol == "MC":
        available_itc = _d(db_user.itc_balance)
        if available_itc < amount:
            return {"error": "Not enough ITC"}
        rate = Decimal("1.1")  # placeholder rate
        mc_out = _q(amount * rate)
        new_itc = available_itc - amount
        current_mc = _d(getattr(db_user, "mc_balance", 0))
        new_mc = current_mc + mc_out
        db_user.itc_balance = float(new_itc)
        db_user.mc_balance = float(new_mc)
        update_user_state(user_id, itc=new_itc, mc=new_mc)
        treasury_itc = _d(musicchain.musicchain_balance_itc)
        treasury_after = treasury_itc + amount
        musicchain.musicchain_balance_itc = float(treasury_after)
        db.session.add(db_user)
        db.session.add(musicchain)
        swap_log = IX3SwapLog(
            user_id=user_id,
            from_symbol="ITC",
            to_symbol="MC",
            amount_in=_q(amount),
            amount_out=mc_out,
            pool_itc_reserve=_q(treasury_after),
            pool_mc_reserve=_q(mc_supply_before + mc_out),
        )
        db.session.add(swap_log)
        _log_musicchain_entry(
            user_id,
            mccc_delta=0,
            fuel_delta=0,
            gas_delta=0,
            itc_delta=-amount,
            reason="ix3_swap_itc_to_mc",
            payload={"mc_out": str(mc_out), "rate": str(rate)},
        )
        safe_commit(db.session)
        log_event("swap.itc_to_mc", {"user_id": user_id, "amount": _decimal_str(amount), "mc_out": _decimal_str(mc_out)})
        return {
            "swap": f"{_decimal_str(amount)} ITC → {_decimal_str(mc_out)} MC",
            "itc_balance": _decimal_str(new_itc),
            "mc_balance": _decimal_str(new_mc),
            "treasury_itc": _decimal_str(_d(musicchain.musicchain_balance_itc)),
        }

    elif from_symbol == "MC" and to_symbol == "ITC":
        current_mc = _d(getattr(db_user, "mc_balance", 0))
        if current_mc < amount:
            return {"error": "Not enough MC"}
        rate = Decimal("0.9")
        itc_out = _q(amount * rate)
        available_itc = _d(db_user.itc_balance)
        treasury_itc = _d(musicchain.musicchain_balance_itc)
        if treasury_itc < itc_out:
            return {"error": "Treasury lacks ITC liquidity"}
        new_mc = current_mc - amount
        new_itc = available_itc + itc_out
        db_user.mc_balance = float(new_mc)
        db_user.itc_balance = float(new_itc)
        update_user_state(user_id, mc=new_mc, itc=new_itc)
        treasury_after = treasury_itc - itc_out
        musicchain.musicchain_balance_itc = float(treasury_after)
        db.session.add(db_user)
        db.session.add(musicchain)
        swap_log = IX3SwapLog(
            user_id=user_id,
            from_symbol="MC",
            to_symbol="ITC",
            amount_in=_q(amount),
            amount_out=itc_out,
            pool_itc_reserve=_q(treasury_after),
            pool_mc_reserve=_q(mc_supply_before - amount),
        )
        db.session.add(swap_log)
        _log_musicchain_entry(
            user_id,
            mccc_delta=0,
            fuel_delta=0,
            gas_delta=0,
            itc_delta=itc_out,
            reason="ix3_swap_mc_to_itc",
            payload={"mc_in": str(amount), "rate": str(rate)},
        )
        safe_commit(db.session)
        log_event("swap.mc_to_itc", {"user_id": user_id, "amount": _decimal_str(amount), "itc_out": _decimal_str(itc_out)})
        return {
            "swap": f"{_decimal_str(amount)} MC → {_decimal_str(itc_out)} ITC",
            "itc_balance": _decimal_str(new_itc),
            "mc_balance": _decimal_str(new_mc),
            "treasury_itc": _decimal_str(_d(musicchain.musicchain_balance_itc)),
        }

    return {"error": "Unsupported pair"}


# 🚀 Smart contract deployment + consensus helpers
def deploy_ix3_contract(user_id, contract_type, pow_difficulty=1, pos_requirement=Decimal("0"), metadata=None):
    tunnel_address = hashlib.sha256(f"{user_id}{time.time()}".encode()).hexdigest()[:40]
    contract = IX3SmartContract(
        owner_id=user_id,
        contract_type=contract_type,
        tunnel_address=f"ix3:{tunnel_address}",
        pow_difficulty=max(1, int(pow_difficulty)),
        pos_requirement=Decimal(str(pos_requirement or 0)),
        contract_meta=metadata or {},
    )
    db.session.add(contract)
    safe_commit(db.session)
    node = _get_or_create_node(user_id, contract.id, "pow")
    node.work_submitted = max(int(node.work_submitted or 0), max(1, int(pow_difficulty)))
    node.last_heartbeat = datetime.utcnow()
    pos_req = Decimal(str(pos_requirement or 0))
    if pos_req > 0:
        pos_node = _get_or_create_node(user_id, contract.id, "pos")
        if _d(pos_node.stake_amount or 0) <= 0:
            pos_node.stake_amount = pos_req
        pos_node.last_heartbeat = datetime.utcnow()
    safe_commit(db.session)
    log_event("contract.deploy", {"user_id": user_id, "contract_id": contract.id, "type": contract_type})
    return contract.to_dict()


def _ensure_bridge_operator_contract():
    contract = (
        IX3SmartContract.query.filter_by(contract_type="bridge_operator")
        .order_by(IX3SmartContract.id.asc())
        .first()
    )
    if contract:
        return contract
    contract = IX3SmartContract(
        owner_id=1,
        contract_type="bridge_operator",
        tunnel_address="ix3:bridge-operator",
        pow_difficulty=1,
        pos_requirement=Decimal("0"),
        contract_meta={"label": "IX3 Bridge Operator Pool"},
    )
    db.session.add(contract)
    safe_commit(db.session)
    return contract


def sync_consensus_nodes_from_infrastructure(force=False):
    """Register IX3ConsensusNode rows from contracts, chunk operators, or event history."""
    logger = logging.getLogger(__name__)
    _ensure_ix3_chunk_tables()
    before = IX3ConsensusNode.query.count()
    if before > 0 and not force:
        return {"synced": False, "total": before, "message": "Nodes already registered"}

    contracts = IX3SmartContract.query.all()
    event_count = IX3ConsensusEvent.query.count()
    chunk_operator_ids = {
        row[0]
        for row in db.session.query(IX3ChunkRecord.user_id)
        .filter(IX3ChunkRecord.user_id.isnot(None))
        .filter(IX3ChunkRecord.role.in_(["activist", "artist"]))
        .distinct()
        .all()
        if row and row[0]
    }

    if not contracts and not chunk_operator_ids and event_count == 0:
        return {
            "synced": False,
            "total": 0,
            "message": "No IX3 contracts, chunk operators, or consensus events to register",
        }

    created = 0

    if event_count > 0 and not contracts:
        for event in IX3ConsensusEvent.query.order_by(IX3ConsensusEvent.created_at.asc()).all():
            contract = IX3SmartContract.query.get(event.contract_id)
            if not contract:
                continue
            payload = event.payload or {}
            user_id = payload.get("user_id") or contract.owner_id
            if not user_id:
                continue
            if event.event_type == "pow":
                node = _get_or_create_node(user_id, contract.id, "pow")
                cycles = int(payload.get("cycles", 1))
                difficulty = int(payload.get("difficulty", contract.pow_difficulty or 1))
                node.work_submitted = int(node.work_submitted or 0) + cycles * difficulty
                node.last_heartbeat = event.created_at or datetime.utcnow()
                created += 1
            elif event.event_type == "pos":
                node = _get_or_create_node(user_id, contract.id, "pos")
                stake = _d(payload.get("stake", 0))
                node.stake_amount = _d(node.stake_amount or 0) + stake
                node.last_heartbeat = event.created_at or datetime.utcnow()
                created += 1
    else:
        for contract in contracts:
            if not contract.owner_id:
                continue
            pow_node = (
                IX3ConsensusNode.query.filter_by(
                    user_id=contract.owner_id, contract_id=contract.id, mode="pow"
                ).first()
            )
            if not pow_node:
                pow_node = IX3ConsensusNode(
                    user_id=contract.owner_id,
                    contract_id=contract.id,
                    mode="pow",
                    work_submitted=max(1, int(contract.pow_difficulty or 1)),
                    last_heartbeat=contract.created_at or datetime.utcnow(),
                )
                db.session.add(pow_node)
                created += 1
            pos_req = _d(contract.pos_requirement or 0)
            if pos_req > 0:
                pos_node = (
                    IX3ConsensusNode.query.filter_by(
                        user_id=contract.owner_id, contract_id=contract.id, mode="pos"
                    ).first()
                )
                if not pos_node:
                    pos_node = IX3ConsensusNode(
                        user_id=contract.owner_id,
                        contract_id=contract.id,
                        mode="pos",
                        stake_amount=pos_req,
                        last_heartbeat=contract.created_at or datetime.utcnow(),
                    )
                    db.session.add(pos_node)
                    created += 1

        users_with_nodes = {
            row[0]
            for row in db.session.query(IX3ConsensusNode.user_id).distinct().all()
            if row and row[0]
        }
        if chunk_operator_ids - users_with_nodes:
            bridge = _ensure_bridge_operator_contract()
            for user_id in sorted(chunk_operator_ids - users_with_nodes):
                db.session.add(
                    IX3ConsensusNode(
                        user_id=user_id,
                        contract_id=bridge.id,
                        mode="pow",
                        work_submitted=1,
                        last_heartbeat=datetime.utcnow(),
                    )
                )
                created += 1

    safe_commit(db.session)
    total = IX3ConsensusNode.query.count()
    logger.info("IX3 consensus node sync: created=%s total=%s", created, total)
    return {
        "synced": True,
        "created": created,
        "total": total,
        "message": f"Registered {total} consensus node(s)",
    }


def _get_or_create_node(user_id, contract_id, mode):
    node = (
        IX3ConsensusNode.query.filter_by(user_id=user_id, contract_id=contract_id, mode=mode)
        .order_by(IX3ConsensusNode.id.desc())
        .first()
    )
    if node:
        return node
    node = IX3ConsensusNode(user_id=user_id, contract_id=contract_id, mode=mode)
    db.session.add(node)
    safe_commit(db.session)
    return node


def submit_pow_work(user_id, contract_id, cycles):
    cycles = max(1, int(cycles or 0))
    contract = IX3SmartContract.query.get(contract_id)
    if not contract:
        raise ValueError("Contract not found")

    node = _get_or_create_node(user_id, contract_id, "pow")
    node.work_submitted = int(node.work_submitted or 0) + cycles * contract.pow_difficulty
    node.last_heartbeat = datetime.utcnow()

    event = IX3ConsensusEvent(
        contract_id=contract_id,
        node_id=node.id,
        event_type="pow",
        payload={"cycles": cycles, "difficulty": contract.pow_difficulty},
    )
    db.session.add(event)
    safe_commit(db.session)
    log_event("consensus.pow", {"contract_id": contract_id, "user_id": user_id, "cycles": cycles})
    return {"node": node.to_dict(), "event": event.to_dict()}


def delegate_pos_stake(user_id, contract_id, stake_amount):
    stake_amount = Decimal(str(stake_amount or 0))
    if stake_amount <= 0:
        raise ValueError("Stake amount must be positive")
    contract = IX3SmartContract.query.get(contract_id)
    if not contract:
        raise ValueError("Contract not found")

    node = _get_or_create_node(user_id, contract_id, "pos")
    node.stake_amount = (node.stake_amount or Decimal("0")) + stake_amount
    node.last_heartbeat = datetime.utcnow()
    db.session.add(node)

    event = IX3ConsensusEvent(
        contract_id=contract_id,
        node_id=node.id,
        event_type="pos",
        payload={"stake": str(stake_amount)},
    )
    db.session.add(event)
    safe_commit(db.session)
    log_event("consensus.pos", {"contract_id": contract_id, "user_id": user_id, "stake": _decimal_str(stake_amount)})
    return {"node": node.to_dict(), "event": event.to_dict()}


def cancel_ix3_contract(user_id, contract_id):
    contract = IX3SmartContract.query.get(contract_id)
    if not contract:
        raise ValueError("Contract not found")
    if contract.owner_id != user_id:
        raise ValueError("You do not own this contract")
    if (contract.status or "").lower() in {"cancelled", "executed", "failed", "passed"}:
        raise ValueError("Contract can no longer be cancelled")

    contract.status = "cancelled"
    contract.updated_at = datetime.utcnow()
    db.session.add(contract)
    safe_commit(db.session)
    log_event("contract.cancel", {"user_id": user_id, "contract_id": contract_id})
    return contract.to_dict()


def bridge_itc_exchange(user_id, action, amount, asset=None, contact=None, notes=None):
    action = (action or "").lower()
    amount = Decimal(str(amount or 0))
    if amount <= 0:
        raise ValueError("Amount must be positive")

    ruleset = _get_ruleset()
    state = hybrid_user_state(user_id)
    db_user = db.session.query(User).filter(User.id == int(user_id)).with_for_update().first()
    if not db_user:
        raise ValueError("User not found for IX3 exchange")
    musicchain = _get_musicchain_account(lock=True)
    user_mccc = _d(db_user.mccc_balance)
    user_itc = _d(db_user.itc_balance)
    user_fuel = _d(db_user.fuel_balance)
    user_gas = _d(db_user.gas_balance)
    proof_ref = hashlib.sha256(f"{user_id}:{time.time()}:{action}".encode()).hexdigest()[:32]

    if action == "convert":
        if amount < IX3_MIN_CONVERT_MCCC:
            raise ValueError(f"Minimum contribution is {IX3_MIN_CONVERT_MCCC} McCC")
        if user_mccc < amount:
            raise ValueError("Insufficient McCC balance")

        conversion = _simulate_convert(amount, ruleset)
        entry_fee = conversion["entry_fee"]
        minted_itc = conversion["minted_itc"]
        minted_mc = conversion["minted_mc"]
        itc_burn_fee = conversion["itc_fee"]
        pool_mc = conversion["pool"]["mccc"]
        pool_fuel = conversion["pool"]["fuel"]
        pool_gas = conversion["pool"]["gas"]
        fuel_required = conversion["fuel_required"]
        gas_required = conversion["gas_required"]
        if user_fuel < fuel_required:
            raise ValueError("Insufficient FUEL balance")
        if user_gas < gas_required:
            raise ValueError("Insufficient GAS balance")
        _push_pool(mc=pool_mc, fuel=pool_fuel, gas=pool_gas)

        treasury_before = _treasury_itc_available(musicchain)
        _debit_treasury_itc(musicchain, minted_itc)
        _credit_treasury_mccc(musicchain, amount)

        current_mc = _d(getattr(db_user, "mc_balance", 0))
        new_mc_balance = current_mc + minted_mc
        db_user.mccc_balance = float(user_mccc - amount)
        db_user.fuel_balance = float(user_fuel - fuel_required)
        db_user.gas_balance = float(user_gas - gas_required)
        db_user.itc_balance = float(user_itc + minted_itc)
        db_user.mc_balance = float(new_mc_balance)
        db.session.add(db_user)

        musicchain.musicchain_balance_fuel = float(
            _d(musicchain.musicchain_balance_fuel) + fuel_required
        )
        musicchain.musicchain_balance_gas = float(
            _d(musicchain.musicchain_balance_gas) + gas_required
        )
        db.session.add(musicchain)

        update_user_state(
            user_id,
            mccc=_d(db_user.mccc_balance),
            itc=_d(db_user.itc_balance),
            mc=new_mc_balance,
            fuel=_d(db_user.fuel_balance),
            gas=_d(db_user.gas_balance),
        )
        tx = IX3TunnelExchange(
            user_id=user_id,
            direction="convert",
            amount_mccc=amount,
            amount_itc=minted_itc,
            status="settled",
            proof_ref=proof_ref,
            meta={
                "mc_generated": str(minted_mc),
                "entry_fee_mccc": str(entry_fee),
                "itc_fee": str(itc_burn_fee),
                "pool_push": {
                    "mccc": str(pool_mc),
                    "fuel": str(pool_fuel),
                    "gas": str(pool_gas),
                },
                "requirements": {
                    "fuel": str(fuel_required),
                    "gas": str(gas_required),
                },
                "notes": notes or "",
            },
        )
        db.session.add(tx)
        db.session.add(
            BridgeTransaction(
                user_id=user_id,
                direction="ascend",
                mccc_used=amount,
                itc_generated=minted_itc,
                mc_generated=minted_mc,
                tunnel_hash=proof_ref,
            )
        )
        _log_musicchain_entry(
            user_id,
            mccc_delta=-amount,
            fuel_delta=-pool_fuel,
            gas_delta=-pool_gas,
            itc_delta=minted_itc,
            reason="ix3_bridge_convert",
            payload={
                "entry_fee": str(entry_fee),
                "itc_fee": str(itc_burn_fee),
                "pool_push": {
                    "mccc": str(pool_mc),
                    "fuel": str(pool_fuel),
                    "gas": str(pool_gas),
                },
                "treasury_itc_before": str(treasury_before),
                "treasury_itc_after": str(_treasury_itc_available(musicchain)),
                "proof": proof_ref,
            },
        )
        _record_manual_chunk_event("activist", user_id, mccc=amount, event_type="ix3_exchange_convert")
        _record_manual_chunk_event("musicchain", None, mccc=pool_mc, fuel=pool_fuel, gas=pool_gas, event_type="ix3_exchange_convert")
        safe_commit(db.session)
        log_event(
            "ix3.exchange.convert",
            {
                "user_id": user_id,
                "itc": _decimal_str(minted_itc),
                "mc": _decimal_str(minted_mc),
                "entry_fee": _decimal_str(entry_fee),
                "proof": proof_ref,
            },
        )
        _maybe_spawn_chunk_contracts(user_id)
        return {
            "status": "settled",
            "itc": str(minted_itc),
            "mc": str(minted_mc),
            "entry_fee": str(entry_fee),
            "fuel_required": str(fuel_required),
            "gas_required": str(gas_required),
            "treasury_itc": _decimal_str(_treasury_itc_available(musicchain)),
            "proof": proof_ref,
        }

    if action in {"offramp", "cashout"}:
        raise ValueError("External off-ramp is disabled. Only internal McCC/ITC conversion is supported.")

    raise ValueError("Unsupported exchange action")


def ix3_exchange_crypto(user_id, token_type, amount, asset=None, address=None, notes=None):
    raise ValueError("External crypto exchange is disabled.")


def ix3_cancel_exchange(exchange_id, user_id):
    record = (
        db.session.query(IX3TunnelExchange)
        .filter(IX3TunnelExchange.id == int(exchange_id))
        .with_for_update()
        .first()
    )
    if not record:
        raise ValueError("Exchange not found")
    if record.user_id != user_id:
        raise ValueError("Cannot cancel another user's request")
    if record.status not in ("pending", "requested"):
        raise ValueError("Exchange already processed")

    db_user = db.session.query(User).filter(User.id == int(user_id)).with_for_update().first()
    if not db_user:
        raise ValueError("User not found")

    if record.direction == "offramp":
        refund = _d(record.amount_itc or 0)
        db_user.itc_balance = float(_d(db_user.itc_balance) + refund)
        update_user_state(user_id, itc=_d(db_user.itc_balance))
        _log_musicchain_entry(
            user_id,
            mccc_delta=0,
            fuel_delta=0,
            gas_delta=0,
            itc_delta=refund,
            reason="ix3_bridge_cancel_offramp",
            payload={"exchange_id": record.id, "refund": str(refund)},
        )
    elif record.direction == "crypto":
        meta = record.meta or {}
        token_type = (meta.get("token_type") or "itc").lower()
        requested_amount = _d(meta.get("requested_amount") or record.amount_itc or 0)
        if token_type == "mccc":
            db_user.mccc_balance = float(_d(db_user.mccc_balance) + requested_amount)
            _log_musicchain_entry(
                user_id,
                mccc_delta=requested_amount,
                fuel_delta=0,
                gas_delta=0,
                itc_delta=0,
                reason="ix3_bridge_cancel_crypto_mccc",
                payload={"exchange_id": record.id, "refund": str(requested_amount)},
            )
        elif token_type == "itc":
            db_user.itc_balance = float(_d(db_user.itc_balance) + requested_amount)
            update_user_state(user_id, itc=_d(db_user.itc_balance))
            _log_musicchain_entry(
                user_id,
                mccc_delta=0,
                fuel_delta=0,
                gas_delta=0,
                itc_delta=requested_amount,
                reason="ix3_bridge_cancel_crypto_itc",
                payload={"exchange_id": record.id, "refund": str(requested_amount)},
            )
        elif token_type == "mc":
            new_mc = _d(getattr(db_user, "mc_balance", 0) or 0) + requested_amount
            db_user.mc_balance = float(new_mc)
            db.session.add(db_user)
            update_user_state(user_id, mc=new_mc)
            _log_musicchain_entry(
                user_id,
                mccc_delta=0,
                fuel_delta=0,
                gas_delta=0,
                itc_delta=0,
                reason="ix3_bridge_cancel_crypto_mc",
                payload={"exchange_id": record.id, "refund": str(requested_amount)},
            )
        else:
            raise ValueError("Unsupported token type for refund")
    else:
        raise ValueError("Unsupported exchange type")

    record.status = "cancelled"
    safe_commit(db.session)
    log_event("ix3.exchange.cancel", {"exchange_id": record.id, "user_id": user_id})
    return record


_IX3_TABLES_READY = False
_IX3_TABLES_RETRY_AT = 0.0


def _ensure_ix3_chunk_tables():
    """Create IX3 tables once, on one connection. A failed attempt waits 60s before retrying."""
    global _IX3_TABLES_READY, _IX3_TABLES_RETRY_AT
    if _IX3_TABLES_READY:
        return
    import time

    now = time.time()
    if now < _IX3_TABLES_RETRY_AT:
        return
    logger = logging.getLogger(__name__)
    models = (
        IX3ChunkTracker,
        IX3ChunkRecord,
        IX3ChunkAuditLog,
        IX3TunnelExchange,
        IX3SmartContract,
        IX3ConsensusNode,
        BridgeTransaction,
        IX3SwapLog,
        IX3RuleSet,
        UserActiveChainBlock,
        UserPassiveChainBlock,
        MusicChainGlobalBlock,
    )
    try:
        with db.engine.connect() as conn:
            for model in models:
                model.__table__.create(bind=conn, checkfirst=True)
        _IX3_TABLES_READY = True
    except Exception as exc:
        _IX3_TABLES_RETRY_AT = time.time() + 60
        logger.warning("Could not ensure IX3 tables: %s", exc)


def ix3_dashboard_snapshot(user_id, log_limit=31, *, is_admin=False):
    _ensure_ix3_chunk_tables()
    ruleset = _get_ruleset()
    state = hybrid_user_state(user_id)
    db_user = User.query.get(user_id)
    if db_user:
        mccc_bal = _d(db_user.mccc_balance)
        itc_bal = _d(db_user.itc_balance)
        mc_bal = state.get("mc", Decimal("0"))
        fuel_bal = _d(db_user.fuel_balance)
        gas_bal = _d(db_user.gas_balance)
        update_user_state(user_id, mccc=mccc_bal, itc=itc_bal, mc=mc_bal)
        state = {"mccc": mccc_bal, "itc": itc_bal, "mc": mc_bal, "fuel": fuel_bal, "gas": gas_bal}
    contracts = (
        IX3SmartContract.query.order_by(IX3SmartContract.created_at.desc()).limit(310).all()
    )
    validators = (
        IX3ConsensusNode.query.order_by(IX3ConsensusNode.last_heartbeat.desc()).limit(12).all()
    )
    exchanges = (
        IX3TunnelExchange.query.order_by(IX3TunnelExchange.created_at.desc()).limit(10).all()
    )

    pow_hashrate = sum(int(node.work_submitted or 0) for node in validators if node.mode == "pow")
    pos_stake = sum(Decimal(node.stake_amount or 0) for node in validators if node.mode == "pos")
    preview_amount = IX3_MIN_CONVERT_MCCC
    preview_conversion = _simulate_convert(preview_amount, ruleset)

    contracts_payload = []
    for c in contracts:
        owner = User.query.get(c.owner_id) if c.owner_id else None
        payload = c.to_dict()
        payload["owner_username"] = owner.username if owner else None
        try:
            payload["contract_json"] = json.dumps(payload, default=str, separators=(",", ":"))
        except (TypeError, ValueError):
            payload["contract_json"] = "{}"
        contracts_payload.append(payload)

    exchange_rows = []
    latest_exchange_payload = None
    for ex in exchanges:
        user = User.query.get(ex.user_id) if ex.user_id else None
        try:
            payload = ex.to_dict()
        except Exception as exc:
            logger.warning("Skipping malformed IX3 exchange %s: %s", getattr(ex, "id", "?"), exc)
            continue
        payload["user"] = user.username if user else ex.user_id
        payload["meta"] = ex.meta or {}
        exchange_rows.append(payload)
        if latest_exchange_payload is None and ex.user_id == user_id:
            latest_exchange_payload = {
                "direction": ex.direction,
                "amount_mccc": payload.get("amount_mccc"),
                "amount_itc": payload.get("amount_itc"),
                "asset": ex.asset,
                "status": ex.status,
                "proof_ref": ex.proof_ref,
                "meta": ex.meta or {},
                "created_at": payload.get("created_at"),
            }

    recent_tx = []
    for tx in BridgeTransaction.query.order_by(BridgeTransaction.created_at.desc()).limit(10).all():
        user = User.query.get(tx.user_id) if tx.user_id else None
        recent_tx.append({
            "id": tx.id,
            "user_id": tx.user_id,
            "user": user.username if user else tx.user_id,
            "direction": tx.direction,
            "mccc_used": _decimal_str(tx.mccc_used),
            "itc_generated": _decimal_str(tx.itc_generated),
            "mc_generated": _decimal_str(tx.mc_generated),
            "created_at": tx.created_at.isoformat() if tx.created_at else None,
        })

    swap_rows = (
        IX3SwapLog.query.order_by(IX3SwapLog.created_at.desc()).limit(25).all()
    )
    swap_logs = []
    swap_volume = Decimal("0")
    for swap in swap_rows:
        user = User.query.get(swap.user_id) if swap.user_id else None
        amount_out = _d(swap.amount_out or 0)
        swap_volume += amount_out
        swap_logs.append({
            "id": swap.id,
            "user": user.username if user else swap.user_id,
            "from": swap.from_symbol,
            "to": swap.to_symbol,
            "amount_in": _decimal_str(swap.amount_in),
            "amount_out": _decimal_str(swap.amount_out),
            "pool_itc": _decimal_str(swap.pool_itc_reserve),
            "pool_mc": _decimal_str(swap.pool_mc_reserve),
            "created_at": swap.created_at.isoformat() if swap.created_at else None,
        })

    state_payload = {k: _decimal_str(v) for k, v in state.items()}
    for key in ("fuel", "gas", "mc"):
        state_payload.setdefault(key, "0")

    show_own_creator_chunk = _user_is_creator(user_id)
    # MusicChain passive is a global background meter on iX3 (visible to everyone).
    show_musicchain_global = True
    chunk_progress = _compute_user_chunk_progress(user_id)
    global_chunk_progress = _compute_chunk_progress()
    user_chunk_breakdown = _build_user_chunk_breakdown(user_id, chunk_progress)
    try:
        chunk_history = _build_chunk_history(
            user_id,
            user_chunk_breakdown,
            include_own_artist_passive=show_own_creator_chunk,
        )
    except Exception as exc:
        logger.warning("Could not build chunk history for user %s: %s", user_id, exc)
        chunk_history = {"activist": [], "artist": [], "musicchain": []}
    try:
        stacking_dashboard = _build_stacking_dashboard(user_id)
    except Exception as exc:
        logger.warning("Could not build stacking dashboard for user %s: %s", user_id, exc)
        stacking_dashboard = {}
    pending_chunk_blocks = 0
    try:
        pending_chunk_blocks = (
            db.session.query(func.count(_BlockModel.id))
            .outerjoin(IX3ChunkAuditLog, IX3ChunkAuditLog.block_id == _BlockModel.id)
            .filter(IX3ChunkAuditLog.block_id.is_(None))
            .scalar()
        ) or 0
    except Exception as exc:
        logging.getLogger(__name__).warning("Could not count pending chunk blocks: %s", exc)
    musicchain = _get_musicchain_account()
    onchain_treasury = _sync_onchain_treasury()
    treasury_itc = _d(onchain_treasury.balance_itc or 0)
    offchain_itc = _d(getattr(musicchain, "musicchain_balance_itc", 0) if musicchain else 0)
    mc_supply = _get_total_mc_supply()
    valuations = {
        "mccc": _decimal_str(MCCC_PER_ITC),
        "fuel": _decimal_str(FUEL_PER_ITC),
        "gas": _decimal_str(GAS_PER_ITC),
        "mccc_per_itc": _decimal_str(MCCC_PER_ITC),
        "fuel_per_itc": _decimal_str(FUEL_PER_ITC),
        "gas_per_itc": _decimal_str(GAS_PER_ITC),
        "min_lot": _decimal_str(IX3_MIN_CONVERT_MCCC),
    }

    return {
        "state": state_payload,
        "user_balances": {
            "mccc": _decimal_str(state.get("mccc", 0)),
            "itc": _decimal_str(state.get("itc", 0)),
            "mc": _decimal_str(state.get("mc", 0)),
            "fuel": _decimal_str(state.get("fuel", 0)),
            "gas": _decimal_str(state.get("gas", 0)),
        },
        "logs": show_log(log_limit),
        "contracts": contracts_payload,
        "validators": [v.to_dict() for v in validators],
        "exchanges": exchange_rows,
        "last_exchange": latest_exchange_payload,
        "metrics": {
            "pow_hashrate": pow_hashrate,
            "pos_stake": _decimal_str(pos_stake),
            "active_contracts": len(contracts),
        },
        "ruleset": {
            "alpha": _decimal_str(ruleset.alpha_ratio),
            "beta": _decimal_str(ruleset.beta_ratio),
            "gamma": _decimal_str(ruleset.gamma_ratio),
            "bonus": _decimal_str(ruleset.max_bonus),
            "mc_mint_ratio": _decimal_str(ruleset.mc_mint_ratio),
        },
        "exchange_preview": {
            "mccc_in": _decimal_str(preview_amount),
            "entry_fee": _decimal_str(preview_conversion["entry_fee"]),
            "net_mccc": _decimal_str(preview_conversion["net_amount"]),
            "itc_out": _decimal_str(preview_conversion["minted_itc"]),
            "mc_minted": _decimal_str(preview_conversion["minted_mc"]),
            "fuel_required": _decimal_str(preview_conversion["fuel_required"]),
            "gas_required": _decimal_str(preview_conversion["gas_required"]),
            "pool_push": {
                "mccc": _decimal_str(preview_conversion["pool"]["mccc"]),
                "fuel": _decimal_str(preview_conversion["pool"]["fuel"]),
                "gas": _decimal_str(preview_conversion["pool"]["gas"]),
            },
        },
        "resource_pool": {
            "McCC": _decimal_str(i3_resource_pool.get("McCC", 0)),
            "FUEL": _decimal_str(i3_resource_pool.get("FUEL", 0)),
            "GAS": _decimal_str(i3_resource_pool.get("GAS", 0)),
        },
        "token_supply": {
            "treasury_itc": _decimal_str(treasury_itc),
            "offchain_itc": _decimal_str(offchain_itc),
            "mc_supply": _decimal_str(mc_supply),
            "swap_velocity": _decimal_str(swap_volume),
        },
        "valuations": valuations,
        "requirements": {
            "subblock": {
                "McCC": _decimal_str(SUBBLOCK_REQUIREMENTS.get("McCC")),
                "FUEL": _decimal_str(SUBBLOCK_REQUIREMENTS.get("FUEL")),
                "GAS": _decimal_str(SUBBLOCK_REQUIREMENTS.get("GAS")),
            },
            "i3_block": {
                "McCC": _decimal_str(iThreeBlock_REQUIREMENTS.get("McCC")),
                "FUEL": _decimal_str(iThreeBlock_REQUIREMENTS.get("FUEL")),
                "GAS": _decimal_str(iThreeBlock_REQUIREMENTS.get("GAS")),
            },
            "itc_subblocks_per_block": ITC_SUBBLOCKS_PER_BLOCK,
            "itc_blocks_per_main": ITC_BLOCKS_PER_MAIN_BLOCK,
        },
        "recent_transactions": recent_tx,
        "chunks": chunk_progress,
        "global_chunks": global_chunk_progress,
        "user_chunks": user_chunk_breakdown,
        "chunk_history": chunk_history,
        "chunk_display": {
            "show_creator": show_own_creator_chunk,
            "show_musicchain": show_musicchain_global,
        },
        "swap_logs": swap_logs,
        "stacking_dashboard": stacking_dashboard,
        "pending_chunk_blocks": int(pending_chunk_blocks),
        "current_user_id": user_id,
        "main_block_progress": _safe_main_block_progress(),
    }


def _safe_main_block_progress():
    try:
        return get_main_block_progress()
    except Exception as exc:
        logger.warning("Could not load main block progress: %s", exc)
        return {
            "available": 0,
            "required": ITC_BLOCKS_PER_MAIN_BLOCK,
            "remaining": ITC_BLOCKS_PER_MAIN_BLOCK,
            "percent": 0,
        }


def ix3_distribute_rewards(contract_id, reward_pool=None):
    contract = IX3SmartContract.query.get(contract_id)
    if not contract:
        raise ValueError("Contract not found")

    nodes = IX3ConsensusNode.query.filter_by(contract_id=contract_id).all()
    if not nodes:
        return {"contract_id": contract_id, "rewards": []}

    total_work = sum(max(0, node.work_submitted or 0) for node in nodes)
    total_stake = sum(_d(node.stake_amount or 0) for node in nodes)

    pool = _d(reward_pool or contract.pos_requirement or 0)
    if pool <= 0:
        pool = Decimal("1")
    ruleset = _get_ruleset()
    pool *= _d(ruleset.max_bonus or 1)

    rewards = []
    for node in nodes:
        pow_weight = Decimal(node.work_submitted or 0)
        pow_weight = pow_weight / Decimal(total_work) if total_work else Decimal("0")
        pos_weight = _d(node.stake_amount or 0)
        pos_weight = pos_weight / total_stake if total_stake else Decimal("0")

        if total_work and total_stake:
            weight = (pow_weight + pos_weight) / Decimal("2")
        elif total_work:
            weight = pow_weight
        elif total_stake:
            weight = pos_weight
        else:
            weight = Decimal("0")

        reward_amount = _q(pool * weight)
        node.reward_share = float(_d(node.reward_share or 0) + reward_amount)

        event = IX3ConsensusEvent(
            contract_id=contract_id,
            node_id=node.id,
            event_type="consensus.reward",
            payload={
                "reward": _decimal_str(reward_amount),
                "user_id": node.user_id,
                "pow_weight": _decimal_str(pow_weight),
                "pos_weight": _decimal_str(pos_weight),
            },
        )
        db.session.add(event)
        rewards.append(event.to_dict())

    safe_commit(db.session)
    log_event(
        "consensus.reward.distributed",
        {"contract_id": contract_id, "count": len(rewards), "pool": _decimal_str(pool)},
    )
    _record_manual_chunk_event("musicchain", None, mccc=pool, event_type="consensus_reward")
    return {"contract_id": contract_id, "rewards": rewards}


# Treasury opening balances after genesis blocks #0 and #1 (before MusicChainLog replay).
# Block #0: +31 ITC, +213 McCC, −103 FUEL (setup cost), −301 GAS (setup cost)
# Block #1 pentablock-genesis seeds: +31 FUEL, +93 GAS, +52 McCC
MUSICCHAIN_GENESIS_BALANCES = {
    "itc": 31.0,
    "mccc": 265.0,   # 213 + 52
    "fuel": -72.0,   # -103 + 31
    "gas": -208.0,   # -301 + 93
}

# Display / persistence quantum — suppress float integration noise below 1e-6.
TREASURY_BALANCE_DECIMALS = 9
TREASURY_BALANCE_EPS = Decimal("0.000001")


def _quantize_treasury(value, places: int = TREASURY_BALANCE_DECIMALS) -> float:
    step = Decimal(10) ** -int(places)
    return float(_d(value).quantize(step, rounding=ROUND_HALF_UP))


def _treasury_balance_changed(old: float, new: float) -> bool:
    return abs(_d(new) - _d(old)) >= TREASURY_BALANCE_EPS


def credit_musicchain_treasury_from_log(
    musicchain,
    *,
    reason: str,
    mccc: float = 0,
    fuel: float = 0,
    gas: float = 0,
    itc: float = 0,
    session=None,
    user_id=None,
    track_id=None,
    write_log: bool = False,
    log_payload=None,
) -> dict:
    """
    Apply MusicChain treasury movement from a log-shaped event.

    Uses _treasury_balance_delta for the ORM columns (authoritative sign mapping).
    When write_log=True, stores the raw deltas on MusicChainLog for replay.
    """
    dm, df, dg, di = _treasury_balance_delta(reason, mccc, fuel, gas, itc)
    sess = session or db.session

    if musicchain is not None:
        if dm:
            musicchain.musicchain_balance_mccc = _quantize_treasury(
                float(getattr(musicchain, "musicchain_balance_mccc", 0) or 0) + dm
            )
        if df:
            musicchain.musicchain_balance_fuel = _quantize_treasury(
                float(getattr(musicchain, "musicchain_balance_fuel", 0) or 0) + df
            )
        if dg:
            musicchain.musicchain_balance_gas = _quantize_treasury(
                float(getattr(musicchain, "musicchain_balance_gas", 0) or 0) + dg
            )
        if di:
            musicchain.musicchain_balance_itc = _quantize_treasury(
                float(getattr(musicchain, "musicchain_balance_itc", 0) or 0) + di
            )
        sess.add(musicchain)

    if write_log:
        entry = MusicChainLog(
            user_id=user_id,
            track_id=track_id,
            mccc_delta=float(mccc or 0),
            fuel_delta=float(fuel or 0),
            gas_delta=float(gas or 0),
            itc_delta=float(itc or 0),
            timestamp=datetime.utcnow(),
            reason=reason,
            data=json.dumps(log_payload or {}, default=str) if log_payload else None,
        )
        sess.add(entry)

    return {"mccc": dm, "fuel": df, "gas": dg, "itc": di}

PASSIVE_BURN_REASONS = (
    "burned_TInteraction_passive_resource",
    "burned_PInteraction_passive_resource",
    "burned_listening_playtime_resource",
)


def aggregate_musicchain_burned_from_logs(
    reason_patterns: tuple[str, ...] = PASSIVE_BURN_REASONS,
    *,
    track_ids=None,
    user_ids=None,
) -> dict[str, float]:
    """Sum treasury-credited passive burns from MusicChainLog (actual on-chain ledger)."""
    from sqlalchemy import or_

    patterns = tuple(p for p in (reason_patterns or PASSIVE_BURN_REASONS) if p)
    if not patterns:
        return {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0, "total": 0.0}

    filters = []
    for pattern in patterns:
        pat = str(pattern).strip()
        if "%" in pat:
            filters.append(MusicChainLog.reason.like(pat))
        else:
            filters.append(MusicChainLog.reason == pat)

    query = db.session.query(
        MusicChainLog.reason,
        MusicChainLog.mccc_delta,
        MusicChainLog.fuel_delta,
        MusicChainLog.gas_delta,
        MusicChainLog.itc_delta,
    ).filter(or_(*filters))

    if track_ids:
        ids = [int(x) for x in track_ids if x is not None]
        if ids:
            query = query.filter(MusicChainLog.track_id.in_(ids))
    if user_ids:
        ids = [int(x) for x in user_ids if x is not None]
        if ids:
            query = query.filter(MusicChainLog.user_id.in_(ids))

    totals = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
    for reason, mccc, fuel, gas, itc in query.all():
        tm, tf, tg, ti = _treasury_balance_delta(reason, mccc, fuel, gas, itc)
        totals["mccc"] += float(tm or 0)
        totals["fuel"] += float(tf or 0)
        totals["gas"] += float(tg or 0)
        totals["itc"] += float(ti or 0)
    totals["total"] = totals["mccc"] + totals["fuel"] + totals["gas"] + totals["itc"]
    return totals

# IX3 bridge/swap logs store user-centric deltas; invert when reconstructing treasury balances.
_IX3_TREASURY_INVERT_REASONS = {
    "ix3_bridge_convert",
    "ix3_bridge_return",
    "ix3_swap_itc_to_mc",
    "ix3_swap_mc_to_itc",
    "ix3_bridge_offramp",
}

_IX3_TREASURY_ZERO_MCCC_REASONS = {
    "ix3_bridge_return",
    "ix3_swap_itc_to_mc",
    "ix3_swap_mc_to_itc",
    "ix3_bridge_offramp",
}

# Settlement / chunk-pipeline logs — not treasury balance movements.
_TREASURY_LOG_SKIP_REASONS = {
    "claim_reward_generation",
    "claim_reward_daily",
    "claim_reward_both",
    "live_session_create_creator",
    "itc.exchange.crypto.request",
}

# User-centric logs; invert to treasury balance deltas (mirror live DB writers).
_USER_CENTRIC_TREASURY_INVERT_REASONS = _IX3_TREASURY_INVERT_REASONS | {
    "itc.exchange.convert",
}

# User fuel cost flows into MusicChain treasury (upload gate fee).
_TREASURY_USER_FUEL_CREDIT_REASONS = {
    "track_upload",
}

# Chain-leg credits from live session creation (creator leg logged separately; skipped).
_TREASURY_CHAIN_CREDIT_REASONS = {
    "live_session_create",
}


def _treasury_log_is_skipped(reason_key: str) -> bool:
    if reason_key in _TREASURY_LOG_SKIP_REASONS:
        return True
    if reason_key.startswith("ix3_bridge_crypto_request_"):
        return True
    if reason_key.startswith("ix3_bridge_cancel_"):
        return True
    return False


def _treasury_credit_magnitude(delta: float) -> float:
    """Normalize user-side burn logs (negative) to treasury credits (positive)."""
    value = float(delta or 0)
    return abs(value) if value < 0 else value


def _treasury_balance_delta(reason, mccc, fuel, gas, itc):
    """Map a MusicChainLog row to MusicChain treasury balance deltas."""
    mccc = float(mccc or 0)
    fuel = float(fuel or 0)
    gas = float(gas or 0)
    itc = float(itc or 0)
    reason_key = (reason or "").strip().lower()

    if _treasury_log_is_skipped(reason_key):
        return 0.0, 0.0, 0.0, 0.0

    if reason_key.startswith("burned_") or reason_key == "burned_exchange_fee":
        # Passive burns credit the treasury (less negative → zero → positive).
        return mccc, _treasury_credit_magnitude(fuel), _treasury_credit_magnitude(gas), itc

    if reason_key in _TREASURY_USER_FUEL_CREDIT_REASONS:
        # Upload spends user fuel; treasury receives the magnitude.
        return 0.0, _treasury_credit_magnitude(fuel), 0.0, 0.0

    if reason_key in _TREASURY_CHAIN_CREDIT_REASONS:
        return (
            mccc,
            _treasury_credit_magnitude(fuel),
            _treasury_credit_magnitude(gas),
            itc,
        )

    if reason_key in _USER_CENTRIC_TREASURY_INVERT_REASONS:
        treasury_mccc = 0.0 if reason_key in _IX3_TREASURY_ZERO_MCCC_REASONS else -mccc
        return treasury_mccc, -fuel, -gas, -itc

    return mccc, fuel, gas, itc


def _walk_musicchain_treasury_logs(max_logs=200000):
    """
    Replay MusicChainLog into running treasury balances.
    Returns (running, highest, lowest) or None when the log is missing/too large.
    """
    tokens = ("itc", "mccc", "fuel", "gas")
    try:
        log_count = db.session.query(func.count(MusicChainLog.id)).scalar() or 0
        if not log_count or log_count > max_logs:
            return None

        running = dict(MUSICCHAIN_GENESIS_BALANCES)
        highest = dict(MUSICCHAIN_GENESIS_BALANCES)
        lowest = dict(MUSICCHAIN_GENESIS_BALANCES)

        rows = (
            db.session.query(
                MusicChainLog.reason,
                MusicChainLog.itc_delta,
                MusicChainLog.mccc_delta,
                MusicChainLog.fuel_delta,
                MusicChainLog.gas_delta,
            )
            .order_by(MusicChainLog.id.asc())
            .all()
        )

        for reason, itc_d, mccc_d, fuel_d, gas_d in rows:
            dm, df, dg, di = _treasury_balance_delta(reason, mccc_d, fuel_d, gas_d, itc_d)
            running["itc"] += di
            running["mccc"] += dm
            running["fuel"] += df
            running["gas"] += dg
            for token in tokens:
                if running[token] > highest[token]:
                    highest[token] = running[token]
                if running[token] < lowest[token]:
                    lowest[token] = running[token]

        return running, highest, lowest
    except Exception as exc:
        logger.warning("Treasury log replay failed: %s", exc)
        return None


def compute_musicchain_treasury_balances(fallback_balances=None, max_logs=200000):
    """
    Reconstruct live McCC/FUEL/GAS treasury balances from MusicChainLog history.
    ITC may include I3MainBlock mints that are not logged — callers should merge
    musicchain_balance_itc from the DB when displaying ITC.
    """
    walked = _walk_musicchain_treasury_logs(max_logs=max_logs)
    if walked:
        running, _, _ = walked
        return {token: float(running[token]) for token in ("itc", "mccc", "fuel", "gas")}

    fallback = fallback_balances or {}
    return {
        token: float(fallback.get(token, MUSICCHAIN_GENESIS_BALANCES[token]) or 0)
        for token in ("itc", "mccc", "fuel", "gas")
    }


def sync_musicchain_treasury_balances(musicchain=None, persist=True, max_logs=200000):
    """
    Align musicchain_balance_mccc/fuel/gas with log reconstruction.
    ITC is left on the DB column (I3 main-block mints are not always logged).
    """
    mc = musicchain or _get_musicchain_account()
    if not mc:
        return None

    fallback = {
        "itc": _quantize_treasury(float(getattr(mc, "musicchain_balance_itc", 0) or 0)),
        "mccc": _quantize_treasury(float(getattr(mc, "musicchain_balance_mccc", 0) or 0)),
        "fuel": _quantize_treasury(float(getattr(mc, "musicchain_balance_fuel", 0) or 0)),
        "gas": _quantize_treasury(float(getattr(mc, "musicchain_balance_gas", 0) or 0)),
    }

    walked = _walk_musicchain_treasury_logs(max_logs=max_logs)
    replay_ok = walked is not None
    if walked:
        running, _, _ = walked
        reconstructed = {
            token: _quantize_treasury(running[token])
            for token in ("itc", "mccc", "fuel", "gas")
        }
    else:
        reconstructed = dict(fallback)

    synced = {
        "itc": fallback["itc"],
        "mccc": reconstructed["mccc"],
        "fuel": reconstructed["fuel"],
        "gas": reconstructed["gas"],
        "replay_ok": replay_ok,
        "changed": False,
    }

    if not replay_ok:
        return synced

    changed = False
    for token in ("mccc", "fuel", "gas"):
        field = f"musicchain_balance_{token}"
        new_value = float(synced[token])
        old_value = float(getattr(mc, field, 0) or 0)
        if _treasury_balance_changed(old_value, new_value):
            setattr(mc, field, new_value)
            changed = True

    synced["changed"] = changed

    if changed and persist:
        db.session.add(mc)
        try:
            db.session.flush()
        except Exception as exc:
            logger.warning("Treasury sync persist failed: %s", exc)
            db.session.rollback()
            synced["changed"] = False
            synced["mccc"] = fallback["mccc"]
            synced["fuel"] = fallback["fuel"]
            synced["gas"] = fallback["gas"]
            return synced

    return synced


def compute_musicchain_balance_extremes(current_balances, max_logs=200000):
    """
    Reconstruct treasury high/low balances from genesis + MusicChainLog history.
    Falls back to genesis vs current when the log is missing or too large.
    """
    tokens = ("itc", "mccc", "fuel", "gas")
    current = {token: float(current_balances.get(token, 0) or 0) for token in tokens}
    fallback_high = {token: max(MUSICCHAIN_GENESIS_BALANCES[token], current[token]) for token in tokens}
    fallback_low = {token: min(MUSICCHAIN_GENESIS_BALANCES[token], current[token]) for token in tokens}

    walked = _walk_musicchain_treasury_logs(max_logs=max_logs)
    if not walked:
        return fallback_high, fallback_low

    _, highest, lowest = walked
    for token in tokens:
        highest[token] = max(highest[token], current[token])
        lowest[token] = min(lowest[token], current[token])

    return highest, lowest


def aggregate_musicchain_passive_totals():
    """
    Passive chunk totals for /musicchainiThree.
    Prefer IX3 musicchain chunk pipeline totals; fall back to legacy columns / passive logs.
    """
    _ensure_ix3_chunk_tables()

    gen_mccc = gen_fuel = gen_gas = 0.0
    flow_in_mccc = flow_in_fuel = flow_in_gas = 0.0
    flow_out_mccc = flow_out_fuel = flow_out_gas = 0.0
    chunk_sums = (
        db.session.query(
            func.coalesce(func.sum(IX3ChunkRecord.totals_mccc), 0),
            func.coalesce(func.sum(IX3ChunkRecord.totals_fuel), 0),
            func.coalesce(func.sum(IX3ChunkRecord.totals_gas), 0),
            func.coalesce(
                func.sum(case((IX3ChunkRecord.totals_mccc > 0, IX3ChunkRecord.totals_mccc), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((IX3ChunkRecord.totals_fuel > 0, IX3ChunkRecord.totals_fuel), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((IX3ChunkRecord.totals_gas > 0, IX3ChunkRecord.totals_gas), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((IX3ChunkRecord.totals_mccc < 0, -IX3ChunkRecord.totals_mccc), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((IX3ChunkRecord.totals_fuel < 0, -IX3ChunkRecord.totals_fuel), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((IX3ChunkRecord.totals_gas < 0, -IX3ChunkRecord.totals_gas), else_=0)),
                0,
            ),
        )
        .filter(IX3ChunkRecord.role == "musicchain")
        .first()
    )
    if chunk_sums:
        gen_mccc += float(chunk_sums[0] or 0)
        gen_fuel += float(chunk_sums[1] or 0)
        gen_gas += float(chunk_sums[2] or 0)
        flow_in_mccc += float(chunk_sums[3] or 0)
        flow_in_fuel += float(chunk_sums[4] or 0)
        flow_in_gas += float(chunk_sums[5] or 0)
        flow_out_mccc += float(chunk_sums[6] or 0)
        flow_out_fuel += float(chunk_sums[7] or 0)
        flow_out_gas += float(chunk_sums[8] or 0)

    tracker = IX3ChunkTracker.query.filter_by(role="musicchain", user_id=None).first()
    pending_net_mccc = pending_net_fuel = pending_net_gas = 0.0
    if tracker:
        # Tracker totals are the currently accumulating (unfinalized) net deltas.
        pending_net_mccc = float(tracker.totals_mccc or 0)
        pending_net_fuel = float(tracker.totals_fuel or 0)
        pending_net_gas = float(tracker.totals_gas or 0)
        gen_mccc += pending_net_mccc
        gen_fuel += pending_net_fuel
        gen_gas += pending_net_gas

    musicchain = MusicChain.query.order_by(MusicChain.id.asc()).first()
    if musicchain and gen_mccc == 0 and gen_fuel == 0 and gen_gas == 0:
        gen_mccc = float(getattr(musicchain, "musicchain_generation_mccc", 0) or 0)
        gen_fuel = float(getattr(musicchain, "musicchain_generation_fuel", 0) or 0)
        gen_gas = float(getattr(musicchain, "musicchain_generation_gas", 0) or 0)

    passive_log_sums = (
        db.session.query(
            func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
            func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
            func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
        )
        .filter(MusicChainLog.reason.in_(PASSIVE_BURN_REASONS))
        .first()
    )
    if passive_log_sums and gen_mccc == 0 and gen_fuel == 0 and gen_gas == 0:
        gen_mccc = float(passive_log_sums[0] or 0)
        gen_fuel = float(passive_log_sums[1] or 0)
        gen_gas = float(passive_log_sums[2] or 0)

    gen_itc = 0.0
    if MCCC_PER_ITC:
        gen_itc = float(_d(gen_mccc) / _d(MCCC_PER_ITC))
    if musicchain:
        legacy_itc = float(getattr(musicchain, "musicchain_generation_itc", 0) or 0)
        if legacy_itc > gen_itc:
            gen_itc = legacy_itc

    burned_mccc = burned_fuel = burned_gas = 0.0
    if passive_log_sums:
        burned_mccc = float(passive_log_sums[0] or 0)
        burned_fuel = float(passive_log_sums[1] or 0)
        burned_gas = float(passive_log_sums[2] or 0)

    if burned_mccc == 0 and burned_fuel == 0 and burned_gas == 0 and musicchain:
        burned_mccc = float(getattr(musicchain, "burned_mccc", 0) or 0)
        burned_fuel = abs(float(getattr(musicchain, "burned_fuel", 0) or 0))
        burned_gas = abs(float(getattr(musicchain, "burned_gas", 0) or 0))

    burned_total = burned_mccc + burned_fuel + burned_gas

    return {
        "generated": {
            "itc": gen_itc,
            "mccc": gen_mccc,
            "fuel": gen_fuel,
            "gas": gen_gas,
        },
        "flow": {
            # Finalized chunk flow only (in/out magnitudes). Pending tracker net is separate.
            "in": {"mccc": flow_in_mccc, "fuel": flow_in_fuel, "gas": flow_in_gas},
            "out": {"mccc": flow_out_mccc, "fuel": flow_out_fuel, "gas": flow_out_gas},
            "pending_net": {
                "mccc": pending_net_mccc,
                "fuel": pending_net_fuel,
                "gas": pending_net_gas,
            },
        },
        "burned": {
            "total": burned_total,
            "mccc": burned_mccc,
            "fuel": burned_fuel,
            "gas": burned_gas,
        },
        "net": {
            "mccc": gen_mccc - burned_mccc,
            "fuel": gen_fuel - burned_fuel,
            "gas": gen_gas - burned_gas,
        },
    }
