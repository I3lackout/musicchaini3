"""
Account Merkle membership proof generation and verification for auditors/wallets.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from musicchain.adapters.economic_state_merkle import (
    account_merkle_proof,
    compute_state_merkle_root,
    verify_account_merkle_proof_for_state,
)
from musicchain.adapters.epoch_finalization import (
    _get_max_edge_sequence,
    _rebuild_state_through_sequence,
)
from musicchain.adapters.tia_rewards import _load_latest_state_snapshot
from musicchain.graph.economic_graph_models import TemporalEconState

logger = logging.getLogger(__name__)


def _resolve_account_leaf_key(account_id: str) -> str:
    if account_id.startswith("account:") or account_id.startswith("supply:"):
        return account_id
    return f"account:{account_id}"


def _load_current_state(session: Any) -> TemporalEconState:
    snap = _load_latest_state_snapshot(session)
    if snap:
        state, _ = snap
        return state
    max_seq = _get_max_edge_sequence(session)
    return _rebuild_state_through_sequence(session, max_seq)


def get_account_proof(
    session: Any,
    account_id: str,
    *,
    state: Optional[TemporalEconState] = None,
) -> Dict[str, Any]:
    """
    Build Merkle inclusion proof for an account balance leaf.

    Returns API-shaped payload with account, balances, proof siblings, and root.
    """
    state = state or _load_current_state(session)
    leaf_key = _resolve_account_leaf_key(account_id)

    proof_result = account_merkle_proof(state, leaf_key)
    if proof_result is None:
        return {
            "success": False,
            "error": f"account not found: {account_id}",
            "account": account_id,
        }

    leaf_hash, siblings = proof_result
    root = compute_state_merkle_root(state)
    acct_key = account_id.replace("account:", "", 1) if account_id.startswith("account:") else account_id

    from musicchain.adapters.economic_state_merkle import state_leaf_hashes

    ordered_leaf_keys = sorted(state_leaf_hashes(state).keys())
    leaf_index = ordered_leaf_keys.index(leaf_key)

    account_node = state.nodes.get(acct_key)
    balances = {}
    if account_node is not None:
        balances = {k: str(v) for k, v in account_node.balances.items()}

    return {
        "success": True,
        "account": acct_key,
        "leaf_key": leaf_key,
        "balances": balances,
        "leaf_hash": leaf_hash,
        "leaf_index": leaf_index,
        "proof": siblings,
        "root": root,
        "verified": verify_account_merkle_proof_for_state(state, leaf_key, siblings, root),
    }


def verify_account_proof_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Verify a proof payload; requires leaf_index for stateless verification."""
    from musicchain.adapters.economic_state_merkle import verify_account_merkle_proof

    leaf_hash = payload.get("leaf_hash")
    proof = payload.get("proof") or []
    root = payload.get("root")
    leaf_index = payload.get("leaf_index")
    if leaf_hash is None or root is None or leaf_index is None:
        return {"success": False, "verified": False, "error": "missing leaf_hash, root, or leaf_index"}
    verified = verify_account_merkle_proof(leaf_hash, proof, root, int(leaf_index))
    return {"success": True, "verified": verified, "root": root, "account": payload.get("account")}
