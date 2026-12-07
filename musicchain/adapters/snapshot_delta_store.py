"""
Snapshot delta compression: full checkpoints plus ZSTD-compressed account deltas.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional, Tuple

from musicchain.adapters.proof_compression import compress_json_payload, decompress_json_payload
from musicchain.adapters.tia_rewards import _canonical_json_dumps
from musicchain.graph.economic_graph_models import TemporalEconState

logger = logging.getLogger(__name__)

FULL_CHECKPOINT_INTERVAL = 1000


def compute_account_delta(
    base_state: Dict[str, Any],
    new_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Diff account nodes between two serialized state dicts."""
    base_nodes = (base_state.get("nodes") or {}) if isinstance(base_state, dict) else {}
    new_nodes = (new_state.get("nodes") or {}) if isinstance(new_state, dict) else {}

    changed_accounts: Dict[str, Any] = {}
    for account_id, node in new_nodes.items():
        if base_nodes.get(account_id) != node:
            changed_accounts[account_id] = node

    for account_id in base_nodes:
        if account_id not in new_nodes:
            changed_accounts[account_id] = None

    supply_delta: Dict[str, str] = {}
    for field in (
        "total_mccc_supply",
        "total_fuel_supply",
        "total_gas_supply",
        "total_burn_collected",
    ):
        old_v = str(base_state.get(field, "0"))
        new_v = str(new_state.get(field, "0"))
        if old_v != new_v:
            supply_delta[field] = new_v

    return {
        "changed_accounts": changed_accounts,
        "supply_delta": supply_delta,
        "version": "1.0",
    }


def apply_account_delta(
    base_state: Dict[str, Any],
    delta: Dict[str, Any],
) -> Dict[str, Any]:
    """Reconstruct state dict from base + delta."""
    result = json.loads(json.dumps(base_state))
    nodes = result.setdefault("nodes", {})
    for account_id, node in (delta.get("changed_accounts") or {}).items():
        if node is None:
            nodes.pop(account_id, None)
        else:
            nodes[account_id] = node
    for field, value in (delta.get("supply_delta") or {}).items():
        result[field] = value
    return result


def should_store_full_snapshot(sequence_number: int, *, interval: int = FULL_CHECKPOINT_INTERVAL) -> bool:
    return sequence_number <= 0 or sequence_number % interval == 0


def pack_snapshot_storage(
    state: TemporalEconState,
    *,
    parent_state_dict: Optional[Dict[str, Any]],
    sequence_number: int,
    interval: int = FULL_CHECKPOINT_INTERVAL,
) -> Tuple[str, str, str, Optional[int]]:
    """
    Returns (snapshot_kind, payload_json, compression, parent_epoch_or_seq_hint).

    snapshot_kind is ``full`` or ``delta``.
    """
    state_dict = state.to_dict()
    if parent_state_dict is None or should_store_full_snapshot(sequence_number, interval=interval):
        payload = {"state": state_dict, "kind": "full"}
        stored, compression = compress_json_payload(payload, min_bytes=128)
        return "full", stored, compression, None

    delta = compute_account_delta(parent_state_dict, state_dict)
    if not delta.get("changed_accounts") and not delta.get("supply_delta"):
        delta["unchanged"] = True

    stored, compression = compress_json_payload(delta, min_bytes=64)
    return "delta", stored, compression, None


def unpack_snapshot_storage(
    snapshot_kind: str,
    payload_json: str,
    *,
    parent_state_dict: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Decode stored snapshot or delta payload into state dict."""
    raw = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
    if isinstance(raw, dict) and raw.get("_compression"):
        raw = decompress_json_payload(raw)

    if snapshot_kind == "delta":
        if parent_state_dict is None:
            raise ValueError("parent state required to apply snapshot delta")
        return apply_account_delta(parent_state_dict, raw)

    if isinstance(raw, dict) and "state" in raw:
        return raw["state"]
    return raw
