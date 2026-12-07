"""
Honest BlockModel chain validation — walks real `blocks` rows.

Historical MusicChain hashes were produced by more than one canonicalizer, so
content checks try known algorithms and report match / mismatch / unverifiable
instead of pretending a stub empty chain is valid.
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

GENESIS_INDEXES = frozenset({0, 1, 2})


def _tx_payloads(block, session) -> List[Any]:
    try:
        from blockchain_models import TransactionModel

        txs = (
            session.query(TransactionModel)
            .filter_by(block_id=block.id)
            .order_by(TransactionModel.id.asc())
            .all()
        )
        out = []
        for tx in txs:
            if hasattr(tx, "to_dict"):
                out.append(tx.to_dict())
            else:
                out.append({"id": getattr(tx, "id", None)})
        return out
    except Exception as exc:
        logger.debug("tx load failed block=%s: %s", getattr(block, "id", None), exc)
        return []


def _parse_data_field(raw: Any) -> Any:
    if raw is None:
        return None
    if isinstance(raw, (dict, list)):
        return raw
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return raw
    return raw


def recompute_hash_v1_compute_hash(block, session) -> str:
    """Matches BlockModel.compute_hash / genesis initializer style."""
    txs = _tx_payloads(block, session)
    payload = {
        "index": block.index,
        "transactions": txs,
        "previous_hash": block.previous_hash,
        "nonce": int(getattr(block, "nonce", 0) or 0),
        "timestamp": str(block.timestamp) if block.timestamp else "",
    }
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def recompute_hash_v2_phantom_style(block, session) -> str:
    """Matches phantom_detector._build_block_dict hashing (includes more fields)."""
    payload = {
        "index": block.index,
        "timestamp": str(block.timestamp) if block.timestamp else "",
        "transactions": _tx_payloads(block, session),
        "hash": block.hash,
        "previous_hash": block.previous_hash,
        "nonce": getattr(block, "nonce", 0),
        "block_type": getattr(block, "block_type", None),
        "pentablock_type": getattr(block, "pentablock_type", None),
        "user_id": getattr(block, "user_id", None),
        "creator_id": getattr(block, "creator_id", None),
        "track_id": getattr(block, "track_id", None),
        "data": _parse_data_field(getattr(block, "data", None)),
    }
    # Content hash must not include the stored hash (circular). Drop it for recompute.
    payload.pop("hash", None)
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def recompute_hash_v3_data_only(block, session) -> str:
    """Lightweight: index + previous_hash + nonce + data blob + timestamp."""
    payload = {
        "index": block.index,
        "previous_hash": block.previous_hash or "",
        "nonce": int(getattr(block, "nonce", 0) or 0),
        "timestamp": str(block.timestamp) if block.timestamp else "",
        "data": _parse_data_field(getattr(block, "data", None)),
        "block_type": getattr(block, "block_type", None),
    }
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def classify_content_hash(block, session) -> Tuple[str, Optional[str]]:
    """
    Returns (status, matched_algo) where status is:
      match | mismatch | missing_stored_hash
    """
    stored = getattr(block, "hash", None)
    if callable(stored):
        stored = None
    stored = (stored or "").strip()
    if not stored:
        return "missing_stored_hash", None

    for name, fn in (
        ("v1_compute_hash", recompute_hash_v1_compute_hash),
        ("v2_fields", recompute_hash_v2_phantom_style),
        ("v3_data_only", recompute_hash_v3_data_only),
    ):
        try:
            if fn(block, session) == stored:
                return "match", name
        except Exception:
            continue
    return "mismatch", None


def validate_block_model_chain(
    *,
    session=None,
    limit: Optional[int] = None,
    include_phantoms: bool = True,
) -> Dict[str, Any]:
    """Walk BlockModel rows ordered by index; verify links + best-effort content hashes."""
    from blockchain_models import BlockModel
    from extensions import db

    sess = session or db.session
    q = sess.query(BlockModel).order_by(BlockModel.index.asc())
    if limit:
        q = q.limit(int(limit))
    blocks: Sequence[Any] = list(q.all())

    link_issues: List[Dict[str, Any]] = []
    content_match = 0
    content_mismatch = 0
    content_missing = 0
    phantom_count = 0
    content_samples: List[Dict[str, Any]] = []
    algo_hits: Dict[str, int] = {}

    prev = None
    for block in blocks:
        if getattr(block, "is_phantom", False):
            phantom_count += 1
            if not include_phantoms:
                prev = block
                continue

        idx = getattr(block, "index", None)
        stored_hash = getattr(block, "hash", None)
        if callable(stored_hash):
            stored_hash = None

        if prev is not None:
            prev_hash = getattr(prev, "hash", None)
            if callable(prev_hash):
                prev_hash = None
            expected = prev_hash
            actual_prev = getattr(block, "previous_hash", None)
            # Genesis-ish blocks may use "0" as previous_hash
            if idx in GENESIS_INDEXES and (actual_prev in (None, "", "0", "genesis")):
                pass
            elif (expected or None) != (actual_prev or None):
                link_issues.append(
                    {
                        "index": idx,
                        "kind": "link_break",
                        "expected_previous": (expected or "")[:16] if expected else None,
                        "stored_previous": (actual_prev or "")[:16] if actual_prev else None,
                    }
                )
            prev_idx = getattr(prev, "index", None)
            if (
                isinstance(idx, int)
                and isinstance(prev_idx, int)
                and idx != prev_idx + 1
                and idx not in GENESIS_INDEXES
            ):
                link_issues.append(
                    {
                        "index": idx,
                        "kind": "index_gap",
                        "detail": f"Previous index was {prev_idx}",
                    }
                )

        status, algo = classify_content_hash(block, sess)
        if status == "match":
            content_match += 1
            if algo:
                algo_hits[algo] = algo_hits.get(algo, 0) + 1
        elif status == "missing_stored_hash":
            content_missing += 1
            if len(content_samples) < 20:
                content_samples.append({"index": idx, "status": status})
        else:
            content_mismatch += 1
            if len(content_samples) < 20:
                content_samples.append(
                    {
                        "index": idx,
                        "status": status,
                        "stored": (stored_hash or "")[:16] if stored_hash else None,
                        "is_phantom": bool(getattr(block, "is_phantom", False)),
                    }
                )

        prev = block

    link_ok = len(link_issues) == 0
    # Chain "valid" for ops = links intact. Content mismatches are reported separately
    # because historical hashing was multi-algorithm.
    return {
        "ok": link_ok,
        "block_count": len(blocks),
        "link_ok": link_ok,
        "link_issue_count": len(link_issues),
        "link_issues": link_issues[:40],
        "link_issues_truncated": max(0, len(link_issues) - 40),
        "content": {
            "match": content_match,
            "mismatch": content_mismatch,
            "missing_hash": content_missing,
            "algo_hits": algo_hits,
            "samples": content_samples,
            "note": (
                "Content hashes try v1 (BlockModel.compute_hash), v2 (field bag), "
                "and v3 (data-only). Mismatch means no known algorithm matched — "
                "common for hand-repaired historical rows."
            ),
        },
        "phantom_count": phantom_count,
        "message": (
            "Block links intact"
            if link_ok
            else f"Block chain has {len(link_issues)} link/index issue(s)"
        ),
    }
