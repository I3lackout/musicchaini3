"""Retroactive Legacy Upload → Chain Entry Declaration Engine.

Declares older / pre-chain track uploads into deterministic, idempotent chain entries:
  1. Gold ``ActionBlock`` (``action_type='UPLOAD_TRACK'``)
  2. Linked ``BlockModel`` (``block_type='action_upload_track'``)
  3. Genesis ``TrackBlock`` + ``TrackChain`` link (updating ``Track.chain_head_id``)

Strict invariants:
- ZERO balance mutation: historical declarations never debit or credit User balances.
- Strictly idempotent: calling declaration repeatedly creates only missing entries.
- Ownership / Admin gated: only the track owner or an admin may declare a track.
- Deleted tracks (``is_deleted=True``) are rejected.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import func, or_

import blockchain_models as models


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _normalize_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    return _utcnow_naive()


def _payload_matches_track(payload: Any, track_id: int) -> bool:
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except Exception:
            return False
    if not isinstance(payload, dict):
        return False
    try:
        return int(payload.get("track_id")) == int(track_id)
    except (TypeError, ValueError):
        return False


def _find_upload_action_block(session, track_id: int):
    rows = (
        session.query(models.ActionBlock)
        .filter(models.ActionBlock.action_type == "UPLOAD_TRACK")
        .order_by(models.ActionBlock.id.asc())
        .all()
    )
    for row in rows:
        if _payload_matches_track(row.payload_json, track_id):
            return row
    return None


def _find_block_model_for_action(session, action_block) -> Optional[Any]:
    if action_block is None or not getattr(action_block, "block_hash", None):
        return None
    return (
        session.query(models.BlockModel)
        .filter(models.BlockModel.hash == action_block.block_hash)
        .first()
    )


def _find_track_chain_entry(session, track_id: int) -> Optional[Any]:
    return (
        session.query(models.TrackChain)
        .filter(models.TrackChain.track_id == int(track_id))
        .order_by(models.TrackChain.id.asc())
        .first()
    )


@dataclass
class TrackChainDeclarationStatus:
    track_id: int
    title: str
    artistname: str
    user_id: Optional[int]
    uploaded_at: Optional[str]
    status: str  # "declared" | "partial" | "undeclared"
    has_action_block: bool
    has_block_model: bool
    has_track_chain: bool
    action_block_id: Optional[int] = None
    action_block_hash: Optional[str] = None
    block_model_id: Optional[int] = None
    block_model_index: Optional[int] = None
    track_chain_id: Optional[int] = None
    missing_entries: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def inspect_track_chain_entries(session, track) -> TrackChainDeclarationStatus:
    """Inspect whether a Track has its ActionBlock, BlockModel, and TrackChain genesis entries."""
    action_block = _find_upload_action_block(session, int(track.id))
    block_model = _find_block_model_for_action(session, action_block)
    track_chain = _find_track_chain_entry(session, int(track.id))

    missing: List[str] = []
    if action_block is None:
        missing.append("action_block")
    if block_model is None:
        missing.append("block_model")
    if track_chain is None:
        missing.append("track_chain")

    if not missing:
        status = "declared"
    elif len(missing) == 3:
        status = "undeclared"
    else:
        status = "partial"

    uploaded_iso = (
        track.uploaded_at.isoformat() if isinstance(getattr(track, "uploaded_at", None), datetime) else None
    )
    return TrackChainDeclarationStatus(
        track_id=int(track.id),
        title=str(getattr(track, "title", None) or getattr(track, "trackname", None) or f"Track #{track.id}"),
        artistname=str(getattr(track, "artistname", None) or "Unknown Artist"),
        user_id=int(track.user_id) if getattr(track, "user_id", None) is not None else None,
        uploaded_at=uploaded_iso,
        status=status,
        has_action_block=action_block is not None,
        has_block_model=block_model is not None,
        has_track_chain=track_chain is not None,
        action_block_id=int(action_block.id) if action_block is not None and action_block.id is not None else None,
        action_block_hash=getattr(action_block, "block_hash", None) if action_block is not None else None,
        block_model_id=int(block_model.id) if block_model is not None and block_model.id is not None else None,
        block_model_index=int(block_model.index) if block_model is not None and block_model.index is not None else None,
        track_chain_id=int(track_chain.id) if track_chain is not None and track_chain.id is not None else None,
        missing_entries=missing,
    )


def list_track_chain_declarations(
    session,
    *,
    user_id: Optional[int] = None,
    include_all: bool = False,
    limit: int = 100,
) -> Dict[str, Any]:
    """List active tracks with chain-entry declaration coverage and summary counts."""
    bounded_limit = max(1, min(int(limit or 100), 250))
    query = session.query(models.Track).filter(
        or_(models.Track.is_deleted == False, models.Track.is_deleted.is_(None))  # noqa: E712
    )
    if not include_all:
        if user_id is None:
            return {
                "summary": {"total": 0, "declared": 0, "partial": 0, "undeclared": 0},
                "tracks": [],
            }
        query = query.filter(models.Track.user_id == int(user_id))

    tracks = query.order_by(models.Track.uploaded_at.asc(), models.Track.id.asc()).limit(bounded_limit).all()

    items: List[Dict[str, Any]] = []
    counts = {"total": 0, "declared": 0, "partial": 0, "undeclared": 0}
    for track in tracks:
        info = inspect_track_chain_entries(session, track)
        counts["total"] += 1
        counts[info.status] += 1
        items.append(info.to_dict())

    return {
        "summary": counts,
        "tracks": items,
    }


def _next_action_block_head(session):
    prev = (
        session.query(models.ActionBlock)
        .order_by(models.ActionBlock.block_number.desc())
        .with_for_update()
        .first()
    )
    if prev is None:
        return 1, "GENESIS_ACTION_BLOCK", None
    return int(prev.block_number) + 1, prev.block_hash, prev.confirmation_hash


def declare_legacy_upload_into_chain(
    session,
    track_id: int,
    actor_user_id: int,
    *,
    dry_run: bool = False,
    allow_admin: bool = False,
    commit: bool = True,
) -> Dict[str, Any]:
    """Declare an existing (legacy) track upload into missing chain entries with zero balance mutation."""
    track = (
        session.query(models.Track)
        .filter(models.Track.id == int(track_id))
        .with_for_update()
        .first()
    )
    if track is None:
        return {"ok": False, "status_code": 404, "error": "Track not found."}

    if getattr(track, "is_deleted", False):
        return {"ok": False, "status_code": 400, "error": "Deleted tracks cannot be declared into the chain."}

    is_owner = track.user_id is not None and int(track.user_id) == int(actor_user_id)
    if not is_owner and not allow_admin:
        return {
            "ok": False,
            "status_code": 403,
            "error": "Only the track owner or an administrator can declare this upload into the chain.",
        }

    before = inspect_track_chain_entries(session, track)
    if not before.missing_entries:
        return {
            "ok": True,
            "status_code": 200,
            "dry_run": bool(dry_run),
            "already_declared": True,
            "created_entries": [],
            "zero_balance_mutation": True,
            "declaration": before.to_dict(),
        }

    if dry_run:
        return {
            "ok": True,
            "status_code": 200,
            "dry_run": True,
            "already_declared": False,
            "would_create": list(before.missing_entries),
            "created_entries": [],
            "zero_balance_mutation": True,
            "declaration": before.to_dict(),
        }

    created: List[str] = []
    declared_at = _normalize_dt(getattr(track, "uploaded_at", None))
    owner_id = int(track.user_id) if track.user_id is not None else int(actor_user_id)
    track_title = str(getattr(track, "title", None) or getattr(track, "trackname", None) or f"Track #{track.id}")
    track_type = str(getattr(track, "track_type", None) or getattr(track, "type", None) or "song")

    # 1. Gold ActionBlock (UPLOAD_TRACK)
    action_block = _find_upload_action_block(session, int(track.id))
    if action_block is None:
        next_num, prev_hash, prev_conf = _next_action_block_head(session)
        payload = {
            "track_id": int(track.id),
            "track_title": track_title,
            "track_type": track_type,
            "artistname": str(getattr(track, "artistname", None) or ""),
            "file_hash": getattr(track, "file_hash", None),
            "retroactive_declaration": True,
            "zero_balance_mutation": True,
            "declared_by_user_id": int(actor_user_id),
            "declared_at_utc": _utcnow_naive().isoformat(),
            "original_uploaded_at": declared_at.isoformat(),
            "cost_breakdown": {
                "retroactive_declaration": True,
                "zero_balance_mutation": True,
                "pia_paid": 0.0,
                "tia_paid": 0.0,
                "fuel_consumed": 0.0,
                "gas_received": 0.0,
            },
            "resource_deltas": {
                "pinteraction": 0.0,
                "tinteraction": 0.0,
                "fuel": 0.0,
                "gas": 0.0,
            },
        }
        chain_effects = {
            "track_minted": True,
            "retroactive_declaration": True,
            "zero_balance_mutation": True,
            "track_id": int(track.id),
            "track_title": track_title,
            "track_type": track_type,
            "chain_entry_created": True,
        }
        conf_seed = f"{owner_id}:UPLOAD_TRACK:legacy_declare:{track.id}:{declared_at.isoformat()}"
        confirmation_hash = hashlib.sha256(conf_seed.encode("utf-8")).hexdigest()
        block_seed = json.dumps(
            {
                "action_type": "UPLOAD_TRACK",
                "actor_user_id": owner_id,
                "block_number": next_num,
                "prev_hash": prev_hash,
                "track_id": int(track.id),
                "confirmation_hash": confirmation_hash,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        block_hash = hashlib.sha256(block_seed.encode("utf-8")).hexdigest()

        action_block = models.ActionBlock(
            action_type="UPLOAD_TRACK",
            actor_user_id=owner_id,
            target_user_id=owner_id,
            payload=payload,
            prev_hash=prev_hash,
            block_number=next_num,
            created_at=declared_at,
        )
        action_block.chain_effects_json = chain_effects
        action_block.confirmation_hash = confirmation_hash
        action_block.previous_confirmation_hash = prev_conf
        action_block.block_hash = block_hash
        action_block.color = "gold"
        action_block.is_irreversible = True
        session.add(action_block)
        session.flush()
        created.append("action_block")

    # 2. Linked BlockModel (may be auto-created by ActionBlock after_insert listener)
    block_model = _find_block_model_for_action(session, action_block)
    if block_model is None and action_block is not None:
        max_idx = session.query(func.max(models.BlockModel.index)).scalar()
        next_bm_index = int(max_idx) + 1 if max_idx is not None else 1
        block_model = models.BlockModel(
            index=next_bm_index,
            timestamp=action_block.created_at or declared_at,
            data=json.dumps(
                {
                    "action_type": action_block.action_type,
                    "actor_user_id": action_block.actor_user_id,
                    "target_user_id": action_block.target_user_id,
                    "payload": action_block.payload_json,
                    "chain_effects": action_block.chain_effects_json,
                    "actionblock_id": action_block.id,
                    "actionblock_hash": action_block.block_hash,
                    "confirmation_hash": action_block.confirmation_hash,
                    "previous_confirmation_hash": action_block.previous_confirmation_hash,
                    "retroactive_declaration": True,
                },
                default=str,
            ),
            previous_hash=action_block.prev_hash or "0",
            hash=action_block.block_hash,
            nonce=int(action_block.block_number or 0),
            block_type="action_upload_track",
            user_id=action_block.actor_user_id,
            track_id=int(track.id),
        )
        session.add(block_model)
        session.flush()
        created.append("block_model")
    elif block_model is not None and not before.has_block_model:
        created.append("block_model")

    # 3. Genesis TrackBlock + TrackChain
    track_chain = _find_track_chain_entry(session, int(track.id))
    if track_chain is None:
        tb = models.TrackBlock(
            is_genesis=True,
            genesis_index=0,
            track_id=int(track.id),
            title=track_title[:255],
            genre=(getattr(track, "genre", None) or "")[:50],
            artistname=str(getattr(track, "artistname", None) or "")[:255],
            listenings=int(getattr(track, "listenings", 0) or 0),
            playtime=float(getattr(track, "playtime", 0.0) or 0.0),
            like_count=int(getattr(track, "like_count", 0) or 0),
            boost_count=int(getattr(track, "boost_count", 0) or 0),
            track_followers_count=int(getattr(track, "track_followers_count", 0) or 0),
            downloads_count=int(getattr(track, "downloads_count", 0) or 0),
            comment_count=int(getattr(track, "comment_count", 0) or 0),
            mccc=float(getattr(track, "mccc", 0.0) or 0.0),
            fuel=float(getattr(track, "fuel", 0.0) or 0.0),
            gas=float(getattr(track, "gas", 0.0) or 0.0),
        )
        session.add(tb)
        session.flush()

        track_chain = models.TrackChain(
            block_id=int(tb.id),
            track_id=int(track.id),
            reason="legacy_upload_chain_declaration",
            mccc=float(getattr(track, "mccc", 0.0) or 0.0),
            fuel=float(getattr(track, "fuel", 0.0) or 0.0),
            gas=float(getattr(track, "gas", 0.0) or 0.0),
        )
        session.add(track_chain)
        session.flush()
        if getattr(track, "chain_head_id", None) is None:
            track.chain_head_id = int(track_chain.id)
            session.add(track)
        created.append("track_chain")

    try:
        from musicchain.security.i3_guardian import record_guardian_audit

        record_guardian_audit(
            session,
            action="track.legacy_upload_declared",
            actor_user_id=int(actor_user_id),
            target_user_id=owner_id,
            details={
                "track_id": int(track.id),
                "created_entries": created,
                "action_block_id": int(action_block.id) if action_block and action_block.id else None,
                "zero_balance_mutation": True,
            },
        )
    except Exception:
        pass

    if commit:
        session.commit()

    after = inspect_track_chain_entries(session, track)
    return {
        "ok": True,
        "status_code": 201 if created else 200,
        "dry_run": False,
        "already_declared": False,
        "created_entries": created,
        "zero_balance_mutation": True,
        "declaration": after.to_dict(),
    }


def declare_legacy_uploads_batch(
    session,
    track_ids: Sequence[int],
    actor_user_id: int,
    *,
    dry_run: bool = False,
    allow_admin: bool = False,
    max_batch: int = 25,
) -> Dict[str, Any]:
    """Declare up to ``max_batch`` legacy uploads into chain entries."""
    unique_ids: List[int] = []
    seen = set()
    for raw_id in track_ids or []:
        try:
            tid = int(raw_id)
        except (TypeError, ValueError):
            continue
        if tid > 0 and tid not in seen:
            seen.add(tid)
            unique_ids.append(tid)
        if len(unique_ids) >= max_batch:
            break

    results: List[Dict[str, Any]] = []
    declared_count = 0
    already_count = 0
    failed_count = 0
    for tid in unique_ids:
        res = declare_legacy_upload_into_chain(
            session,
            tid,
            actor_user_id,
            dry_run=dry_run,
            allow_admin=allow_admin,
            commit=not dry_run,
        )
        results.append(res)
        if not res.get("ok"):
            failed_count += 1
        elif res.get("already_declared"):
            already_count += 1
        else:
            declared_count += 1

    return {
        "ok": failed_count == 0,
        "dry_run": bool(dry_run),
        "processed": len(unique_ids),
        "declared": declared_count,
        "already_declared": already_count,
        "failed": failed_count,
        "results": results,
    }
