"""
Domain-separated hashing for economic VM commitments.

Prevents cross-protocol collision attacks by prefixing payloads with
purpose-specific domain tags before SHA-256 digest.
"""

from __future__ import annotations

import hashlib
from typing import Union

STATE_DOMAIN = b"MC_STATE_V1|"
EDGE_DOMAIN = b"MC_EDGE_V1|"
TRANSITION_DOMAIN = b"MC_TRANSITION_V1|"
REPLAY_DOMAIN = b"MC_REPLAY_V1|"
SNAPSHOT_DOMAIN = b"MC_SNAPSHOT_V1|"
DELTA_DOMAIN = b"MC_DELTA_V1|"
MERKLE_LEAF_DOMAIN = b"MC_MERKLE_LEAF_V1|"
MERKLE_NODE_DOMAIN = b"MC_MERKLE_NODE_V1|"
TRANSITION_CHAIN_DOMAIN = b"MC_TRANS_CHAIN_V1|"
SYSTEM_ROOT_DOMAIN = b"MC_SYSTEM_ROOT_V1|"
VALIDATOR_SET_DOMAIN = b"MC_VALIDATOR_SET_V1|"

Payload = Union[bytes, bytearray, memoryview]


def domain_hash(domain: bytes, payload: Payload) -> str:
    """SHA-256 hex digest of domain || payload."""
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        raise TypeError("payload must be bytes-like")
    return hashlib.sha256(domain + bytes(payload)).hexdigest()


def domain_digest(domain: bytes, payload: Payload) -> bytes:
    """Raw SHA-256 digest of domain || payload."""
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        raise TypeError("payload must be bytes-like")
    return hashlib.sha256(domain + bytes(payload)).digest()
