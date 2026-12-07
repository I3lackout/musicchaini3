"""Canonical interaction payloads and hashing for inclusion proofs."""

from __future__ import annotations

from typing import Any, Mapping

from musicchain.economics.layer_identity import compute_interaction_hash


def interaction_payload_from_event(event: Mapping[str, Any] | None) -> dict[str, Any]:
    """Stable subset of event fields used for interaction-layer hashing."""
    event = dict(event or {})
    raw_data = event.get("data")
    data = raw_data if isinstance(raw_data, dict) else {}

    return {
        "type": (
            event.get("pentablock_type")
            or event.get("type")
            or event.get("tx_type")
            or event.get("category")
            or "unknown"
        ),
        "block_id": event.get("block_id"),
        "user_id": (
            event.get("user_id")
            or event.get("source_user")
            or event.get("actor_user_id")
            or data.get("user_id")
            or data.get("viewer_id")
        ),
        "recipient_id": (
            event.get("recipient_id")
            or event.get("to_user")
            or data.get("artist_id")
            or data.get("recipient_id")
        ),
        "track_id": data.get("track_id") or event.get("track_id"),
        "tx_id": event.get("id") or event.get("tx_id"),
        "timestamp": event.get("timestamp"),
        "mccc": str(event.get("mccc") or 0),
        "fuel": str(event.get("fuel") or 0),
        "gas": str(event.get("gas") or 0),
    }


def hash_interaction_event(event: Mapping[str, Any] | None) -> str:
    return compute_interaction_hash(interaction_payload_from_event(event))
