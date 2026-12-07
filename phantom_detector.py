import hashlib
import json
import logging
from decimal import Decimal
from numbers import Number

from blockchain_models import BlockModel as _BlockModel, TransactionModel
from blockchain_utyls import mark_as_phantom

logger = logging.getLogger("motorx.phantom")


def _safe_int(value):
    try:
        if value is None:
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _build_block_dict(block, session):
    """Return a canonical representation of the block for hashing."""
    if hasattr(block, 'transactions_rel') and block.transactions_rel is not None:
        transactions = block.transactions_rel
    else:
        transactions = session.query(TransactionModel).filter_by(block_id=block.id).all()

    raw_data = getattr(block, "data", None)
    if raw_data is None:
        data_payload = None
    else:
        if isinstance(raw_data, str):
            try:
                data_payload = json.loads(raw_data)
            except (TypeError, ValueError):
                data_payload = raw_data
        else:
            data_payload = raw_data

    return {
        "index": block.index,
        "timestamp": str(block.timestamp),
        "transactions": [tx.to_dict() for tx in transactions],
        "hash": block.hash() if callable(block.hash) else block.hash,
        "previous_hash": block.previous_hash() if callable(block.previous_hash) else block.previous_hash,
        "nonce": getattr(block, "nonce", 0),
        "block_type": getattr(block, "block_type", None),
        "pentablock_type": getattr(block, "pentablock_type", None),
        "user_id": getattr(block, "user_id", None),
        "creator_id": getattr(block, "creator_id", None),
        "track_id": getattr(block, "track_id", None),
        "data": data_payload,
    }


def recompute_block_hash(block, session):
    """Compute the SHA256 hash for the given block using its current data."""
    block_dict = _build_block_dict(block, session)
    return hashlib.sha256(json.dumps(block_dict, sort_keys=True).encode()).hexdigest()


def attempt_auto_repair(block, session):
    # 🚫 Skip genesis blocks
    if block.index in (0, 1, 2):
        return False

    try:
        logger.info(f"[PhantomRepair] Block type: {type(block)}, has hash attribute: {hasattr(block, 'hash')}")
        logger.info(f"[PhantomRepair] Block hash type: {type(getattr(block, 'hash', None))}")

        # Recompute hash
        new_hash = recompute_block_hash(block, session)

        # 🔧 Repair previous_hash if needed
        if block.index > 0:
            prev_block = session.query(_BlockModel).filter_by(index=block.index - 1).first()
            if prev_block:
                # Recompute hash from previous block instead of using its stored previous_hash
                # The stored previous_hash might be corrupted with method references
                prev_block_dict = _build_block_dict(prev_block, session)
                prev_hash = hashlib.sha256(json.dumps(prev_block_dict, sort_keys=True).encode()).hexdigest()
                logger.info(f"[PhantomRepair] Recomputed prev_hash type: {type(prev_hash)}, value: {prev_hash}")
                # Don't assign if block is a BlockchainBlock object (has hash method)
                if hasattr(block, 'hash') and callable(block.hash):
                    logger.warning(f"[PhantomRepair] Block has hash method, skipping previous_hash assignment for BlockchainBlock")
                else:
                    block.previous_hash = prev_hash
                    logger.info(f"[PhantomRepair] block.previous_hash after assignment: {block.previous_hash}")

        # Apply new hash only after successful previous_hash repair
        # Note: block.hash might be a property or method, so we need to check
        if callable(getattr(block, 'hash', None)):
            # If hash is a method, we can't assign to it directly
            # This might need a different approach depending on the model
            pass  # Skip hash assignment if it's a method
        else:
            block.hash = new_hash

        # ✅ Only now unflag phantom
        block.is_phantom = False

        # 🔧 CRITICAL FIX: Update next block's previous_hash to prevent chain reaction
        next_block = session.query(_BlockModel).filter_by(index=block.index + 1).first()
        if next_block:
            if callable(getattr(next_block, 'hash', None)):
                logger.warning(f"[PhantomRepair] Next block has hash method, skipping previous_hash update")
            else:
                next_block.previous_hash = new_hash
                logger.info(f"[PhantomRepair] Updated next block #{next_block.index} previous_hash to point to repaired block #{block.index}")

        session.commit()
        logger.info(f"[PhantomRepair] Block #{block.index} hash + previous_hash repaired")
        return True

    except Exception as e:
        session.rollback()
        logger.error(f"[PhantomRepair][ERROR] Block #{block.index} repair failed: {e}")
        return False


