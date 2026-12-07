"""
Phase 17.3 — Proof Explorer data service.

Read-only aggregation for epoch seals, transition proofs, audit status, and
CFCM classification. Used by HTTP API routes and Flask HTML pages.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from musicchain.adapters.audit_cfcm_bridge import classify_audit_result, enrich_audit_with_cfcm
from musicchain.adapters.epoch_finalization import cold_start_audit_replay, replay_audit_chain
from musicchain.adapters.economic_vm_persistence import (
    ensure_economic_vm_tables,
    load_all_finalized_epoch_seals,
    load_epoch_seal,
    load_latest_chain_accumulator,
    load_transition_proof,
    load_transition_proofs_range,
)
from musicchain.adapters.economic_vm_startup import (
    ensure_startup_audit,
    get_last_startup_audit,
    is_economic_vm_safe_mode,
)
from musicchain.adapters.merkle_proof_service import get_account_proof
from musicchain.adapters.state_transition_proofs import StateTransitionProofEngine


def _safe_scalar(session: Any, sql: str, default: Any = 0) -> Any:
    from sqlalchemy import text

    try:
        row = session.execute(text(sql)).fetchone()
        if not row or row[0] is None:
            return default
        return row[0]
    except Exception:
        try:
            session.rollback()
        except Exception:
            pass
        return default


def get_proof_explorer_telemetry(session: Any) -> Dict[str, Any]:
    """Return read-only telemetry counts for Proof Explorer summary cards."""
    try:
        ensure_economic_vm_tables(session, auto_commit=False)
    except Exception:
        try:
            session.rollback()
        except Exception:
            pass

    latest_acc = None
    try:
        latest_acc = load_latest_chain_accumulator(session)
    except Exception:
        try:
            session.rollback()
        except Exception:
            pass

    return {
        "epochs_finalized": int(
            _safe_scalar(session, "SELECT COUNT(*) FROM epoch_seals WHERE finalized = 1", 0)
        ),
        "transition_proofs": int(
            _safe_scalar(session, "SELECT COUNT(*) FROM state_transition_proofs", 0)
        ),
        "latest_edge_sequence": int(
            _safe_scalar(session, "SELECT COALESCE(MAX(edge_sequence), 0) FROM state_transition_proofs", 0)
        ),
        "checkpoints": int(
            _safe_scalar(session, "SELECT COUNT(*) FROM economic_checkpoints", 0)
        ),
        "active_validators": int(
            _safe_scalar(
                session,
                "SELECT COUNT(*) FROM validator_nodes WHERE active = 1 AND status = 'active'",
                0,
            )
        ),
        "quorum_certificates": int(
            _safe_scalar(session, "SELECT COUNT(*) FROM quorum_certificates", 0)
        ),
        "latest_chain_root": (latest_acc or {}).get("running_chain_root"),
        "protocol_ledger": {
            "i3_main_blocks": _safe_scalar(session, "SELECT COUNT(*) FROM i3_main_blocks", None),
            "birth_certificates": _safe_scalar(
                session, "SELECT COUNT(*) FROM itc_birth_certificates", None
            ),
            "settlement_epochs": _safe_scalar(
                session, "SELECT COUNT(*) FROM ethereum_settlement_epochs", None
            ),
        },
    }


def get_background_audit_status() -> Optional[Dict[str, Any]]:
    from musicchain.adapters.background_audit_worker import _worker

    if _worker is None:
        return None
    last = _worker.last_result
    if not last:
        return {"status": "idle", "last_result": None}
    return {
        "status": "ok" if last.get("success") else "failed",
        "last_result": last,
        "cfcm_report": last.get("cfcm_report"),
    }


def get_audit_status(session: Any) -> Dict[str, Any]:
    """Global audit + SAFE_MODE status for Proof Explorer banner."""
    last = get_last_startup_audit()
    if last is None:
        try:
            last = ensure_startup_audit(session)
        except Exception as exc:
            try:
                session.rollback()
            except Exception:
                pass
            last = {"success": False, "epochs_audited": 0, "error": str(exc)}
    bg = get_background_audit_status()
    telemetry = get_proof_explorer_telemetry(session)
    return {
        "safe_mode": is_economic_vm_safe_mode(),
        "startup_audit": last,
        "background_audit": bg,
        "cfcm_report": (last or {}).get("cfcm_report"),
        "telemetry": telemetry,
    }


def list_epochs(session: Any) -> List[Dict[str, Any]]:
    seals = load_all_finalized_epoch_seals(session)
    return [
        {
            "epoch_id": int(s["epoch_id"]),
            "system_root": s.get("system_root"),
            "snapshot_hash": s.get("snapshot_hash"),
            "snapshot_root": s.get("snapshot_root"),
            "edge_sequence": s.get("edge_sequence"),
            "finalized": s.get("finalized", True),
            "metadata": s.get("metadata", {}),
        }
        for s in seals
    ]


def get_epoch_detail(session: Any, epoch_id: int) -> Dict[str, Any]:
    seal = load_epoch_seal(session, epoch_id)
    if not seal:
        return {"success": False, "error": f"Epoch {epoch_id} not found"}

    audit = cold_start_audit_replay(session, epoch_id)
    audit_enriched = enrich_audit_with_cfcm(
        {"success": audit.get("success"), "epochs_audited": 1, "epoch_results": [audit]}
    )
    cfcm = classify_audit_result(audit_enriched)

    metadata = seal.get("metadata", {})
    chain_start = int(metadata.get("chain_start", 1))
    chain_end = int(metadata.get("chain_end", seal.get("edge_sequence", 0)))

    proof_count = 0
    for _ in load_transition_proofs_range(session, chain_start, chain_end):
        proof_count += 1

    return {
        "success": True,
        "epoch_id": epoch_id,
        "seal": seal,
        "audit": audit,
        "cfcm_classification": cfcm.classifications[0].to_dict() if cfcm.classifications else {},
        "chain_range": {"start": chain_start, "end": chain_end, "proof_count": proof_count},
    }


def get_transition_proof_detail(session: Any, edge_sequence: int) -> Dict[str, Any]:
    persisted = load_transition_proof(session, edge_sequence)
    if not persisted:
        return {"success": False, "error": f"No proof for edge sequence {edge_sequence}"}

    engine = StateTransitionProofEngine(
        {"persistence": {"enabled": True, "session": session}}
    )
    engine.set_db_session(session)
    proof = engine._proof_from_persisted(persisted)
    delta = (persisted.proof_data or {}).get("delta") or proof.transition_data.get("delta")

    verify = {
        "valid": bool(
            proof.pre_state_hash
            and proof.post_state_hash
            and proof.transition_hash
            and proof.transition_hash == persisted.transition_hash
        ),
        "stored_transition_hash": persisted.transition_hash,
        "merkle_root": persisted.merkle_root,
        "hash_integrity": proof.transition_hash == persisted.transition_hash,
    }

    return {
        "success": True,
        "edge_sequence": edge_sequence,
        "proof": {
            "pre_state_hash": proof.pre_state_hash,
            "post_state_hash": proof.post_state_hash,
            "edge_hash": proof.edge_hash,
            "transition_hash": proof.transition_hash,
            "delta": delta,
            "engine_version": (persisted.proof_data or {}).get("engine_version"),
            "kernel_version": (persisted.proof_data or {}).get("kernel_version"),
        },
        "verification": verify,
        "persisted": {
            "merkle_root": persisted.merkle_root,
            "proof_data_keys": sorted((persisted.proof_data or {}).keys()),
        },
    }


def list_transition_proofs(
    session: Any,
    *,
    start: int,
    end: int,
    limit: int = 100,
) -> Dict[str, Any]:
    proofs: List[Dict[str, Any]] = []
    for persisted in load_transition_proofs_range(session, start, end):
        proofs.append(
            {
                "edge_sequence": persisted.edge_sequence,
                "transition_hash": persisted.transition_hash,
                "pre_state_hash": persisted.pre_state_hash,
                "post_state_hash": persisted.post_state_hash,
            }
        )
        if len(proofs) >= limit:
            break
    return {
        "success": True,
        "start": start,
        "end": end,
        "count": len(proofs),
        "proofs": proofs,
    }


def list_recent_transition_proofs(
    session: Any,
    *,
    limit: int = 20,
) -> Dict[str, Any]:
    """Return most recent persisted state transition proofs in descending edge order."""
    from sqlalchemy import text

    try:
        ensure_economic_vm_tables(session, auto_commit=False)
        rows = session.execute(
            text("""
                SELECT edge_sequence, transition_hash, pre_state_hash,
                       post_state_hash, edge_hash, merkle_root, created_at
                FROM state_transition_proofs
                ORDER BY edge_sequence DESC
                LIMIT :limit
            """),
            {"limit": max(1, min(int(limit), 100))},
        ).fetchall()
    except Exception:
        try:
            session.rollback()
        except Exception:
            pass
        rows = []

    proofs: List[Dict[str, Any]] = []
    for row in rows:
        m = row._mapping if hasattr(row, "_mapping") else None
        if m:
            proofs.append(
                {
                    "edge_sequence": int(m["edge_sequence"]),
                    "transition_hash": m["transition_hash"],
                    "pre_state_hash": m["pre_state_hash"],
                    "post_state_hash": m["post_state_hash"],
                    "edge_hash": m.get("edge_hash"),
                    "merkle_root": m.get("merkle_root"),
                    "created_at": m.get("created_at"),
                }
            )
        else:
            proofs.append(
                {
                    "edge_sequence": int(row[0]),
                    "transition_hash": row[1],
                    "pre_state_hash": row[2],
                    "post_state_hash": row[3],
                    "edge_hash": row[4],
                    "merkle_root": row[5],
                    "created_at": row[6],
                }
            )

    return {"success": True, "count": len(proofs), "proofs": proofs}


def run_full_audit(session: Any) -> Dict[str, Any]:
    result = replay_audit_chain(session)
    return enrich_audit_with_cfcm(result)


def get_account_proof_payload(session: Any, account_id: str) -> Dict[str, Any]:
    try:
        return get_account_proof(session, account_id)
    except Exception as exc:
        try:
            session.rollback()
        except Exception:
            pass
        return {
            "success": False,
            "error": f"account not found: {account_id}",
            "account": account_id,
            "detail": str(exc),
        }


def get_cfcm_matrix_snapshot() -> Dict[str, Any]:
    from musicchain.adapters.audit_cfcm_bridge import _cfcm_snapshot

    return _cfcm_snapshot()
