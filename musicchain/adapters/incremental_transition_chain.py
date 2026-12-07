"""
O(1) incremental transition chain root accumulator.

Replaces full Merkle rebuild over all transition hashes with a rolling
domain-separated commitment:

    new_root = domain_hash(prev_root || transition_hash || sequence)

Persisted per edge_sequence so epoch close and cold-start audit can read the
running root at any checkpoint without O(n) recomputation.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from musicchain.adapters.hash_domains import TRANSITION_CHAIN_DOMAIN, domain_hash
from musicchain.adapters.tia_rewards import _canonical_json_dumps

CHAIN_ALGORITHM_INCREMENTAL = "2.0-incremental"
CHAIN_ALGORITHM_MERKLE = "1.0-merkle"

GENESIS_CHAIN_ROOT = domain_hash(TRANSITION_CHAIN_DOMAIN, b"genesis")


def append_transition_to_chain_root(
    prev_root: str,
    transition_hash: str,
    sequence: int,
) -> str:
    """Append one transition hash to the running chain root (O(1))."""
    body = _canonical_json_dumps({
        "prev": prev_root,
        "transition_hash": transition_hash,
        "sequence": sequence,
        "algorithm": CHAIN_ALGORITHM_INCREMENTAL,
    })
    return domain_hash(TRANSITION_CHAIN_DOMAIN, body.encode("utf-8"))


def fold_transition_hashes(
    start_root: str,
    ordered: List[Tuple[int, str]],
) -> str:
    """Fold an ordered (sequence, transition_hash) list onto start_root."""
    root = start_root
    for sequence, transition_hash in ordered:
        root = append_transition_to_chain_root(root, transition_hash, sequence)
    return root


def compute_segment_chain_root(
    prev_root: str,
    start_sequence: int,
    end_sequence: int,
    transition_hashes_by_sequence: dict[int, str],
) -> str:
    """Compute chain root for [start_sequence, end_sequence] from a prior root."""
    if end_sequence < start_sequence:
        return prev_root
    ordered = [
        (seq, transition_hashes_by_sequence[seq])
        for seq in range(start_sequence, end_sequence + 1)
        if seq in transition_hashes_by_sequence
    ]
    if not ordered:
        return prev_root
    return fold_transition_hashes(prev_root, ordered)


def genesis_root_for_start(start_sequence: int, prev_root_at_boundary: Optional[str]) -> str:
    """Resolve the chain root immediately before start_sequence."""
    if start_sequence <= 1:
        return GENESIS_CHAIN_ROOT
    return prev_root_at_boundary or GENESIS_CHAIN_ROOT