def handle_phantom_block(block, session):
    """
    Runs after detection. Try auto-repair, fallback to marking phantom.
    """
    repaired = attempt_auto_repair(block, session)
    if not repaired:
        logger.warning(f"[PhantomDetect] Marking block #{block.index} as phantom")
        mark_as_phantom(block, session)
        return False
    try:
        chunk_event = _build_chunk_event_payload(block, session)
        from hybrid_bridge import record_ix3_chunk_from_event
        record_ix3_chunk_from_event(chunk_event)
    except Exception as exc:
        logger.error(f"[PhantomDetect] Failed to record chunk after repair: {exc}")
    return True


def get_last_real_block(block_index, session):
    """
    Return the last non-phantom block before the given index.
    """
    return session.query(_BlockModel)\
                  .filter(_BlockModel.index < block_index,
                          _BlockModel.is_phantom == False)\
                  .order_by(_BlockModel.index.desc())\
                  .first()


def verify_blockchain_and_repair(session):
    """
    Walk the blockchain, repairing mismatches and flagging phantoms when needed.
    Returns a summary dict with counts of repaired and unresolved blocks.
    """
    repaired_count = 0
    unresolved_count = 0

    blocks = (
        session.query(_BlockModel)
        .order_by(_BlockModel.index.asc())
        .all()
    )

    previous_real_block = None

    for block in blocks:
        # Maintain pointer for genesis blocks even if they are 0/1/2
        if previous_real_block is None or block.index in (0, 1, 2):
            previous_real_block = block
            continue

        # 🔥 IMMEDIATE REPAIR: Check for previous_hash = "0" (broken chain link)
        block_prev_hash = block.previous_hash() if callable(block.previous_hash) else block.previous_hash
        if block_prev_hash == "0" or block_prev_hash is None:
            logger.warning(f"[PhantomDetect] Block #{block.index} has broken previous_hash: '{block_prev_hash}' - attempting immediate repair")
            repaired = attempt_auto_repair(block, session)
            session.refresh(block)
            if repaired and not block.is_phantom:
                repaired_count += 1
                previous_real_block = block
                continue
            unresolved_count += 1
            continue

        try:
            expected_hash = recompute_block_hash(block, session)
        except Exception as exc:
            logger.error(f"[PhantomDetect] Failed to recompute hash for block #{block.index}: {exc}")
            block.is_phantom = True
            mark_as_phantom(block, session)
            unresolved_count += 1
            continue

        prev_hash_mismatch = (
            previous_real_block is not None
            and block.previous_hash != (previous_real_block.hash() if callable(previous_real_block.hash) else previous_real_block.hash)
        )
        hash_mismatch = (block.hash() if callable(block.hash) else block.hash) != expected_hash

        if block.is_phantom or prev_hash_mismatch or hash_mismatch:
            reasons = []
            if block.is_phantom:
                reasons.append("flagged")
            if prev_hash_mismatch:
                reasons.append("prev_hash mismatch")
            if hash_mismatch:
                reasons.append("hash mismatch")
            reason_str = ", ".join(reasons) or "unknown issue"
            logger.warning(f"[PhantomDetect] Block #{block.index} requires attention: {reason_str}")

            repaired = handle_phantom_block(block, session)
            session.refresh(block)

            if repaired and not block.is_phantom:
                repaired_count += 1
                previous_real_block = block
                continue

            unresolved_count += 1
            # keep previous_real_block unchanged so future blocks compare against last valid hash
        else:
            previous_real_block = block

    logger.info(
        f"[PhantomDetect] Verification cycle finished. "
        f"Repaired: {repaired_count}, unresolved: {unresolved_count}"
    )
    return {"repaired": repaired_count, "unresolved": unresolved_count}


