"""
Validator slashing evidence and stake penalties for economic VM offenses.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from musicchain.adapters.economic_vm_persistence import (
    load_validator_node,
    persist_slashing_event,
    update_validator_stake,
)
from musicchain.adapters.tia_rewards import _canonical_json_dumps

logger = logging.getLogger(__name__)


class OffenseType(str, Enum):
    DOUBLE_SIGN = "DOUBLE_SIGN"
    INVALID_ROOT = "INVALID_ROOT"
    INVALID_QC = "INVALID_QC"
    FORK_COMMIT = "FORK_COMMIT"
    AUDIT_FAILURE = "AUDIT_FAILURE"


DEFAULT_PENALTIES: Dict[OffenseType, int] = {
    OffenseType.DOUBLE_SIGN: 500,
    OffenseType.INVALID_ROOT: 250,
    OffenseType.INVALID_QC: 200,
    OffenseType.FORK_COMMIT: 750,
    OffenseType.AUDIT_FAILURE: 100,
}


@dataclass
class SlashingEvidence:
    validator_id: str
    offense_type: OffenseType
    evidence_hash: str
    proof_data: Dict[str, Any]
    penalty_amount: int
    epoch_id: Optional[int] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "validator_id": self.validator_id,
            "offense_type": self.offense_type.value,
            "evidence_hash": self.evidence_hash,
            "proof_data": self.proof_data,
            "penalty_amount": self.penalty_amount,
            "epoch_id": self.epoch_id,
            "created_at": self.created_at,
        }


def compute_evidence_hash(evidence: SlashingEvidence) -> str:
    body = {
        "validator_id": evidence.validator_id,
        "offense_type": evidence.offense_type.value,
        "proof_data": evidence.proof_data,
        "epoch_id": evidence.epoch_id,
    }
    return hashlib.sha256(_canonical_json_dumps(body).encode("utf-8")).hexdigest()


def slash_validator(
    session: Any,
    evidence: SlashingEvidence,
    *,
    auto_commit: bool = True,
) -> Dict[str, Any]:
    """
    Record slashing evidence and deduct penalty from validator stake.
    Sets status to ``slashed`` when stake reaches zero.
    """
    if not evidence.evidence_hash:
        evidence.evidence_hash = compute_evidence_hash(evidence)

    node = load_validator_node(session, evidence.validator_id)
    if node is None:
        return {
            "success": False,
            "error": f"validator not found: {evidence.validator_id}",
        }

    prior_stake = int(node.get("stake", node.get("weight", 1) * 1000))
    penalty = min(int(evidence.penalty_amount), prior_stake)
    new_stake = max(0, prior_stake - penalty)
    new_status = "slashed" if new_stake <= 0 else node.get("status", "active")

    persist_slashing_event(
        session,
        {
            "validator_id": evidence.validator_id,
            "epoch_id": evidence.epoch_id,
            "offense_type": evidence.offense_type.value,
            "evidence_hash": evidence.evidence_hash,
            "proof_data": evidence.proof_data,
            "penalty_amount": penalty,
            "prior_stake": prior_stake,
            "new_stake": new_stake,
            "created_at": evidence.created_at,
        },
        auto_commit=False,
    )
    update_validator_stake(
        session,
        evidence.validator_id,
        stake=new_stake,
        status=new_status,
        auto_commit=False,
    )

    if auto_commit:
        session.commit()

    logger.warning(
        "Slashed validator %s: offense=%s penalty=%s stake %s→%s",
        evidence.validator_id,
        evidence.offense_type.value,
        penalty,
        prior_stake,
        new_stake,
    )
    return {
        "success": True,
        "validator_id": evidence.validator_id,
        "offense_type": evidence.offense_type.value,
        "penalty_amount": penalty,
        "prior_stake": prior_stake,
        "new_stake": new_stake,
        "status": new_status,
        "evidence_hash": evidence.evidence_hash,
    }


def detect_double_signatures(
    session: Any,
    snapshot_hash: str,
    epoch_id: int,
) -> List[SlashingEvidence]:
    """Find validators that signed conflicting roots for the same snapshot."""
    from sqlalchemy import text

    from musicchain.adapters.economic_vm_persistence import ensure_economic_vm_tables

    ensure_economic_vm_tables(session, auto_commit=False)
    rows = session.execute(
        text("""
            SELECT validator_id, signature_metadata
            FROM snapshot_signatures
            WHERE snapshot_hash = :snapshot_hash AND epoch_id = :epoch_id
        """),
        {"snapshot_hash": snapshot_hash, "epoch_id": epoch_id},
    ).fetchall()

    by_validator: Dict[str, set[str]] = {}
    for row in rows:
        validator_id = row[0] if not hasattr(row, "_mapping") else row._mapping["validator_id"]
        meta_raw = row[1] if not hasattr(row, "_mapping") else row._mapping["signature_metadata"]
        meta = _canonical_json_dumps(meta_raw) if isinstance(meta_raw, dict) else str(meta_raw or "")
        roots = by_validator.setdefault(validator_id, set())
        if "system_root" in str(meta_raw):
            import json

            try:
                parsed = json.loads(meta_raw) if isinstance(meta_raw, str) else meta_raw
                root = parsed.get("system_root") if isinstance(parsed, dict) else None
                if root:
                    roots.add(root)
            except (json.JSONDecodeError, TypeError):
                pass

    evidence: List[SlashingEvidence] = []
    for validator_id, roots in by_validator.items():
        if len(roots) > 1:
            proof = {
                "snapshot_hash": snapshot_hash,
                "epoch_id": epoch_id,
                "conflicting_roots": sorted(roots),
            }
            ev = SlashingEvidence(
                validator_id=validator_id,
                offense_type=OffenseType.DOUBLE_SIGN,
                evidence_hash="",
                proof_data=proof,
                penalty_amount=DEFAULT_PENALTIES[OffenseType.DOUBLE_SIGN],
                epoch_id=epoch_id,
            )
            ev.evidence_hash = compute_evidence_hash(ev)
            evidence.append(ev)
    return evidence


def slash_from_audit_failure(
    session: Any,
    audit_result: Dict[str, Any],
    *,
    auto_commit: bool = True,
) -> List[Dict[str, Any]]:
    """Derive slashing events from a failed epoch audit (invalid signatures/QC)."""
    outcomes: List[Dict[str, Any]] = []
    for epoch_result in audit_result.get("epoch_results", []):
        if epoch_result.get("success"):
            continue
        epoch_id = epoch_result.get("epoch_id")
        sig = epoch_result.get("signature_verification") or {}
        for validator_id, record in (sig.get("verification_results") or {}).items():
            if record.get("verified"):
                continue
            ev = SlashingEvidence(
                validator_id=validator_id,
                offense_type=OffenseType.INVALID_ROOT,
                evidence_hash="",
                proof_data={
                    "epoch_id": epoch_id,
                    "audit": record,
                    "reason": "signature_verification_failed",
                },
                penalty_amount=DEFAULT_PENALTIES[OffenseType.INVALID_ROOT],
                epoch_id=epoch_id,
            )
            outcomes.append(slash_validator(session, ev, auto_commit=auto_commit))

        qc = epoch_result.get("quorum_verification") or sig.get("quorum_verification") or {}
        if not qc.get("quorum_valid", True):
            for validator_id in qc.get("invalid_signers", []) or []:
                ev = SlashingEvidence(
                    validator_id=validator_id,
                    offense_type=OffenseType.INVALID_QC,
                    evidence_hash="",
                    proof_data={
                        "epoch_id": epoch_id,
                        "quorum_verification": qc,
                    },
                    penalty_amount=DEFAULT_PENALTIES[OffenseType.INVALID_QC],
                    epoch_id=epoch_id,
                )
                outcomes.append(slash_validator(session, ev, auto_commit=auto_commit))
    return outcomes
