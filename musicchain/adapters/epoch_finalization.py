"""
Atomic epoch close: snapshot → proofs → chain root → system root → signatures → QC → checkpoint → seal.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import tempfile
from datetime import datetime
from typing import Any, Dict, List, Optional

from musicchain.graph.economic_graph_models import TemporalEconEdge, TemporalEconState
from musicchain.adapters.signature_sealing import (
    SignatureSealingEngine,
    compute_snapshot_root,
)
from musicchain.adapters.state_transition_proofs import StateTransitionProofEngine
from musicchain.adapters.economic_vm_persistence import (
    ensure_economic_vm_tables,
    load_epoch_seal,
    load_quorum_certificate,
    persist_epoch_seal,
)
from musicchain.adapters.incremental_transition_chain import CHAIN_ALGORITHM_INCREMENTAL
from musicchain.adapters.quorum_certificates import verify_quorum_certificate
from musicchain.adapters.simulation_mode import is_simulation_bypass
from musicchain.adapters.tia_rewards import (
    PROTOCOL_VERSION,
    _canonical_json_dumps,
    _compute_chained_snapshot_hash,
    _get_last_edge_hash,
    _get_last_snapshot_sequence,
    _get_previous_snapshot_hash,
    _load_latest_state_snapshot,
    ensure_state_snapshot_table,
    get_computed_edge_count,
    get_economic_engine,
)

logger = logging.getLogger(__name__)


def _semantic_transition_equal(
    recomputed: Dict[str, Any], stored: Dict[str, Any]
) -> bool:
    """Compare transitions ignoring volatile execution timestamps."""
    if recomputed.get("delta") != stored.get("delta"):
        return False
    if recomputed.get("engine_version") != stored.get("engine_version"):
        return False
    if recomputed.get("kernel_version") != stored.get("kernel_version"):
        return False
    return True


def _get_next_epoch_id(session: Any) -> int:
    from sqlalchemy import text

    ensure_state_snapshot_table(session)
    row = session.execute(
        text("SELECT COALESCE(MAX(epoch_id), 0) + 1 FROM economic_graph_state_snapshot")
    ).fetchone()
    return int(row[0] if row else 1)


def _get_max_edge_sequence(session: Any) -> int:
    from sqlalchemy import text

    row = session.execute(
        text("SELECT COALESCE(MAX(edge_sequence), 0) FROM economic_graph_edge_log")
    ).fetchone()
    return int(row[0] if row else 0)


def build_snapshot_payload(
    session: Any,
    state: TemporalEconState,
    epoch_id: int,
) -> Dict[str, Any]:
    """Build deterministic snapshot payload (same shape as legacy create_state_snapshot)."""
    edge_sequence = _get_max_edge_sequence(session)
    prev_snapshot_hash = _get_previous_snapshot_hash(session)
    deterministic_snapshot_data = {
        "state": state.to_dict(),
        "node_count": len(state.nodes),
        "edge_count": get_computed_edge_count(session),
        "prev_snapshot_hash": prev_snapshot_hash,
    }
    snapshot_hash = _compute_chained_snapshot_hash(
        deterministic_snapshot_data, prev_snapshot_hash
    )
    created_at = (
        f"SIM-EPOCH-{epoch_id:010d}"
        if is_simulation_bypass()
        else datetime.utcnow().isoformat()
    )
    snapshot_data = {
        **deterministic_snapshot_data,
        "created_at": created_at,
    }
    snapshot_root = compute_snapshot_root(snapshot_data)
    return {
        "epoch_id": epoch_id,
        "edge_sequence": edge_sequence,
        "snapshot_hash": snapshot_hash,
        "snapshot_root": snapshot_root,
        "snapshot_data": snapshot_data,
        "terminal_edge_hash": _get_last_edge_hash(session),
    }


def _rebuild_state_through_sequence(session: Any, up_to_sequence: int) -> TemporalEconState:
    """Replay edge log through ``up_to_sequence`` to derive pre-range state."""
    if up_to_sequence <= 0:
        return TemporalEconState()

    from sqlalchemy import text

    rows = session.execute(
        text("""
            SELECT edge_json
            FROM economic_graph_edge_log
            WHERE edge_sequence <= :end_seq
            ORDER BY edge_sequence ASC
        """),
        {"end_seq": up_to_sequence},
    ).fetchall()

    engine = get_economic_engine()
    state = TemporalEconState()
    for row in rows:
        edge_json = row[0] if not hasattr(row, "_mapping") else row._mapping["edge_json"]
        edge = TemporalEconEdge.from_dict(json.loads(edge_json))
        engine.apply_edge(state, edge)
    return state


def finalize_transition_proofs_for_range(
    session: Any,
    proof_engine: StateTransitionProofEngine,
    start_sequence: int,
    end_sequence: int,
    initial_state: TemporalEconState,
    *,
    auto_commit: bool = False,
) -> int:
    """Replay edge log segment and materialize transition proofs."""
    if end_sequence < start_sequence:
        return 0

    from sqlalchemy import text

    rows = session.execute(
        text("""
            SELECT edge_sequence, edge_json, transition_json
            FROM economic_graph_edge_log
            WHERE edge_sequence > :start_seq AND edge_sequence <= :end_seq
            ORDER BY edge_sequence ASC
        """),
        {"start_seq": start_sequence, "end_seq": end_sequence},
    ).fetchall()

    engine = get_economic_engine()
    state = copy.deepcopy(initial_state)
    created = 0

    for row in rows:
        seq = int(row[0] if not hasattr(row, "_mapping") else row._mapping["edge_sequence"])
        edge_json = row[1] if not hasattr(row, "_mapping") else row._mapping["edge_json"]
        transition_json = row[2] if not hasattr(row, "_mapping") else row._mapping["transition_json"]
        edge_data = json.loads(edge_json)
        transition_data = json.loads(transition_json)
        pre_state = copy.deepcopy(state)
        edge = TemporalEconEdge.from_dict(edge_data)
        transition = engine.apply_edge(state, edge)
        recomputed = transition.to_dict()
        if not _semantic_transition_equal(recomputed, transition_data):
            raise RuntimeError(f"Transition integrity violation at sequence {seq}")
        proof_engine.create_transition_proof(
            seq, pre_state, state, edge_data, transition_data
        )
        created += 1
    return created


def close_epoch(
    session: Any,
    state: TemporalEconState,
    epoch_id: Optional[int] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Atomically finalize an epoch: proofs, system root, signatures, QC, checkpoint, seal record.
    """
    cfg = config or {}
    if epoch_id is None:
        epoch_id = _get_next_epoch_id(session)

    def _run() -> Dict[str, Any]:
        ensure_economic_vm_tables(session, auto_commit=False)
        ensure_state_snapshot_table(session)

        existing = load_epoch_seal(session, epoch_id)
        if existing and existing.get("finalized"):
            return {"success": False, "error": f"Epoch {epoch_id} already finalized", "epoch_id": epoch_id}

        payload = build_snapshot_payload(session, state, epoch_id)
        last_snapshot_seq = _get_last_snapshot_sequence(session)
        end_sequence = payload["edge_sequence"]
        start_sequence = last_snapshot_seq + 1 if last_snapshot_seq > 0 else 1

        snapshot_pair = _load_latest_state_snapshot(session)
        if snapshot_pair and last_snapshot_seq > 0:
            proof_initial, _ = snapshot_pair
        else:
            proof_initial = _rebuild_state_through_sequence(session, last_snapshot_seq)

        checkpoint_dir = cfg.get(
            "checkpoint_dir",
            tempfile.mkdtemp(prefix=f"mc_epoch_{epoch_id}_"),
        )
        proof_engine = StateTransitionProofEngine({
            "store_delta_transitions": True,
            "include_transition_data": False,
            "merkle": {"enabled": True},
            "chain_root": {"algorithm": CHAIN_ALGORITHM_INCREMENTAL},
            "persistence": {"enabled": True, "session": session, "auto_commit": False},
            "checkpoints": {
                "enabled": True,
                "checkpoint_interval": end_sequence or 1,
                "checkpoint_dir": checkpoint_dir,
            },
        })
        proof_engine.set_db_session(session)

        if end_sequence >= start_sequence and end_sequence > 0:
            finalize_transition_proofs_for_range(
                session,
                proof_engine,
                last_snapshot_seq,
                end_sequence,
                proof_initial,
                auto_commit=False,
            )

        chain_start = start_sequence if end_sequence >= start_sequence else 1
        chain_end = end_sequence
        if chain_end > 0 and chain_start <= chain_end:
            system = proof_engine.compute_system_root_commitment(
                payload["snapshot_root"],
                epoch_id=epoch_id,
                start_sequence=chain_start,
                end_sequence=chain_end,
            )
        else:
            system = proof_engine.compute_system_root_commitment(
                payload["snapshot_root"],
                epoch_id=epoch_id,
                start_sequence=1,
                end_sequence=max(chain_end, 1),
            )

        sealer = SignatureSealingEngine(cfg.get("sealing", {"multisig": {"threshold": 2}}), session=session)
        seal_result = sealer.seal_snapshot(
            session,
            payload["snapshot_hash"],
            epoch_id,
            payload["snapshot_data"],
            system_root=system["system_root"],
            auto_commit=False,
        )
        if not seal_result.get("overall_success"):
            raise RuntimeError(f"Snapshot sealing failed: {seal_result}")

        proof_engine._maybe_create_checkpoint(end_sequence, state)
        if proof_engine.checkpoint_engine and end_sequence > 0:
            from musicchain.adapters.economic_vm_persistence import persist_economic_checkpoint
            from musicchain.adapters.snapshot_delta_store import pack_snapshot_storage

            parent_state_dict = None
            parent_sequence = _get_last_snapshot_sequence(session)
            snap_pair = _load_latest_state_snapshot(session)
            if snap_pair:
                parent_state_dict = snap_pair[0].to_dict()

            ck_kind, ck_payload, ck_compression, _ = pack_snapshot_storage(
                state,
                parent_state_dict=parent_state_dict,
                sequence_number=end_sequence,
            )
            persist_economic_checkpoint(
                session,
                {
                    "sequence_number": end_sequence,
                    "checkpoint_hash": proof_engine._compute_state_hash(state),
                    "state_hash": proof_engine._compute_state_hash(state),
                    "merkle_root": proof_engine.get_state_merkle_root(state) or "",
                    "chain_root": system["transition_chain_root"],
                    "system_root": system["system_root"],
                    "state_data_json": ck_payload,
                    "snapshot_kind": ck_kind,
                    "parent_sequence": parent_sequence if ck_kind == "delta" else None,
                    "state_compression": ck_compression,
                },
                auto_commit=False,
            )

        from sqlalchemy import text
        from musicchain.adapters.snapshot_delta_store import pack_snapshot_storage

        parent_epoch = max(epoch_id - 1, 0)
        parent_state_dict = None
        if parent_epoch > 0:
            prev_pair = _load_latest_state_snapshot(session)
            if prev_pair:
                parent_state_dict = prev_pair[0].to_dict()

        snap_kind, snap_payload, snap_compression, _ = pack_snapshot_storage(
            state,
            parent_state_dict=parent_state_dict,
            sequence_number=end_sequence,
        )
        stored_snapshot = {
            "snapshot_data": payload["snapshot_data"],
            "storage": {
                "kind": snap_kind,
                "compression": snap_compression,
                "parent_epoch_id": parent_epoch if snap_kind == "delta" else None,
                "payload": json.loads(snap_payload),
            },
        }

        session.execute(
            text("""
                INSERT INTO economic_graph_state_snapshot
                (epoch_id, snapshot_at, edge_sequence, state_json, node_count, edge_count,
                 protocol_version, snapshot_hash, snapshot_terminal_edge_hash,
                 snapshot_kind, parent_epoch_id, storage_compression)
                VALUES
                (:epoch_id, :snapshot_at, :edge_sequence, :state_json, :node_count, :edge_count,
                 :protocol_version, :snapshot_hash, :snapshot_terminal_edge_hash,
                 :snapshot_kind, :parent_epoch_id, :storage_compression)
            """),
            {
                "epoch_id": epoch_id,
                "snapshot_at": payload["snapshot_data"].get("created_at", datetime.utcnow().isoformat()),
                "edge_sequence": payload["edge_sequence"],
                "state_json": json.dumps(stored_snapshot, sort_keys=True, default=str),
                "node_count": len(state.nodes),
                "edge_count": get_computed_edge_count(session),
                "protocol_version": PROTOCOL_VERSION,
                "snapshot_hash": payload["snapshot_hash"],
                "snapshot_terminal_edge_hash": payload["terminal_edge_hash"],
                "snapshot_kind": snap_kind,
                "parent_epoch_id": parent_epoch if snap_kind == "delta" else None,
                "storage_compression": snap_compression,
            },
        )

        qc = seal_result.get("quorum_certificate", {})
        qc_hash = hashlib.sha256(_canonical_json_dumps(qc).encode("utf-8")).hexdigest()
        persist_epoch_seal(
            session,
            {
                "epoch_id": epoch_id,
                "snapshot_hash": payload["snapshot_hash"],
                "snapshot_root": payload["snapshot_root"],
                "system_root": system["system_root"],
                "transition_chain_root": system["transition_chain_root"],
                "quorum_certificate_hash": qc_hash,
                "edge_sequence": end_sequence,
                "finalized": True,
                "finalized_at": payload["snapshot_data"].get(
                    "created_at", datetime.utcnow().isoformat()
                ),
                "metadata": {
                    "proofs_finalized": len(proof_engine.transition_proofs),
                    "chain_start": chain_start,
                    "chain_end": chain_end,
                    "chain_root_algorithm": system.get(
                        "chain_root_algorithm", CHAIN_ALGORITHM_INCREMENTAL
                    ),
                },
            },
            auto_commit=False,
        )

        return {
            "success": True,
            "epoch_id": epoch_id,
            "snapshot_hash": payload["snapshot_hash"],
            "snapshot_root": payload["snapshot_root"],
            "system_root": system["system_root"],
            "transition_chain_root": system["transition_chain_root"],
            "seal_result": seal_result,
            "quorum_certificate": qc,
            "edge_sequence": end_sequence,
        }

    owned_tx = False
    try:
        owned_tx = not session.in_transaction()
        if owned_tx:
            session.begin()
        result = _run()
        if owned_tx:
            session.commit()
        return result
    except Exception as e:
        logger.exception("Epoch close failed for epoch %s: %s", epoch_id, e)
        if owned_tx:
            try:
                session.rollback()
            except Exception:
                pass
        return {"success": False, "error": str(e), "epoch_id": epoch_id}


