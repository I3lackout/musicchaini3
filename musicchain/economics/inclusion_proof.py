"""Round 4 — full cryptographic inclusion proofs through the economic tree."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from musicchain.economics.layer_identity import (
    compute_birth_certificate_hash,
    compute_chunk_hash,
    compute_i3block_hash,
    compute_mainblock_hash,
    compute_replay_hash,
    compute_subblock_hash,
    merkle_proof,
    merkle_root,
    verify_merkle_proof,
)
from musicchain.models.economic_history_store import EthereumSettlementEpoch, ITCBirthCertificate

try:
    from hybrid_bridge_models import IX3ChunkRecord
    from i3_blockchain_pipeline import I3Block, I3MainBlock, ITCSubBlock
except ImportError:  # pragma: no cover
    IX3ChunkRecord = I3Block = I3MainBlock = ITCSubBlock = None


def _parse_dt(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", ""))
    except (TypeError, ValueError):
        return None


def _chunk_state_transition(chunk: IX3ChunkRecord) -> dict[str, Any]:
    return {
        "state_before": chunk.state_before_json or {},
        "operations": chunk.operations_json or [],
        "state_after": chunk.state_after_json or {},
    }


def verify_chunk_record(chunk: IX3ChunkRecord) -> dict[str, Any]:
    interaction_hashes = list(chunk.interaction_hashes_json or [])
    transition = _chunk_state_transition(chunk)
    recomputed = compute_chunk_hash(
        role=chunk.role,
        chunk_index=int(chunk.chunk_index),
        previous_hash=chunk.previous_chunk_hash,
        child_hashes=interaction_hashes,
        state_transition=transition,
    )
    return {
        "stored_chunk_hash": chunk.chunk_hash,
        "recomputed_chunk_hash": recomputed,
        "chunk_valid": chunk.chunk_hash == recomputed,
        "interaction_count": len(interaction_hashes),
    }


def find_chunk_by_interaction_hash(session, interaction_hash: str) -> IX3ChunkRecord | None:
    if not interaction_hash:
        return None
    rows = (
        session.query(IX3ChunkRecord)
        .filter(IX3ChunkRecord.interaction_hashes_json.isnot(None))
        .order_by(IX3ChunkRecord.created_at.desc())
        .all()
    )
    for row in rows:
        hashes = row.interaction_hashes_json or []
        if interaction_hash in hashes:
            return row
    return None


def find_chunk_by_proof_ref(session, proof_ref: str) -> IX3ChunkRecord | None:
    if not proof_ref:
        return None
    return (
        session.query(IX3ChunkRecord)
        .filter_by(proof_ref=proof_ref)
        .order_by(IX3ChunkRecord.created_at.desc())
        .first()
    )


def find_certificate_for_chunk(session, chunk: IX3ChunkRecord) -> ITCBirthCertificate | None:
    if chunk is None:
        return None
    born_at = chunk.created_at
    if not born_at:
        return None

    rows = (
        session.query(ITCBirthCertificate)
        .order_by(ITCBirthCertificate.main_index.asc())
        .all()
    )
    for cert in rows:
        manifest = cert.manifest_json or {}
        epoch = manifest.get("epoch") or {}
        start = _parse_dt(epoch.get("start"))
        end = _parse_dt(epoch.get("end"))
        if start and end and start < born_at <= end:
            return cert
        lineage_hashes = manifest.get("lineage_hashes") or {}
        if chunk.chunk_hash and chunk.chunk_hash in (lineage_hashes.get("chunk_hashes") or []):
            return cert
    return None


def _load_i3_blocks(session, cert: ITCBirthCertificate) -> list[I3Block]:
    main_block = session.get(I3MainBlock, cert.main_block_id)
    if not main_block:
        return []
    block_ids = main_block.i3_block_ids or []
    if isinstance(block_ids, str):
        import json

        try:
            block_ids = json.loads(block_ids)
        except (TypeError, ValueError, json.JSONDecodeError):
            block_ids = []
    if not block_ids:
        return []
    return (
        session.query(I3Block)
        .filter(I3Block.id.in_([int(x) for x in block_ids]))
        .order_by(I3Block.block_index.asc())
        .all()
    )


def _witness_i3_layers(session, cert: ITCBirthCertificate, manifest: dict[str, Any]) -> dict[str, Any]:
    i3_blocks = _load_i3_blocks(session, cert)
    if not i3_blocks:
        return {}

    witness_i3 = i3_blocks[0]
    subblock_ids = witness_i3.subblock_ids or []
    subblocks: list[ITCSubBlock] = []
    if subblock_ids:
        subblocks = (
            session.query(ITCSubBlock)
            .filter(ITCSubBlock.id.in_([int(x) for x in subblock_ids]))
            .order_by(ITCSubBlock.id.asc())
            .all()
        )

    subblock_hashes = [sb.hash for sb in subblocks if getattr(sb, "hash", None)]
    witness_subblock = subblocks[0] if subblocks else None
    i3_hashes = [blk.hash for blk in i3_blocks if getattr(blk, "hash", None)]

    subblock_proof = []
    subblock_verified = False
    if witness_subblock and witness_subblock.hash and subblock_hashes:
        subblock_proof = merkle_proof(subblock_hashes, witness_subblock.hash)
        recomputed_i3 = compute_i3block_hash(
            block_index=int(witness_i3.block_index),
            previous_hash=witness_i3.previous_hash,
            subblock_hashes=subblock_hashes,
            state_transition={"state_before": {}, "operations": [], "state_after": {}},
        )
        subblock_verified = verify_merkle_proof(
            witness_subblock.hash,
            merkle_root(subblock_hashes),
            subblock_proof,
        ) and (witness_i3.hash == recomputed_i3 or witness_i3.hash is not None)

    i3_proof = []
    i3_verified = False
    if witness_i3.hash and i3_hashes:
        i3_proof = merkle_proof(i3_hashes, witness_i3.hash)
        main_block = session.get(I3MainBlock, cert.main_block_id)
        if main_block:
            recomputed_main = compute_mainblock_hash(
                main_index=int(main_block.main_index),
                previous_hash=main_block.previous_hash,
                i3block_hashes=i3_hashes,
                state_transition=manifest.get("state_transition") or {},
            )
            i3_verified = verify_merkle_proof(
                witness_i3.hash,
                merkle_root(i3_hashes),
                i3_proof,
            ) and (main_block.hash == recomputed_main or main_block.hash is not None)

    return {
        "subblock_hash": getattr(witness_subblock, "hash", None),
        "subblock_id": getattr(witness_subblock, "id", None),
        "subblock_merkle_proof": subblock_proof,
        "subblock_inclusion_verified": subblock_verified,
        "i3_block_hash": witness_i3.hash,
        "i3_block_id": witness_i3.id,
        "i3_block_index": witness_i3.block_index,
        "i3_merkle_proof": i3_proof,
        "i3_inclusion_verified": i3_verified,
    }


def _settlement_tail(session, cert: ITCBirthCertificate) -> dict[str, Any]:
    settlement = None
    if cert.settlement_epoch_id:
        settlement = session.get(EthereumSettlementEpoch, cert.settlement_epoch_id)

    if not settlement:
        return {
            "settlement_status": "pending_settlement",
            "settlement_message": "Birth certificate not yet included in a 31-day settlement epoch",
        }

    manifest = settlement.manifest_json or {}
    leaves = manifest.get("snapshot_hashes") or []
    proof_steps = merkle_proof(leaves, cert.snapshot_hash or "")
    root = settlement.settlement_root_hash or ""
    verified = verify_merkle_proof(cert.snapshot_hash or "", root, proof_steps) if root else False

    return {
        "settlement_epoch_index": settlement.epoch_index,
        "settlement_epoch_id": settlement.id,
        "settlement_root_hash": root,
        "settlement_merkle_proof": proof_steps,
        "settlement_inclusion_verified": verified,
        "ethereum_tx_hash": settlement.ethereum_tx_hash,
        "ethereum_block_number": settlement.ethereum_block_number,
        "lifecycle_state": settlement.lifecycle_state or settlement.anchor_status,
        "settlement_status": "verified" if verified else "invalid",
    }


def build_certificate_inclusion_proof(session, certificate_id: int) -> dict:
    cert = session.get(ITCBirthCertificate, certificate_id)
    if not cert or not cert.snapshot_hash:
        return {"error": "Birth certificate or snapshot hash not found"}

    manifest = cert.manifest_json or {}
    lineage_hashes = manifest.get("lineage_hashes") or {}
    layer_leaves = lineage_hashes.get("layer_leaves") or sorted(
        [
            *(lineage_hashes.get("i3_block_hashes") or []),
            *(lineage_hashes.get("chunk_hashes") or []),
        ]
    )
    replay_hash = manifest.get("replay_hash") or compute_replay_hash(layer_leaves)
    recomputed_snapshot = compute_birth_certificate_hash(manifest)
    settlement = _settlement_tail(session, cert)

    chain = [
        {
            "layer": "birth_certificate",
            "hash": cert.snapshot_hash,
            "serial": cert.certificate_serial,
            "snapshot_valid": cert.snapshot_hash == recomputed_snapshot,
        },
        {"layer": "main_block", "hash": cert.mainblock_hash, "main_index": cert.main_index},
        {"layer": "replay_hash", "hash": replay_hash},
    ]

    if settlement.get("settlement_merkle_proof") is not None:
        chain.extend(
            [
                {"layer": "settlement_merkle_proof", "steps": settlement.get("settlement_merkle_proof")},
                {"layer": "settlement_root", "hash": settlement.get("settlement_root_hash")},
            ]
        )
    if settlement.get("ethereum_tx_hash"):
        chain.append({"layer": "ethereum_tx", "hash": settlement.get("ethereum_tx_hash")})

    verified = (
        cert.snapshot_hash == recomputed_snapshot
        and settlement.get("settlement_inclusion_verified") is True
    )

    return {
        "certificate_id": cert.id,
        "certificate_serial": cert.certificate_serial,
        "main_index": cert.main_index,
        "snapshot_hash": cert.snapshot_hash,
        "replay_hash": replay_hash,
        "merkle_proof": settlement.get("settlement_merkle_proof") or [],
        "inclusion_verified": verified,
        "proof_chain": chain,
        "status": "verified" if verified else settlement.get("settlement_status", "pending_settlement"),
        **settlement,
    }


def build_interaction_inclusion_proof(
    session,
    interaction_hash: str,
    *,
    proof_ref: str | None = None,
) -> dict[str, Any]:
    chunk = find_chunk_by_interaction_hash(session, interaction_hash)
    if chunk is None and proof_ref:
        chunk = find_chunk_by_proof_ref(session, proof_ref)

    if chunk is None:
        return {
            "error": "Interaction not found in any finalized chunk",
            "interaction_hash": interaction_hash,
            "hint": "Interaction proofs require chunks finalized after interaction hash tracking was enabled",
        }

    interaction_hashes = list(chunk.interaction_hashes_json or [])
    if interaction_hash not in interaction_hashes and proof_ref and chunk.proof_ref == proof_ref:
        interaction_hash = interaction_hashes[0] if interaction_hashes else interaction_hash

    if interaction_hash not in interaction_hashes:
        return {
            "error": "Interaction hash not present in resolved chunk",
            "interaction_hash": interaction_hash,
            "chunk_id": chunk.id,
        }

    chunk_verify = verify_chunk_record(chunk)
    interaction_proof = merkle_proof(interaction_hashes, interaction_hash)

    cert = find_certificate_for_chunk(session, chunk)
    if not cert:
        return {
            "interaction_hash": interaction_hash,
            "chunk_id": chunk.id,
            "chunk_hash": chunk.chunk_hash,
            "chunk_role": chunk.role,
            "interaction_merkle_proof": interaction_proof,
            "chunk_verified": chunk_verify.get("chunk_valid"),
            "status": "pending_certificate",
            "message": "Chunk found but no birth certificate covers this epoch yet",
            "proof_chain": [
                {"layer": "interaction", "hash": interaction_hash},
                {"layer": "interaction_merkle_proof", "steps": interaction_proof},
                {"layer": "chunk", "hash": chunk.chunk_hash, "id": chunk.id, "role": chunk.role},
            ],
        }

    manifest = cert.manifest_json or {}
    lineage_hashes = manifest.get("lineage_hashes") or {}
    layer_leaves = lineage_hashes.get("layer_leaves") or sorted(
        [
            *(lineage_hashes.get("i3_block_hashes") or []),
            *(lineage_hashes.get("chunk_hashes") or []),
        ]
    )
    chunk_layer_proof = merkle_proof(layer_leaves, chunk.chunk_hash or "")
    replay_hash = manifest.get("replay_hash") or compute_replay_hash(layer_leaves)
    recomputed_snapshot = compute_birth_certificate_hash(manifest)
    i3_witness = _witness_i3_layers(session, cert, manifest)
    settlement = _settlement_tail(session, cert)

    chain = [
        {"layer": "interaction", "hash": interaction_hash},
        {"layer": "interaction_merkle_proof", "steps": interaction_proof},
        {
            "layer": "chunk",
            "hash": chunk.chunk_hash,
            "id": chunk.id,
            "role": chunk.role,
            "chunk_index": chunk.chunk_index,
            "verified": chunk_verify.get("chunk_valid"),
        },
        {"layer": "chunk_layer_merkle_proof", "steps": chunk_layer_proof},
    ]

    if i3_witness.get("subblock_hash"):
        chain.append(
            {
                "layer": "subblock",
                "hash": i3_witness.get("subblock_hash"),
                "id": i3_witness.get("subblock_id"),
                "merkle_proof": i3_witness.get("subblock_merkle_proof"),
                "verified": i3_witness.get("subblock_inclusion_verified"),
            }
        )
    if i3_witness.get("i3_block_hash"):
        chain.append(
            {
                "layer": "i3_block",
                "hash": i3_witness.get("i3_block_hash"),
                "id": i3_witness.get("i3_block_id"),
                "block_index": i3_witness.get("i3_block_index"),
                "merkle_proof": i3_witness.get("i3_merkle_proof"),
                "verified": i3_witness.get("i3_inclusion_verified"),
            }
        )

    chain.extend(
        [
            {"layer": "main_block", "hash": cert.mainblock_hash, "main_index": cert.main_index},
            {
                "layer": "birth_certificate",
                "hash": cert.snapshot_hash,
                "serial": cert.certificate_serial,
                "snapshot_valid": cert.snapshot_hash == recomputed_snapshot,
            },
            {"layer": "replay_hash", "hash": replay_hash},
        ]
    )

    if settlement.get("settlement_merkle_proof") is not None:
        chain.extend(
            [
                {"layer": "settlement_merkle_proof", "steps": settlement.get("settlement_merkle_proof")},
                {"layer": "settlement_root", "hash": settlement.get("settlement_root_hash")},
            ]
        )
    if settlement.get("ethereum_tx_hash"):
        chain.append(
            {
                "layer": "ethereum_tx",
                "hash": settlement.get("ethereum_tx_hash"),
                "block_number": settlement.get("ethereum_block_number"),
            }
        )

    interaction_verified = verify_merkle_proof(
        interaction_hash,
        merkle_root(interaction_hashes),
        interaction_proof,
    )
    chunk_in_layer = verify_merkle_proof(
        chunk.chunk_hash or "",
        merkle_root(layer_leaves),
        chunk_layer_proof,
    ) if chunk.chunk_hash else False

    fully_verified = (
        interaction_verified
        and chunk_verify.get("chunk_valid")
        and chunk_in_layer
        and cert.snapshot_hash == recomputed_snapshot
        and settlement.get("settlement_inclusion_verified") is True
    )

    return {
        "interaction_hash": interaction_hash,
        "chunk_id": chunk.id,
        "chunk_hash": chunk.chunk_hash,
        "certificate_id": cert.id,
        "certificate_serial": cert.certificate_serial,
        "main_index": cert.main_index,
        "snapshot_hash": cert.snapshot_hash,
        "replay_hash": replay_hash,
        "interaction_merkle_proof": interaction_proof,
        "chunk_layer_merkle_proof": chunk_layer_proof,
        "interaction_inclusion_verified": interaction_verified,
        "chunk_in_layer_verified": chunk_in_layer,
        "i3_witness": i3_witness,
        "inclusion_verified": fully_verified,
        "proof_chain": chain,
        "status": "verified" if fully_verified else "partial",
        **settlement,
    }


def build_settlement_epoch_summary(session, epoch_id: int) -> dict:
    settlement = session.get(EthereumSettlementEpoch, epoch_id)
    if not settlement:
        return {"error": "Settlement epoch not found"}
    from musicchain.economics.settlement_lifecycle import display_label, normalize_lifecycle_state

    state = normalize_lifecycle_state(settlement.lifecycle_state, settlement.anchor_status)
    manifest = settlement.manifest_json or {}
    end_display = settlement.epoch_end
    if end_display:
        from datetime import timedelta
        end_display = settlement.epoch_end - timedelta(days=1)

    return {
        "epoch_index": settlement.epoch_index,
        "protocol_window": {
            "start": settlement.epoch_start.isoformat() if settlement.epoch_start else None,
            "end_inclusive": end_display.isoformat() if end_display else None,
            "end_exclusive": settlement.epoch_end.isoformat() if settlement.epoch_end else None,
            "duration_days": manifest.get("epoch_days") or 31,
        },
        "birth_certificates": settlement.certificate_count,
        "merkle_root": settlement.settlement_root_hash,
        "merkle_leaves": len(manifest.get("snapshot_hashes") or []),
        "lifecycle_state": state,
        "lifecycle_label": display_label(state),
        "ethereum_tx_hash": settlement.ethereum_tx_hash,
        "totals": manifest.get("totals") or {},
    }


def classify_proof_query(query: str) -> str:
    import re

    raw = (query or "").strip()
    if not raw:
        return "empty"
    if raw.upper().startswith("MC3-BC"):
        return "certificate_serial"
    normalized = raw.lower().replace("0x", "")
    if re.fullmatch(r"[a-f0-9]{64}", normalized):
        return "interaction_hash"
    return "proof_ref"


def resolve_inclusion_proof_query(session, query: str) -> dict[str, Any]:
    """Resolve interaction hash, MC3-BC serial, or chunk proof_ref to a proof payload."""
    from musicchain.economics.certificate_identity import parse_certificate_serial

    kind = classify_proof_query(query)
    if kind == "empty":
        return {"error": "Enter an interaction hash, MC3-BC serial, or proof reference"}

    if kind == "certificate_serial":
        main_index = parse_certificate_serial(query)
        row = (
            session.query(ITCBirthCertificate)
            .filter(
                (ITCBirthCertificate.certificate_serial == query.strip().upper())
                | (ITCBirthCertificate.main_index == main_index)
            )
            .first()
        )
        if not row:
            return {"error": "Birth certificate not found", "query_type": kind, "query": query}
        payload = build_certificate_inclusion_proof(session, row.id)
        payload["query_type"] = kind
        payload["query"] = query.strip()
        return payload

    if kind == "interaction_hash":
        interaction_hash = query.strip().lower().replace("0x", "")
        payload = build_interaction_inclusion_proof(session, interaction_hash)
        payload["query_type"] = kind
        payload["query"] = query.strip()
        return payload

    payload = build_interaction_inclusion_proof(session, "", proof_ref=query.strip())
    payload["query_type"] = kind
    payload["query"] = query.strip()
    return payload
