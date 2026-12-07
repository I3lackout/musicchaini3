"""
Phase 17.2.4 — Production audit ↔ CFCM bridge.

Maps ``replay_audit_chain`` / ``cold_start_audit_replay`` failures to CFCM
classification (detection layer, ByzantineMode, violated invariants) and
enriches audit payloads for SAFE_MODE derivation and Proof Explorer UI.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from musicchain.adapters.byzantine_types import ByzantineMode, ConsensusOutcome
from musicchain.adapters.consensus_failure_matrix import (
    CONSENSUS_FAILURE_MATRIX,
    get_failure_class,
)


@dataclass
class EpochAuditClassification:
    epoch_id: int
    success: bool
    byzantine_mode: Optional[str] = None
    detection_layer: str = "audit_replay_engine"
    detection_mechanism: str = "deterministic_replay_divergence"
    expected_outcome: str = ConsensusOutcome.SAFE_MODE.value
    severity: int = 8
    invariants_violated: List[str] = field(default_factory=list)
    failure_kind: str = "unknown"
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AuditCfcmReport:
    success: bool
    epochs_audited: int
    classifications: List[EpochAuditClassification] = field(default_factory=list)
    primary_mode: Optional[str] = None
    primary_layer: str = "audit_replay_engine"
    max_severity: int = 0
    invariants_violated: List[str] = field(default_factory=list)
    cfcm_matrix_snapshot: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "epochs_audited": self.epochs_audited,
            "classifications": [c.to_dict() for c in self.classifications],
            "primary_mode": self.primary_mode,
            "primary_layer": self.primary_layer,
            "max_severity": self.max_severity,
            "invariants_violated": self.invariants_violated,
            "cfcm_matrix_snapshot": self.cfcm_matrix_snapshot,
        }


def _classify_epoch_audit(epoch_result: Dict[str, Any]) -> EpochAuditClassification:
    epoch_id = int(epoch_result.get("epoch_id", 0))
    if epoch_result.get("success"):
        return EpochAuditClassification(epoch_id=epoch_id, success=True)

    sig = epoch_result.get("signature_verification") or {}
    qc = epoch_result.get("quorum_verification") or {}
    root_match = bool(epoch_result.get("system_root_match", True))

    if sig.get("overall_verified") is False or sig.get("conflicts"):
        fc = get_failure_class(ByzantineMode.EQUIVOCATION)
        return EpochAuditClassification(
            epoch_id=epoch_id,
            success=False,
            byzantine_mode=ByzantineMode.EQUIVOCATION.value,
            detection_layer=fc.detection_layer,
            detection_mechanism=fc.detection_mechanism,
            expected_outcome=fc.expected_outcome.value,
            severity=fc.severity,
            invariants_violated=list(fc.invariants_violated),
            failure_kind="signature_conflict",
            details={"signature_verification": sig},
        )

    if qc.get("quorum_valid") is False:
        fc = get_failure_class(ByzantineMode.PARTITIONED_QUORUM)
        return EpochAuditClassification(
            epoch_id=epoch_id,
            success=False,
            byzantine_mode=ByzantineMode.PARTITIONED_QUORUM.value,
            detection_layer=fc.detection_layer,
            detection_mechanism=fc.detection_mechanism,
            expected_outcome=fc.expected_outcome.value,
            severity=fc.severity,
            invariants_violated=list(fc.invariants_violated),
            failure_kind="quorum_invalid",
            details={"quorum_verification": qc},
        )

    if not root_match:
        fc = get_failure_class(ByzantineMode.REPLAY_DESYNC)
        return EpochAuditClassification(
            epoch_id=epoch_id,
            success=False,
            byzantine_mode=ByzantineMode.REPLAY_DESYNC.value,
            detection_layer=fc.detection_layer,
            detection_mechanism=fc.detection_mechanism,
            expected_outcome=fc.expected_outcome.value,
            severity=fc.severity,
            invariants_violated=list(fc.invariants_violated),
            failure_kind="system_root_mismatch",
            details={
                "stored_system_root": epoch_result.get("stored_system_root"),
                "recomputed_system_root": epoch_result.get("recomputed_system_root"),
            },
        )

    fc = get_failure_class(ByzantineMode.REPLAY_DESYNC)
    return EpochAuditClassification(
        epoch_id=epoch_id,
        success=False,
        byzantine_mode=ByzantineMode.REPLAY_DESYNC.value,
        detection_layer=fc.detection_layer,
        detection_mechanism=fc.detection_mechanism,
        expected_outcome=fc.expected_outcome.value,
        severity=fc.severity,
        invariants_violated=list(fc.invariants_violated),
        failure_kind="audit_failure",
        details={"raw": {k: v for k, v in epoch_result.items() if k != "epoch_seal"}},
    )


def classify_fork_result(fork_result: Dict[str, Any]) -> AuditCfcmReport:
    """Classify fork detection short-circuit as CFCM equivocation."""
    fc = get_failure_class(ByzantineMode.EQUIVOCATION)
    classification = EpochAuditClassification(
        epoch_id=0,
        success=False,
        byzantine_mode=ByzantineMode.EQUIVOCATION.value,
        detection_layer=fc.detection_layer,
        detection_mechanism=fc.detection_mechanism,
        expected_outcome=fc.expected_outcome.value,
        severity=fc.severity,
        invariants_violated=list(fc.invariants_violated),
        failure_kind="fork_detected",
        details={
            "forks_detected": fork_result.get("forks_detected", 0),
            "conflicts": fork_result.get("conflicts", []),
        },
    )
    return AuditCfcmReport(
        success=False,
        epochs_audited=0,
        classifications=[classification],
        primary_mode=ByzantineMode.EQUIVOCATION.value,
        primary_layer=fc.detection_layer,
        max_severity=fc.severity,
        invariants_violated=list(fc.invariants_violated),
        cfcm_matrix_snapshot=_cfcm_snapshot(),
    )


def classify_audit_result(audit_result: Dict[str, Any]) -> AuditCfcmReport:
    """Classify full ``replay_audit_chain`` result through CFCM."""
    if audit_result.get("forks_detected", 0) > 0:
        return classify_fork_result(audit_result)

    epoch_results = audit_result.get("epoch_results") or []
    classifications = [_classify_epoch_audit(er) for er in epoch_results]

    failed = [c for c in classifications if not c.success]
    max_severity = max((c.severity for c in failed), default=0)
    primary = failed[0] if failed else None

    invariants: List[str] = []
    for c in failed:
        invariants.extend(c.invariants_violated)

    return AuditCfcmReport(
        success=bool(audit_result.get("success")),
        epochs_audited=int(audit_result.get("epochs_audited", len(epoch_results))),
        classifications=classifications,
        primary_mode=primary.byzantine_mode if primary else None,
        primary_layer=primary.detection_layer if primary else "audit_replay_engine",
        max_severity=max_severity,
        invariants_violated=sorted(set(invariants)),
        cfcm_matrix_snapshot=_cfcm_snapshot(),
    )


def enrich_audit_with_cfcm(audit_result: Dict[str, Any]) -> Dict[str, Any]:
    """Attach CFCM classification to an audit result dict (non-destructive merge)."""
    report = classify_audit_result(audit_result)
    enriched = {**audit_result, "cfcm_report": report.to_dict()}
    if not report.success and report.primary_mode:
        enriched["cfcm_primary_mode"] = report.primary_mode
        enriched["cfcm_detection_layer"] = report.primary_layer
    return enriched


def _cfcm_snapshot() -> Dict[str, Any]:
    return {
        mode.value: {
            "detection_layer": fc.detection_layer,
            "detection_mechanism": fc.detection_mechanism,
            "expected_outcome": fc.expected_outcome.value,
            "severity": fc.severity,
            "invariants_violated": list(fc.invariants_violated),
        }
        for mode, fc in CONSENSUS_FAILURE_MATRIX.items()
    }