def cold_start_audit_replay(session: Any, epoch_id: int) -> Dict[str, Any]:
    """
    Verify a finalized epoch after restart: load artifacts, rebuild roots, compare.
    """
    ensure_economic_vm_tables(session, auto_commit=False)
    seal = load_epoch_seal(session, epoch_id)
    if not seal or not seal.get("finalized"):
        return {"success": False, "error": f"Epoch {epoch_id} not finalized"}

    qc = load_quorum_certificate(session, epoch_id, seal["snapshot_hash"])
    qc_verify = verify_quorum_certificate(
        qc or {},
        expected_epoch_id=epoch_id,
        expected_snapshot_hash=seal["snapshot_hash"],
        expected_system_root=seal["system_root"],
    ) if qc else {"quorum_valid": False}

    state = _rebuild_state_through_sequence(session, int(seal["edge_sequence"]))
    snap_pair = _load_latest_state_snapshot(session)
    if snap_pair:
        state, _ = snap_pair

    from sqlalchemy import text

    snap_row = session.execute(
        text("""
            SELECT state_json
            FROM economic_graph_state_snapshot
            WHERE epoch_id = :epoch_id
            LIMIT 1
        """),
        {"epoch_id": epoch_id},
    ).fetchone()
    snapshot_data = (
        json.loads(snap_row[0])
        if snap_row
        else {"state": state.to_dict()}
    )

    proof_engine = StateTransitionProofEngine({
        "persistence": {"enabled": True, "session": session},
    })
    proof_engine.set_db_session(session)

    metadata = seal.get("metadata", {})
    chain_start = int(metadata.get("chain_start", 1))
    chain_end = int(metadata.get("chain_end", seal["edge_sequence"]))
    chain_algorithm = metadata.get("chain_root_algorithm", CHAIN_ALGORITHM_INCREMENTAL)

    from musicchain.adapters.economic_vm_persistence import load_transition_proofs_range

    for persisted in load_transition_proofs_range(session, chain_start, chain_end):
        proof = proof_engine._proof_from_persisted(persisted)
        proof_engine.transition_proofs[persisted.edge_sequence] = proof

    proof_engine.chain_root_algorithm = chain_algorithm
    recomputed = proof_engine.compute_system_root_commitment(
        seal["snapshot_root"],
        epoch_id=epoch_id,
        start_sequence=chain_start,
        end_sequence=chain_end,
    )
    root_match = recomputed["system_root"] == seal["system_root"]

    sealer = SignatureSealingEngine(session=session)
    sig_verify = sealer.verify_snapshot_signatures(
        session,
        seal["snapshot_hash"],
        epoch_id,
        snapshot_data,
        system_root=seal["system_root"],
    )

    return {
        "success": root_match and qc_verify.get("quorum_valid", False) and sig_verify.get("overall_verified", False),
        "epoch_id": epoch_id,
        "system_root_match": root_match,
        "stored_system_root": seal["system_root"],
        "recomputed_system_root": recomputed["system_root"],
        "quorum_verification": qc_verify,
        "signature_verification": sig_verify,
        "epoch_seal": seal,
    }


def replay_audit_chain(session: Any) -> Dict[str, Any]:
    """
    Verify every finalized epoch seal after restart: checkpoints, roots, proofs, QC.
    """
    from musicchain.adapters.economic_vm_persistence import load_all_finalized_epoch_seals

    ensure_economic_vm_tables(session, auto_commit=False)
    seals = load_all_finalized_epoch_seals(session)
    if not seals:
        return {
            "success": True,
            "epochs_audited": 0,
            "message": "no finalized epochs to audit",
        }

    epoch_results: List[Dict[str, Any]] = []
    all_ok = True
    for seal in seals:
        epoch_id = int(seal["epoch_id"])
        audit = cold_start_audit_replay(session, epoch_id)
        epoch_results.append({"epoch_id": epoch_id, **audit})
        if not audit.get("success"):
            all_ok = False

    return {
        "success": all_ok,
        "epochs_audited": len(epoch_results),
        "epoch_results": epoch_results,
    }
