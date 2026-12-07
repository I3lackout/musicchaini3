"""ITC Birth Certificate — complete economic photograph at Main Block birth."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func

from extensions import db
from musicchain.economics.certificate_identity import format_certificate_serial
from musicchain.economics.layer_identity import (
    compute_birth_certificate_hash,
    compute_mainblock_hash,
    compute_replay_hash,
    resource_state,
)
from musicchain.economics.state_transition import (
    build_operations_from_event_types,
    build_state_transition,
    merge_event_type_counts,
    treasury_state_from_musicchain,
)
from musicchain.models.economic_history_store import ITCBirthCertificate

try:
    from blockchain_models import MusicChain, Track, User
    from hybrid_bridge_models import IX3ChunkRecord
    from i3_blockchain_pipeline import I3Block, I3MainBlock, ITCSubBlock
except ImportError:  # pragma: no cover
    MusicChain = Track = User = IX3ChunkRecord = I3Block = I3MainBlock = ITCSubBlock = None


def _iso(value) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _d(value) -> float:
    try:
        return float(Decimal(str(value or 0)))
    except Exception:
        return 0.0


def _triad_percentages(activist_units: int, creator_units: int, chain_units: int) -> dict[str, float]:
    total = activist_units + creator_units + chain_units
    if total <= 0:
        return {"activist": 0.0, "creator": 0.0, "musicchain": 0.0}
    return {
        "activist": round(100.0 * activist_units / total, 1),
        "creator": round(100.0 * creator_units / total, 1),
        "musicchain": round(100.0 * chain_units / total, 1),
    }


def _window_bounds(session, main_block: I3MainBlock) -> tuple[datetime | None, datetime]:
    previous = (
        session.query(I3MainBlock)
        .filter(I3MainBlock.main_index < main_block.main_index)
        .order_by(I3MainBlock.main_index.desc())
        .first()
    )
    start = previous.created_at if previous and previous.created_at else None
    end = main_block.created_at or datetime.utcnow()
    return start, end


def _collect_epoch_chunks(session, start: datetime | None, end: datetime):
    query = session.query(IX3ChunkRecord).filter(IX3ChunkRecord.created_at <= end)
    if start is not None:
        query = query.filter(IX3ChunkRecord.created_at > start)
    return query.order_by(IX3ChunkRecord.created_at.asc()).all()


def _count_subblocks(session, i3_blocks: list[I3Block]) -> int:
    subblock_ids: list[int] = []
    for block in i3_blocks:
        for raw_id in block.subblock_ids or []:
            try:
                subblock_ids.append(int(raw_id))
            except (TypeError, ValueError):
                continue
    if not subblock_ids:
        return 0
    return (
        session.query(func.count(ITCSubBlock.id))
        .filter(ITCSubBlock.id.in_(subblock_ids))
        .scalar()
        or 0
    )


def _collect_subblock_hashes(session, i3_blocks: list[I3Block]) -> list[str]:
    subblock_ids: list[int] = []
    for block in i3_blocks:
        for raw_id in block.subblock_ids or []:
            try:
                subblock_ids.append(int(raw_id))
            except (TypeError, ValueError):
                continue
    if not subblock_ids:
        return []
    rows = (
        session.query(ITCSubBlock.hash)
        .filter(ITCSubBlock.id.in_(subblock_ids))
        .order_by(ITCSubBlock.id.asc())
        .all()
    )
    return [row[0] for row in rows if row[0]]


def build_main_block_manifest(
    session,
    main_block: I3MainBlock,
    i3_blocks: list[I3Block],
    *,
    state_before: dict[str, str] | None = None,
    state_after: dict[str, str] | None = None,
) -> dict[str, Any]:
    start, end = _window_bounds(session, main_block)
    chunks = _collect_epoch_chunks(session, start, end)

    activist_units = sum(int(c.event_count or 0) for c in chunks if c.role == "activist")
    creator_units = sum(int(c.event_count or 0) for c in chunks if c.role == "artist")
    chain_units = sum(int(c.event_count or 0) for c in chunks if c.role == "musicchain")
    interaction_count = activist_units + creator_units + chain_units

    event_types = merge_event_type_counts(*(c.event_types for c in chunks))
    subblock_count = _count_subblocks(session, i3_blocks)

    listener_count = session.query(func.count(User.id)).scalar() or 0
    creator_count = (
        session.query(func.count(func.distinct(Track.user_id)))
        .filter(Track.user_id.isnot(None))
        .scalar()
        or 0
    )
    track_count = session.query(func.count(Track.id)).scalar() or 0

    i3_hashes = [blk.hash for blk in i3_blocks if getattr(blk, "hash", None)]
    chunk_hashes = [c.chunk_hash for c in chunks if getattr(c, "chunk_hash", None)]
    subblock_hashes = _collect_subblock_hashes(session, i3_blocks)

    operations = build_operations_from_event_types(
        event_types,
        net_mccc=main_block.mc_used,
        net_fuel=main_block.fuel_used,
        net_gas=main_block.gas_used,
        net_itc=main_block.itc_minted,
    )
    before = state_before or resource_state()
    after = state_after or before
    state_transition = build_state_transition(
        before=before,
        operations=operations,
        after=after,
    )

    manifest = {
        "certificate_type": "itc_birth_certificate",
        "certificate_number": int(main_block.main_index),
        "certificate_serial": format_certificate_serial(int(main_block.main_index), main_block.created_at),
        "born_at": _iso(main_block.created_at),
        "main_block": {
            "id": int(main_block.id),
            "main_index": int(main_block.main_index),
            "hash": main_block.hash,
            "previous_hash": main_block.previous_hash,
            "i3_block_ids": [int(b.id) for b in i3_blocks],
            "i3_block_hashes": i3_hashes,
        },
        "lineage": {
            "i3_blocks": len(i3_blocks),
            "subblocks": int(subblock_count),
            "chunks": len(chunks),
            "interactions": int(interaction_count),
        },
        "lineage_hashes": {
            "chunk_hashes": chunk_hashes,
            "subblock_hashes": subblock_hashes,
            "i3_block_hashes": i3_hashes,
            "layer_leaves": sorted([*i3_hashes, *chunk_hashes]),
        },
        "resources": {
            "mccc": _d(main_block.mc_used),
            "fuel": _d(main_block.fuel_used),
            "gas": _d(main_block.gas_used),
            "itc_minted": _d(main_block.itc_minted),
        },
        "triad": _triad_percentages(activist_units, creator_units, chain_units),
        "network": {
            "users": int(listener_count),
            "creators": int(creator_count),
            "tracks": int(track_count),
            "listening_hours": round(interaction_count / 3600.0, 2),
        },
        "state_transition": state_transition,
        "replay_hash": compute_replay_hash([*i3_hashes, *chunk_hashes]),
        "epoch": {
            "start": _iso(start),
            "end": _iso(end),
        },
    }
    manifest["snapshot_hash"] = compute_birth_certificate_hash(manifest)
    return manifest


def ensure_main_block_hash(
    main_block: I3MainBlock,
    i3_blocks: list[I3Block],
    state_transition: dict[str, Any],
) -> str:
    hashes = [blk.hash for blk in i3_blocks if getattr(blk, "hash", None)]
    main_hash = compute_mainblock_hash(
        main_index=int(main_block.main_index),
        previous_hash=main_block.previous_hash,
        i3block_hashes=hashes,
        state_transition=state_transition,
    )
    main_block.hash = main_hash
    return main_hash


def issue_birth_certificate(
    session,
    main_block: I3MainBlock,
    *,
    state_before: dict[str, str] | None = None,
    state_after: dict[str, str] | None = None,
) -> ITCBirthCertificate | None:
    if main_block is None:
        return None

    existing = (
        session.query(ITCBirthCertificate)
        .filter_by(main_block_id=main_block.id)
        .first()
    )
    if existing:
        if not existing.certificate_serial:
            serial = format_certificate_serial(int(existing.main_index), existing.created_at)
            existing.certificate_serial = serial
            manifest = dict(existing.manifest_json or {})
            manifest["certificate_serial"] = serial
            existing.manifest_json = manifest
        return existing

    block_ids = main_block.i3_block_ids or []
    if isinstance(block_ids, str):
        import json

        try:
            block_ids = json.loads(block_ids)
        except (TypeError, ValueError, json.JSONDecodeError):
            block_ids = []

    i3_blocks = []
    if block_ids:
        i3_blocks = (
            session.query(I3Block)
            .filter(I3Block.id.in_([int(x) for x in block_ids]))
            .order_by(I3Block.block_index.asc())
            .all()
        )

    manifest = build_main_block_manifest(
        session,
        main_block,
        i3_blocks,
        state_before=state_before,
        state_after=state_after,
    )
    state_transition = manifest.get("state_transition") or {}
    ensure_main_block_hash(main_block, i3_blocks, state_transition)

    certificate = ITCBirthCertificate(
        main_block_id=int(main_block.id),
        main_index=int(main_block.main_index),
        certificate_number=int(main_block.main_index),
        certificate_serial=manifest.get("certificate_serial"),
        manifest_json=manifest,
        snapshot_hash=manifest.get("snapshot_hash"),
        mainblock_hash=main_block.hash,
        replay_hash=manifest.get("replay_hash"),
        state_before_json=state_transition.get("state_before"),
        state_after_json=state_transition.get("state_after"),
        operations_json=state_transition.get("operations"),
        created_at=main_block.created_at or datetime.utcnow(),
    )
    session.add(certificate)
    session.flush()
    return certificate


def capture_treasury_state(session) -> dict[str, str]:
    row = session.query(MusicChain).first()
    return treasury_state_from_musicchain(row)


def mint_state_after(state_before: dict[str, str], itc_minted: Any) -> dict[str, str]:
    from decimal import Decimal

    after = dict(state_before)
    after["itc"] = str(Decimal(after.get("itc", "0")) + Decimal(str(itc_minted or 0)))
    return after
