"""
Merkle state roots for TemporalEconState account/supply leaves.

Provides O(log n) membership proofs over changed accounts instead of
re-hashing the full state body on every verification path. Used alongside
(not replacing) domain-separated full state hashes for continuity proofs.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from musicchain.adapters.hash_domains import (
    MERKLE_LEAF_DOMAIN,
    MERKLE_NODE_DOMAIN,
    SYSTEM_ROOT_DOMAIN,
    TRANSITION_CHAIN_DOMAIN,
    domain_hash,
)
from musicchain.adapters.tia_rewards import _canonical_json_dumps
from musicchain.graph.economic_graph_models import TemporalEconState
from musicchain.adapters.delta_transitions import DeltaTransitionRecord

__all__ = [
    "EconomicStateMerkleTree",
    "compute_state_merkle_root",
    "merkle_root_from_leaf_hashes",
    "transition_chain_root",
    "system_root_commitment",
    "account_merkle_proof",
    "verify_account_merkle_proof",
    "verify_account_merkle_proof_for_state",
    "state_leaf_hashes",
    "CachedStateMerkle",
    "merkle_root_with_dirty",
]

_SUPPLY_KEYS = (
    "total_mccc_supply",
    "total_fuel_supply",
    "total_gas_supply",
    "total_burn_collected",
)


def _account_leaf_payload(account: str, balances: Mapping[str, Any]) -> str:
    body = {
        "account": account,
        "balances": {k: str(v) for k, v in sorted(balances.items())},
    }
    return _canonical_json_dumps(body)


def _supply_leaf_payload(field_name: str, value: Any) -> str:
    return _canonical_json_dumps({"supply_field": field_name, "value": str(value)})


def state_leaf_hashes(state: TemporalEconState) -> Dict[str, str]:
    """Build sorted leaf key → domain hash map for a TemporalEconState."""
    leaves: Dict[str, str] = {}
    for account_id, node in sorted(state.nodes.items()):
        key = f"account:{account_id}"
        payload = _account_leaf_payload(account_id, node.balances).encode("utf-8")
        leaves[key] = domain_hash(MERKLE_LEAF_DOMAIN, payload)
    for field_name in _SUPPLY_KEYS:
        key = f"supply:{field_name}"
        payload = _supply_leaf_payload(field_name, getattr(state, field_name, Decimal("0")))
        leaves[key] = domain_hash(MERKLE_LEAF_DOMAIN, payload.encode("utf-8"))
    return leaves


def merkle_root_from_leaf_hashes(leaf_hashes: Dict[str, str]) -> str:
    """Deterministic binary Merkle root over sorted leaf digests."""
    if not leaf_hashes:
        return domain_hash(MERKLE_NODE_DOMAIN, b"empty_tree")

    level = [leaf_hashes[k] for k in sorted(leaf_hashes.keys())]
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: List[str] = []
        for i in range(0, len(level), 2):
            combined = f"{level[i]}{level[i + 1]}".encode("utf-8")
            next_level.append(domain_hash(MERKLE_NODE_DOMAIN, combined))
        level = next_level
    return level[0]


def compute_state_merkle_root(state: TemporalEconState) -> str:
    return merkle_root_from_leaf_hashes(state_leaf_hashes(state))


def account_merkle_proof(
    state: TemporalEconState,
    leaf_key: str,
) -> Optional[Tuple[str, List[str]]]:
    """
    Return (leaf_hash, sibling_hashes) for a leaf key such as account:user:1.
    """
    leaves = state_leaf_hashes(state)
    if leaf_key not in leaves:
        return None

    ordered_keys = sorted(leaves.keys())
    level = [leaves[k] for k in ordered_keys]
    target_index = ordered_keys.index(leaf_key)
    proof: List[str] = []

    index = target_index
    while len(level) > 1:
        if len(level) % 2 == 1:
            level = level + [level[-1]]
        sibling_index = index - 1 if index % 2 == 1 else index + 1
        if sibling_index < len(level):
            proof.append(level[sibling_index])
        index //= 2
        next_level: List[str] = []
        for i in range(0, len(level), 2):
            combined = f"{level[i]}{level[i + 1]}".encode("utf-8")
            next_level.append(domain_hash(MERKLE_NODE_DOMAIN, combined))
        level = next_level

    return leaves[leaf_key], proof


def verify_account_merkle_proof(
    leaf_hash: str,
    sibling_hashes: List[str],
    expected_root: str,
    leaf_index: int,
) -> bool:
    """Verify inclusion proof given sorted-leaf index at the bottom level."""
    current = leaf_hash
    index = leaf_index
    for sibling in sibling_hashes:
        if index % 2 == 0:
            combined = f"{current}{sibling}".encode("utf-8")
        else:
            combined = f"{sibling}{current}".encode("utf-8")
        current = domain_hash(MERKLE_NODE_DOMAIN, combined)
        index //= 2
    return current == expected_root


def verify_account_merkle_proof_for_state(
    state: TemporalEconState,
    leaf_key: str,
    sibling_hashes: List[str],
    expected_root: str,
) -> bool:
    """Verify proof using state to resolve leaf index."""
    leaves = state_leaf_hashes(state)
    if leaf_key not in leaves:
        return False
    ordered_keys = sorted(leaves.keys())
    leaf_index = ordered_keys.index(leaf_key)
    return verify_account_merkle_proof(
        leaves[leaf_key], sibling_hashes, expected_root, leaf_index
    )


def transition_chain_root(transition_hashes: List[str]) -> str:
    """Merkle root over an ordered transition hash list (fine-grained chain)."""
    if not transition_hashes:
        return domain_hash(TRANSITION_CHAIN_DOMAIN, b"empty_chain")
    payload = _canonical_json_dumps(
        {"transition_hashes": transition_hashes, "version": "1.0"}
    )
    chain_merkle = merkle_root_from_leaf_hashes(
        {str(i): h for i, h in enumerate(transition_hashes)}
    )
    envelope = _canonical_json_dumps(
        {"chain_merkle": chain_merkle, "count": len(transition_hashes), "version": "1.0"}
    )
    return domain_hash(TRANSITION_CHAIN_DOMAIN, envelope.encode("utf-8"))


def system_root_commitment(
    snapshot_root: str,
    transition_chain_root_hash: str,
    epoch_id: int,
    *,
    start_sequence: Optional[int] = None,
    end_sequence: Optional[int] = None,
) -> str:
    """
    Unified trust root binding coarse snapshot integrity to fine transition chain.

    snapshot_root comes from signature_sealing.compute_snapshot_root.
  transition_chain_root_hash from transition_chain_root().
    """
    body = {
        "snapshot_root": snapshot_root,
        "transition_chain_root": transition_chain_root_hash,
        "epoch_id": epoch_id,
        "start_sequence": start_sequence,
        "end_sequence": end_sequence,
        "protocol": "musicchain-economic-vm",
        "version": "1.0",
    }
    return domain_hash(SYSTEM_ROOT_DOMAIN, _canonical_json_dumps(body).encode("utf-8"))


def merkle_root_with_dirty(
    leaf_hashes: Dict[str, str],
    dirty_keys: Optional[set[str]] = None,
    *,
    level_cache: Optional[List[List[str]]] = None,
) -> Tuple[str, List[List[str]]]:
    """
    Recompute Merkle root updating only paths touched by dirty_keys when possible.

    Returns (root, updated_level_cache).
    """
    if not leaf_hashes:
        return domain_hash(MERKLE_NODE_DOMAIN, b"empty_tree"), [[]]

    ordered = sorted(leaf_hashes.keys())
    if not dirty_keys or len(dirty_keys) >= max(1, len(ordered) // 2):
        level0 = [leaf_hashes[k] for k in ordered]
        root = merkle_root_from_leaf_hashes(leaf_hashes)
        return root, _build_level_cache(level0)

    dirty_indices = {ordered.index(k) for k in dirty_keys if k in leaf_hashes}
    level0 = [leaf_hashes[k] for k in ordered]
    levels: List[List[str]] = [level0]

    if level_cache and len(level_cache) > 0 and len(level_cache[0]) == len(level0):
        levels[0] = level0
        active = set(dirty_indices)
        depth = 0
        while len(levels[depth]) > 1:
            row = levels[depth]
            if len(row) % 2 == 1:
                row = row + [row[-1]]
            if depth + 1 < len(level_cache) and len(level_cache[depth + 1]) == (len(row) + 1) // 2:
                next_row = list(level_cache[depth + 1])
            else:
                next_row = [""] * ((len(row) + 1) // 2)
            next_active: set[int] = set()
            for i in range(0, len(row), 2):
                parent_idx = i // 2
                if i in active or (i + 1) in active:
                    combined = f"{row[i]}{row[i + 1]}".encode("utf-8")
                    next_row[parent_idx] = domain_hash(MERKLE_NODE_DOMAIN, combined)
                    next_active.add(parent_idx)
            if depth + 1 < len(levels):
                levels[depth + 1] = next_row
            else:
                levels.append(next_row)
            active = next_active
            depth += 1
        return levels[-1][0], levels

    root = merkle_root_from_leaf_hashes(leaf_hashes)
    return root, _build_level_cache(level0)


def _build_level_cache(level0: List[str]) -> List[List[str]]:
    levels = [level0]
    level = level0
    while len(level) > 1:
        if len(level) % 2 == 1:
            level = level + [level[-1]]
        next_level: List[str] = []
        for i in range(0, len(level), 2):
            combined = f"{level[i]}{level[i + 1]}".encode("utf-8")
            next_level.append(domain_hash(MERKLE_NODE_DOMAIN, combined))
        levels.append(next_level)
        level = next_level
    return levels


@dataclass
class CachedStateMerkle:
    """Merkle tree with dirty-account tracking and level-cache incremental updates."""

    leaf_hashes: Dict[str, str]
    merkle_root: str
    dirty_keys: set[str]
    level_cache: List[List[str]]

    @classmethod
    def from_state(cls, state: TemporalEconState) -> "CachedStateMerkle":
        leaves = state_leaf_hashes(state)
        level0 = [leaves[k] for k in sorted(leaves.keys())]
        root = merkle_root_from_leaf_hashes(leaves)
        return cls(
            leaf_hashes=leaves,
            merkle_root=root,
            dirty_keys=set(),
            level_cache=_build_level_cache(level0) if level0 else [[]],
        )

    def touch(self, *leaf_keys: str) -> None:
        self.dirty_keys.update(leaf_keys)

    def update_leaf(self, leaf_key: str, leaf_hash: str) -> None:
        self.leaf_hashes[leaf_key] = leaf_hash
        self.dirty_keys.add(leaf_key)

    def flush(self) -> str:
        if not self.dirty_keys:
            return self.merkle_root
        self.merkle_root, self.level_cache = merkle_root_with_dirty(
            self.leaf_hashes,
            self.dirty_keys,
            level_cache=self.level_cache,
        )
        self.dirty_keys.clear()
        return self.merkle_root

    def apply_delta(self, delta: DeltaTransitionRecord, post_state: TemporalEconState) -> str:
        for row in delta.account_deltas:
            key = f"account:{row.account}"
            node = post_state.nodes.get(row.account)
            if node is None:
                self.leaf_hashes.pop(key, None)
                self.dirty_keys.add(key)
            else:
                payload = _account_leaf_payload(row.account, node.balances).encode("utf-8")
                self.update_leaf(key, domain_hash(MERKLE_LEAF_DOMAIN, payload))

        for field_name in delta.global_supply_deltas:
            key = f"supply:{field_name}"
            payload = _supply_leaf_payload(
                field_name, getattr(post_state, field_name, Decimal("0"))
            )
            self.update_leaf(key, domain_hash(MERKLE_LEAF_DOMAIN, payload.encode("utf-8")))

        return self.flush()


@dataclass
class EconomicStateMerkleTree:
    """Incremental Merkle tree over economic state leaves."""

    leaf_hashes: Dict[str, str]
    merkle_root: str

    @classmethod
    def from_state(cls, state: TemporalEconState) -> "EconomicStateMerkleTree":
        leaves = state_leaf_hashes(state)
        return cls(leaf_hashes=leaves, merkle_root=merkle_root_from_leaf_hashes(leaves))

    def apply_delta(self, delta: DeltaTransitionRecord, post_state: TemporalEconState) -> str:
        """Update changed leaves from a delta record and recompute root."""
        dirty: set[str] = set()
        for row in delta.account_deltas:
            key = f"account:{row.account}"
            dirty.add(key)
            node = post_state.nodes.get(row.account)
            if node is None:
                self.leaf_hashes.pop(key, None)
            else:
                payload = _account_leaf_payload(row.account, node.balances).encode("utf-8")
                self.leaf_hashes[key] = domain_hash(MERKLE_LEAF_DOMAIN, payload)

        for field_name in delta.global_supply_deltas:
            key = f"supply:{field_name}"
            dirty.add(key)
            payload = _supply_leaf_payload(
                field_name, getattr(post_state, field_name, Decimal("0"))
            )
            self.leaf_hashes[key] = domain_hash(MERKLE_LEAF_DOMAIN, payload.encode("utf-8"))

        self.merkle_root, _ = merkle_root_with_dirty(self.leaf_hashes, dirty)
        return self.merkle_root

    def verify_matches_state(self, state: TemporalEconState) -> bool:
        return self.merkle_root == compute_state_merkle_root(state)