def _coerce_number(value):
    if isinstance(value, Number):
        return float(value)
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _absorb_resources(source, totals):
    if not isinstance(source, dict):
        return
    for key in ("mccc", "fuel", "gas"):
        val = source.get(key)
        if val is None:
            continue
        totals[key] += _coerce_number(val)


def _aggregate_resource_totals(block_dict):
    totals = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}
    data = block_dict.get("data")
    _absorb_resources(data, totals)

    if isinstance(data, dict):
        rewards = data.get("rewards")
        if isinstance(rewards, dict):
            for reward in rewards.values():
                _absorb_resources(reward, totals)

        aggregates = data.get("aggregates")
        if isinstance(aggregates, dict):
            _absorb_resources(aggregates, totals)

    for tx in block_dict.get("transactions") or []:
        tx_data = tx.get("data")
        if isinstance(tx_data, dict):
            _absorb_resources(tx_data, totals)

    return totals


def _extract_recipient_from_block(block_dict):
    preferred_keys = (
        "host_id",
        "creator_id",
        "artist_id",
        "owner_id",
        "track_owner_id",
        "target_user",
        "recipient_id",
        "user_id",
        "to_user",
    )
    data = block_dict.get("data") if isinstance(block_dict.get("data"), dict) else {}
    for key in preferred_keys:
        if key in block_dict and block_dict[key]:
            candidate = _safe_int(block_dict[key])
            if candidate is not None:
                return candidate
        if data and key in data and data[key]:
            candidate = _safe_int(data[key])
            if candidate is not None:
                return candidate

    for tx in block_dict.get("transactions") or []:
        for key in ("to_user", "user_id"):
            val = tx.get(key)
            candidate = _safe_int(val)
            if candidate is not None:
                return candidate
        tx_data = tx.get("data")
        if isinstance(tx_data, dict):
            for key in ("target_user", "recipient_id", "creator_id"):
                candidate = _safe_int(tx_data.get(key))
                if candidate is not None:
                    return candidate
    return None


def _extract_source_from_block(block_dict):
    data = block_dict.get("data") if isinstance(block_dict.get("data"), dict) else {}
    candidates = [
        data.get("source_user"),
        block_dict.get("user_id"),
        block_dict.get("creator_id"),
    ]
    transactions = block_dict.get("transactions") or []
    if transactions:
        first_tx = transactions[0]
        candidates.extend([
            first_tx.get("user_id"),
            first_tx.get("from_user"),
        ])
        tx_data = first_tx.get("data")
        if isinstance(tx_data, dict):
            candidates.append(tx_data.get("source_user"))
    for value in candidates:
        candidate = _safe_int(value)
        if candidate is not None:
            return candidate
    return None


def _build_chunk_event_payload(block, session):
    block_dict = _build_block_dict(block, session)
    data = block_dict.get("data") if isinstance(block_dict.get("data"), dict) else {}
    totals = _aggregate_resource_totals(block_dict)
    tx_count = len(block_dict.get("transactions") or [])
    pentablock_type = (
        block_dict.get("pentablock_type")
        or block_dict.get("block_type")
        or data.get("pentablock_type")
        or data.get("type")
        or "phantom_repair"
    )
    payload = {
        "pentablock_type": pentablock_type,
        "type": data.get("type") or block_dict.get("block_type") or pentablock_type,
        "block_index": block_dict.get("index"),
        "block_hash": block_dict.get("hash"),
        "timestamp": block_dict.get("timestamp"),
        "source_user": _extract_source_from_block(block_dict),
        "mccc": totals["mccc"],
        "fuel": totals["fuel"],
        "gas": totals["gas"],
        "event_count": tx_count,
        "data": data or {},
    }

    recipient = _extract_recipient_from_block(block_dict)
    if recipient:
        payload["recipient_id"] = recipient
    if block_dict.get("track_id"):
        payload["track_id"] = block_dict["track_id"]

    payload["metadata"] = {
        "repaired_phantom": True,
        "transactions_count": tx_count,
    }

    return payload
