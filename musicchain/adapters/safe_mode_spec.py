"""
Formal SAFE_MODE specification — derived predicate over CFCM violations.

SAFE_MODE is never triggered procedurally by attack handlers in the formal
model; it is computed as a logical consequence of classification results.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from musicchain.adapters.byzantine_types import AttackEvaluation, ByzantineMode, ConsensusOutcome
from musicchain.adapters.consensus_failure_matrix import get_failure_class

# Severity at or above this threshold: classification mismatch mandates SAFE_MODE.
SAFE_MODE_SEVERITY_THRESHOLD = 8
COVERAGE_CLOSURE_THRESHOLD = 0.85


@dataclass(frozen=True)
class SafeModeTrigger:
    """One derived reason SAFE_MODE must be active."""

    attack_id: str
    mode: str
    epoch: int
    severity: int
    reason: str
    trigger_kind: str  # expected_response | classification_mismatch | undetected_critical | invariant_uncovered

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SafeModeVerdict:
    """Pass-2 derived SAFE_MODE predicate result."""

    required: bool
    triggers: List[SafeModeTrigger] = field(default_factory=list)
    threshold: int = SAFE_MODE_SEVERITY_THRESHOLD
    unexpected_divergence: bool = False
    replay_integrity_failure: bool = False
    coverage_closure_failure: bool = False
    spec_converged: bool = False
    completeness_bound: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "required": self.required,
            "triggers": [t.to_dict() for t in self.triggers],
            "threshold": self.threshold,
            "unexpected_divergence": self.unexpected_divergence,
            "replay_integrity_failure": self.replay_integrity_failure,
            "coverage_closure_failure": self.coverage_closure_failure,
            "spec_converged": self.spec_converged,
            "completeness_bound": self.completeness_bound,
        }


def derive_safe_mode_from_evaluations(
    evaluations: Sequence[AttackEvaluation],
    *,
    unexpected_divergence_epochs: Optional[List[int]] = None,
    replay_deterministic: bool = True,
    severity_threshold: int = SAFE_MODE_SEVERITY_THRESHOLD,
    enforce_replay_integrity: bool = False,
    coverage_report: Optional[Any] = None,
    spec_gaps: Optional[Any] = None,
) -> SafeModeVerdict:
    """
    Core predicate::

        SAFE_MODE = any(
            critical_attack_misclassified
            OR expected_outcome == SAFE_MODE and correctly detected
            OR undetected critical attack
            OR unexpected divergence
            OR replay integrity failure (non-sim production traces)
            OR critical invariant uncovered under coverage stress
        )
    """
    triggers: List[SafeModeTrigger] = []
    unexpected = list(unexpected_divergence_epochs or [])

    if spec_gaps is not None and coverage_report is not None:
        triggers.extend(_coverage_closure_triggers(spec_gaps, coverage_report, severity_threshold))

    for ev in evaluations:
        fc = get_failure_class(ByzantineMode(ev.mode))
        severity = fc.severity

        if fc.expected_outcome == ConsensusOutcome.SAFE_MODE and ev.correct:
            triggers.append(
                SafeModeTrigger(
                    attack_id=ev.attack_id,
                    mode=ev.mode,
                    epoch=ev.epoch,
                    severity=severity,
                    reason="CFCM mandates SAFE_MODE on correct detection",
                    trigger_kind="expected_response",
                )
            )
            continue

        if severity < severity_threshold:
            continue

        if not ev.detected:
            triggers.append(
                SafeModeTrigger(
                    attack_id=ev.attack_id,
                    mode=ev.mode,
                    epoch=ev.epoch,
                    severity=severity,
                    reason="Critical attack undetected",
                    trigger_kind="undetected_critical",
                )
            )
        elif not ev.correct:
            triggers.append(
                SafeModeTrigger(
                    attack_id=ev.attack_id,
                    mode=ev.mode,
                    epoch=ev.epoch,
                    severity=severity,
                    reason="Critical attack misclassified vs CFCM",
                    trigger_kind="classification_mismatch",
                )
            )

    replay_failure = enforce_replay_integrity and not replay_deterministic
    coverage_failure = (
        coverage_report is not None
        and float(getattr(coverage_report, "weighted_coverage", 1.0)) < COVERAGE_CLOSURE_THRESHOLD
        and any(t.trigger_kind == "invariant_uncovered" for t in triggers)
    )
    required = bool(triggers) or bool(unexpected) or replay_failure

    return SafeModeVerdict(
        required=required,
        triggers=triggers,
        threshold=severity_threshold,
        unexpected_divergence=bool(unexpected),
        replay_integrity_failure=replay_failure,
        coverage_closure_failure=coverage_failure,
    )


def _coverage_closure_triggers(
    spec_gaps: Any,
    coverage_report: Any,
    severity_threshold: int,
) -> List[SafeModeTrigger]:
    """SAFE_MODE from spec completeness failure (critical invariant uncovered)."""
    from musicchain.adapters.system_invariants import SYSTEM_INVARIANTS

    triggers: List[SafeModeTrigger] = []
    undetected = getattr(spec_gaps, "undetected_invariants", []) or []
    inv_cov = getattr(spec_gaps, "invariant_coverage", {}) or {}

    for inv_name in undetected:
        inv = SYSTEM_INVARIANTS.get(inv_name)
        if not inv or inv.severity < severity_threshold:
            continue
        rate = float(inv_cov.get(inv_name, 0.0))
        if rate >= COVERAGE_CLOSURE_THRESHOLD:
            continue
        triggers.append(
            SafeModeTrigger(
                attack_id=f"invariant:{inv_name}",
                mode="coverage_gap",
                epoch=0,
                severity=inv.severity,
                reason=f"Critical invariant '{inv_name}' below coverage closure ({rate:.2f})",
                trigger_kind="invariant_uncovered",
            )
        )
    return triggers


def derive_safe_mode_from_audit_failure(audit_result: Dict[str, Any]) -> SafeModeVerdict:
    """Production bridge: audit replay failure → CFCM-classified SAFE_MODE."""
    from musicchain.adapters.audit_cfcm_bridge import classify_audit_result

    if audit_result.get("success"):
        return SafeModeVerdict(required=False)

    report = classify_audit_result(audit_result)
    triggers: List[SafeModeTrigger] = []

    for cls in report.classifications:
        if cls.success:
            continue
        triggers.append(
            SafeModeTrigger(
                attack_id=f"audit_epoch_{cls.epoch_id}",
                mode=cls.byzantine_mode or "audit_failure",
                epoch=cls.epoch_id,
                severity=cls.severity,
                reason=(
                    f"CFCM {cls.detection_layer}/{cls.detection_mechanism}: "
                    f"{cls.failure_kind}"
                ),
                trigger_kind="classification_mismatch",
            )
        )

    if not triggers:
        triggers.append(
            SafeModeTrigger(
                attack_id="audit_replay",
                mode="audit_failure",
                epoch=int(audit_result.get("epochs_audited", 0) or 0),
                severity=10,
                reason="Audit chain verification failed",
                trigger_kind="classification_mismatch",
            )
        )

    return SafeModeVerdict(
        required=True,
        triggers=triggers,
        unexpected_divergence=report.primary_mode == ByzantineMode.EQUIVOCATION.value,
        replay_integrity_failure=True,
    )


def procedural_safe_mode_observed(trace_meta: Dict[str, Any]) -> bool:
    """Whether runtime procedurally entered SAFE_MODE (for spec vs runtime comparison)."""
    fork = trace_meta.get("fork_detection_summary") or {}
    if fork.get("forks_detected", 0) > 0 and fork.get("success") is False:
        return True
    return False


def safe_mode_spec_satisfied(
    verdict: SafeModeVerdict,
    procedural_entered: bool,
) -> bool:
    """
    Spec closure: procedural SAFE_MODE must match derived predicate.

    When derived says required, runtime must have entered SAFE_MODE.
    When derived says not required, runtime must not have entered (lenient on
    simulation where enter_safe_mode=False is used intentionally).
    """
    if verdict.required and not procedural_entered:
        return False
    return True


def evaluate_spec_convergence(
    fixed_point_report: Dict[str, Any],
    *,
    coverage_threshold: float = COVERAGE_CLOSURE_THRESHOLD,
) -> Dict[str, Any]:
    """
    Derive spec convergence from a fixed-point closure report.

    ``spec_converged`` is True when the loop halted at a fixed point AND either
    weighted coverage meets the closure threshold or the template catalog is
    provably closed (no remaining generatable attacks without invariant edits).
    """
    cb = fixed_point_report.get("completeness_bounds") or {}
    weighted = float(cb.get("weighted_coverage", 0.0))
    provably_closed = bool(cb.get("provably_closed", False))
    fixed = bool(fixed_point_report.get("fixed_point_reached", False))
    coverage_ok = weighted >= coverage_threshold

    spec_converged = fixed and (coverage_ok or provably_closed)

    return {
        "spec_converged": spec_converged,
        "fixed_point_reached": fixed,
        "fixed_point_reason": fixed_point_report.get("fixed_point_reason", ""),
        "weighted_coverage": weighted,
        "completeness_bound": float(cb.get("completeness_ratio", 0.0)),
        "remaining_generatable": int(cb.get("remaining_generatable", 0)),
        "provably_closed": provably_closed,
        "coverage_threshold": coverage_threshold,
    }


def apply_spec_convergence_to_verdict(
    verdict: SafeModeVerdict,
    convergence: Dict[str, Any],
) -> SafeModeVerdict:
    """Attach fixed-point convergence metadata to a SAFE_MODE verdict."""
    verdict.spec_converged = bool(convergence.get("spec_converged", False))
    verdict.completeness_bound = float(convergence.get("completeness_bound", 0.0))
    return verdict
