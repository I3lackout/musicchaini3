"""
Atomic listen commit envelope — single event_id through economy, chain, notify, soul store.

    prepare_listen_commit()  → ListenCommitResult (reduce_listen_commit)
    persist_listen_triad_event()
    refresh_track_soul_snapshot()
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any, Dict, Mapping, Optional, Sequence

from extensions import db
from musicchain.core.track_soul_reducer import (
    REDUCER_VERSION,
    ListenCommitResult,
    reduce_listen_commit,
    reduce_track_soul,
)

logger = logging.getLogger(__name__)


def prepare_listen_commit(
    *,
    track_id: int,
    listener_id: int,
    creator_id: int,
    seconds: float,
    rewards_flat: Mapping[str, float],
    listener_is_founding: bool = False,
    event_id: Optional[str] = None,
    field_state_hint: str = "",
) -> ListenCommitResult:
    """Write-path reducer — one canonical listen_triad for the whole commit."""
    return reduce_listen_commit(
        track_id=track_id,
        listener_id=listener_id,
        creator_id=creator_id,
        seconds=seconds,
        rewards_flat=rewards_flat,
        listener_is_founding=listener_is_founding,
        event_id=event_id,
        field_state_hint=field_state_hint,
    )


def persist_listen_triad_event(
    session,
    commit: ListenCommitResult,
    *,
    committed_at: Optional[datetime] = None,
) -> bool:
    """Append listen_triad_events row; no-op if table missing."""
    try:
        from musicchain.models.triad_soul_store import ListenTriadEventRow
        from sqlalchemy.exc import SQLAlchemyError

        triad = commit.triad
        row = ListenTriadEventRow(
            event_id=commit.event_id,
            track_id=int(triad.track_id),
            listener_id=int(triad.listener_id),
            creator_id=int(triad.creator_id),
            seconds=float(triad.seconds),
            stabilizer=float(commit.stabilizer),
            listener_is_founding=bool(triad.listener_is_founding),
            payload=dict(commit.triad_chain_dict),
            genealogy=dict(commit.genealogy),
            committed_at=committed_at or datetime.now(timezone.utc),
        )
        session.merge(row)
        return True
    except SQLAlchemyError as exc:
        logger.warning("listen_triad_events persist skipped: %s", exc)
        return False
    except Exception as exc:
        logger.debug("listen_triad_events table not ready: %s", exc)
        return False


def load_track_soul_snapshot(
    session,
    track_id: int,
    *,
    as_of: Optional[date] = None,
) -> Optional[Any]:
    """Read materialized TrackSoulState; None if missing or table unavailable."""
    try:
        from musicchain.models.triad_soul_store import TrackSoulSnapshotRow
        from musicchain.core.track_field_pressure_loader import resolve_as_of_date
        from musicchain.core.track_soul_reducer import (
            REDUCER_VERSION,
            track_soul_state_from_blob,
        )

        eval_day = resolve_as_of_date(as_of)
        row = (
            session.query(TrackSoulSnapshotRow)
            .filter_by(
                track_id=int(track_id),
                as_of=eval_day,
                reducer_version=REDUCER_VERSION,
            )
            .first()
        )
        if not row or not row.state:
            return None
        blob = dict(row.state)
        blob.setdefault("track_id", int(track_id))
        blob.setdefault("as_of", str(eval_day))
        return track_soul_state_from_blob(blob)
    except Exception as exc:
        logger.debug("track_soul_snapshots read skipped: %s", exc)
        return None


def load_track_soul_snapshots_batch(
    session,
    track_ids: Sequence[int],
    *,
    as_of: Optional[date] = None,
) -> Dict[int, Any]:
    """Batch-read materialized TrackSoulState snapshots for multiple track IDs in one query."""
    clean_ids = [int(tid) for tid in dict.fromkeys(track_ids) if tid]
    if not clean_ids:
        return {}
    out: Dict[int, Any] = {}
    try:
        from musicchain.models.triad_soul_store import TrackSoulSnapshotRow
        from musicchain.core.track_field_pressure_loader import resolve_as_of_date
        from musicchain.core.track_soul_reducer import (
            REDUCER_VERSION,
            track_soul_state_from_blob,
        )

        eval_day = resolve_as_of_date(as_of)
        rows = (
            session.query(TrackSoulSnapshotRow)
            .filter(
                TrackSoulSnapshotRow.track_id.in_(clean_ids),
                TrackSoulSnapshotRow.as_of == eval_day,
                TrackSoulSnapshotRow.reducer_version == REDUCER_VERSION,
            )
            .all()
        )
        for row in rows:
            if not row or not row.state:
                continue
            tid = int(row.track_id)
            blob = dict(row.state)
            blob.setdefault("track_id", tid)
            blob.setdefault("as_of", str(eval_day))
            out[tid] = track_soul_state_from_blob(blob)
    except Exception as exc:
        logger.debug("track_soul_snapshots batch read skipped: %s", exc)
    return out


def batch_load_or_reduce_track_soul_states(
    session,
    track_ids: Sequence[int],
    *,
    replay: bool = False,
    as_of: Optional[date] = None,
) -> Dict[int, Any]:
    """Read materialized snapshots in batch and reduce only missing track IDs."""
    clean_ids = [int(tid) for tid in dict.fromkeys(track_ids) if tid]
    if not clean_ids:
        return {}
    states: Dict[int, Any] = (
        load_track_soul_snapshots_batch(session, clean_ids, as_of=as_of)
        if not replay
        else {}
    )
    for tid in clean_ids:
        if tid in states:
            continue
        try:
            states[tid] = reduce_track_soul(
                session,
                tid,
                as_of=as_of,
                replay=replay,
            )
        except Exception as exc:
            logger.debug("Track soul reduce skipped for %s: %s", tid, exc)
    return states


def get_track_soul_state(
    session,
    track_id: int,
    *,
    replay: bool = False,
    as_of: Optional[date] = None,
):
    """
    Canonical state read — snapshot cache unless replay=True or cache miss.
    """
    if not replay:
        cached = load_track_soul_snapshot(session, track_id, as_of=as_of)
        if cached is not None:
            return cached
    return reduce_track_soul(
        session,
        int(track_id),
        as_of=as_of,
        replay=replay,
    )


def refresh_track_soul_snapshot(
    session,
    track_id: int,
    *,
    as_of: Optional[date] = None,
    track_title: str = "",
) -> bool:
    """Upsert materialized TrackSoulState JSON after a commit."""
    try:
        from musicchain.models.triad_soul_store import TrackSoulSnapshotRow
        from musicchain.core.track_field_pressure_loader import resolve_as_of_date
        from sqlalchemy.exc import SQLAlchemyError

        eval_day = resolve_as_of_date(as_of)
        soul = reduce_track_soul(session, int(track_id), as_of=eval_day)
        api_payload = soul.to_soul_api(track_title=track_title)
        state_blob = {
            "reducer_version": soul.reducer_version,
            "track_id": soul.track_id,
            "as_of": soul.as_of,
            "memory_days": soul.memory_days,
            "interaction": soul.interaction.to_dict(),
            "tfps": soul.tfps.to_dict(),
            "semantic": soul.semantic.to_dict(),
            "economy": soul.economy.to_dict(),
            "soul_api": api_payload,
            "block_projections": soul.to_block_projections(),
        }

        existing = (
            session.query(TrackSoulSnapshotRow)
            .filter_by(
                track_id=int(track_id),
                as_of=eval_day,
                reducer_version=REDUCER_VERSION,
            )
            .first()
        )
        if existing:
            existing.state = state_blob
            existing.updated_at = datetime.now(timezone.utc)
        else:
            session.add(
                TrackSoulSnapshotRow(
                    track_id=int(track_id),
                    as_of=eval_day,
                    reducer_version=REDUCER_VERSION,
                    state=state_blob,
                )
            )
        return True
    except SQLAlchemyError as exc:
        logger.warning("track_soul_snapshots refresh skipped: %s", exc)
        return False
    except Exception as exc:
        logger.debug("track_soul_snapshots table not ready: %s", exc)
        return False


def finalize_listen_commit_side_effects(
    session,
    commit: ListenCommitResult,
    *,
    track_id: int,
    track_title: str = "",
    rewards_flat: Optional[Mapping[str, float]] = None,
) -> dict[str, Any]:
    """Post-chain: event log + soul snapshot + economic layer events (best-effort)."""
    event_ok = persist_listen_triad_event(session, commit)
    layer_events: dict[str, Any] = {}
    if rewards_flat:
        try:
            from musicchain.economics.event_store import emit_listen_triad_layer_events

            layer_events = emit_listen_triad_layer_events(
                session,
                commit,
                rewards_flat,
            )
        except Exception as exc:
            logger.debug("economic layer listen emit skipped: %s", exc)
    snapshot_ok = refresh_track_soul_snapshot(
        session,
        track_id,
        track_title=track_title,
    )
    discovery = None
    try:
        from musicchain.core.discovery_events import consider_listen_discovery

        triad = commit.triad
        discovery = consider_listen_discovery(
            session,
            listener_id=int(triad.listener_id),
            creator_id=int(triad.creator_id),
            track_id=int(track_id),
            seconds=float(triad.seconds),
            triad_event_id=commit.event_id,
        )
    except Exception as exc:
        logger.debug("successful_discovery listen emit skipped: %s", exc)
    trust_block = None
    try:
        from musicchain.core.trust_block_emitters import emit_listening_activity

        trust_block = emit_listening_activity(
            int(commit.triad.listener_id),
            seconds=float(commit.triad.seconds),
            event_id=commit.event_id,
            track_id=int(track_id),
            commit=False,
        )
    except Exception as exc:
        logger.debug("listen trust block skipped: %s", exc)
    return {
        "triad_event_persisted": event_ok,
        "soul_snapshot_refreshed": snapshot_ok,
        "layer_events": layer_events,
        "trust_block": bool(trust_block),
        "successful_discovery": discovery,
    }
