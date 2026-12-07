"""Cryptographic identity for each layer of the MusicChain economic tree."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Any, Iterable, Mapping, Sequence

GENESIS_HASH = "0" * 64


def _normalize_decimal(value: Any) -> str:
    try:
        return format(Decimal(str(value or 0)), "f")
    except Exception:
        return "0"


def canonical_json(payload: Mapping[str, Any] | Sequence[Any] | None) -> str:
    """Deterministic JSON for hashing."""
    return json.dumps(payload or {}, sort_keys=True, separators=(",", ":"), default=str)


def sha256_hex(*parts: Any) -> str:
    blob = "|".join(str(part) for part in parts)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def merkle_root(hashes: Iterable[str]) -> str:
    leaves = sorted(h for h in hashes if h)
    if not leaves:
        return GENESIS_HASH
    if len(leaves) == 1:
        return leaves[0]
    level = leaves
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            nxt.append(sha256_hex(left, right))
        level = nxt
    return level[0]


def merkle_proof(leaves: Sequence[str], target_hash: str) -> list[dict[str, str]]:
    """
    Return sibling hashes proving target_hash is included in merkle_root(leaves).
    Leaves are sorted for deterministic tree construction.
    """
    sorted_leaves = sorted(h for h in leaves if h)
    if not sorted_leaves or target_hash not in sorted_leaves:
        return []

    proof: list[dict[str, str]] = []
    level = sorted_leaves[:]
    index = level.index(target_hash)

    while len(level) > 1:
        if index % 2 == 0:
            sibling_index = index + 1 if index + 1 < len(level) else index
            position = "right"
        else:
            sibling_index = index - 1
            position = "left"
        proof.append({"hash": level[sibling_index], "position": position})

        nxt = []
        parent_index = index // 2
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            nxt.append(sha256_hex(left, right))
        level = nxt
        index = parent_index

    return proof


def verify_merkle_proof(leaf_hash: str, root_hash: str, proof: Sequence[Mapping[str, str]]) -> bool:
    current = leaf_hash
    for step in proof:
        sibling = step.get("hash") or ""
        if step.get("position") == "left":
            current = sha256_hex(sibling, current)
        else:
            current = sha256_hex(current, sibling)
    return current == root_hash


def resource_state(
    *,
    mccc: Any = 0,
    fuel: Any = 0,
    gas: Any = 0,
    itc: Any = 0,
) -> dict[str, str]:
    return {
        "mccc": _normalize_decimal(mccc),
        "fuel": _normalize_decimal(fuel),
        "gas": _normalize_decimal(gas),
        "itc": _normalize_decimal(itc),
    }


def compute_interaction_hash(payload: Mapping[str, Any]) -> str:
    return sha256_hex("interaction", canonical_json(payload))


def compute_chunk_hash(
    *,
    role: str,
    chunk_index: int,
    previous_hash: str | None,
    child_hashes: Sequence[str],
    state_transition: Mapping[str, Any],
) -> str:
    return sha256_hex(
        "chunk",
        role,
        chunk_index,
        previous_hash or GENESIS_HASH,
        merkle_root(child_hashes),
        canonical_json(state_transition),
    )


def compute_subblock_hash(
    *,
    subblock_id: int,
    previous_hash: str | None,
    mc_used: Any,
    fuel_used: Any,
    gas_used: Any,
    child_hashes: Sequence[str] | None = None,
    state_transition: Mapping[str, Any] | None = None,
) -> str:
    return sha256_hex(
        "subblock",
        subblock_id,
        previous_hash or GENESIS_HASH,
        _normalize_decimal(mc_used),
        _normalize_decimal(fuel_used),
        _normalize_decimal(gas_used),
        merkle_root(child_hashes or []),
        canonical_json(state_transition or {}),
    )


def compute_i3block_hash(
    *,
    block_index: int,
    previous_hash: str | None,
    subblock_hashes: Sequence[str],
    state_transition: Mapping[str, Any],
) -> str:
    return sha256_hex(
        "i3block",
        block_index,
        previous_hash or GENESIS_HASH,
        merkle_root(subblock_hashes),
        canonical_json(state_transition),
    )


def compute_mainblock_hash(
    *,
    main_index: int,
    previous_hash: str | None,
    i3block_hashes: Sequence[str],
    state_transition: Mapping[str, Any],
) -> str:
    return sha256_hex(
        "mainblock",
        main_index,
        previous_hash or GENESIS_HASH,
        merkle_root(i3block_hashes),
        canonical_json(state_transition),
    )


def compute_birth_certificate_hash(manifest: Mapping[str, Any]) -> str:
    body = {key: value for key, value in manifest.items() if key != "snapshot_hash"}
    return sha256_hex("birth_certificate", canonical_json(body))


def compute_replay_hash(layer_hashes: Sequence[str]) -> str:
    return sha256_hex("replay", merkle_root(layer_hashes))
