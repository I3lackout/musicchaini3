"""
Pass-2 Byzantine trace evaluator — decoupled from simulation execution.

Pass 1 records raw ``DetectionSignal`` observations only.
Pass 2 is the sole semantic authority: layer attribution, outcomes, CFCM scoring,
and derived SAFE_MODE predicate.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from musicchain.adapters.byzantine_types import (
    AttackEvaluation,
    ByzantineMode,
    ConsensusOutcome,
    DetectionEvent,
    DetectionSignal,
    ExecutionTrace,
)
from musicchain.adapters.consensus_failure_matrix import get_attack_contract, get_failure_class
from musicchain.adapters.economic_vm_cluster_simulator import EconomicVMClusterSimulator
from musicchain.adapters.fork_detector import detect_validator_forks
from musicchain.adapters.safe_mode_spec import (
    derive_safe_mode_from_evaluations,
    procedural_safe_mode_observed,
    safe_mode_spec_satisfied,
)

logger = logging.getLogger(__name__)

# Pass-2 signal → layer reconstruction rules (lazy attribution contract).
SIGNAL_LAYER_RULES: Dict[str, Tuple[str, str, ConsensusOutcome]] = {
    "FORK_SIGNATURE_CONFLICT": (
        "fork_detector",
        "system_root_multi_signature_scan",
        ConsensusOutcome.SAFE_MODE,
    ),
    "MERKLE_ROOT_SET_DIVERGENCE": (
        "merkle_verifier",
        "root_hash_drift_across_nodes",
        ConsensusOutcome.SOFT_REJECT,
    ),
    "CORRUPT_ROOT_OBSERVED": (
        "economic_invariant_checker",
        "supply_conservation_validation",
        ConsensusOutcome.SLASH,
    ),
    "SYSTEM_ROOT_DIVERGENCE": (
        "consensus_finality_layer",
        "epoch_finality_conflict_detection",
        ConsensusOutcome.RECONCILE,
    ),
    "DELAY_SCHEDULED": (
        "snapshot_reconciler",
        "epoch_snapshot_gap_detection",
        ConsensusOutcome.RECONCILE,
    ),
    "REPLAY_DESYNC_SKIP": (
        "audit_replay_engine",
        "deterministic_replay_divergence",
        ConsensusOutcome.SAFE_MODE,
    ),
    "TIMESTAMP_SPOOF_SCHEDULED": (
        "audit_replay_engine",
        "temporal_chain_regression_check",
        ConsensusOutcome.SLASH,
    ),
    "PARTITION_SKIP": (
        "consensus_finality_layer",
        "epoch_finality_conflict_detection",
        ConsensusOutcome.RECONCILE,
    ),
    "FORK_DETECTED": (
        "fork_detector",
        "system_root_multi_signature_scan",
        ConsensusOutcome.SAFE_MODE,
    ),
}

MODE_SIGNAL_HINTS: Dict[ByzantineMode, Set[str]] = {
    ByzantineMode.EQUIVOCATION: {"FORK_SIGNATURE_CONFLICT", "FORK_DETECTED"},
    ByzantineMode.CORRUPTED_DELTA: {"CORRUPT_ROOT_OBSERVED", "SYSTEM_ROOT_DIVERGENCE"},
    ByzantineMode.PARTITIONED_QUORUM: {"PARTITION_SKIP", "SYSTEM_ROOT_DIVERGENCE"},
    ByzantineMode.MERKLE_STALE_PROPAGATION: {"MERKLE_ROOT_SET_DIVERGENCE"},
    ByzantineMode.TIMESTAMP_SPOOF: {"TIMESTAMP_SPOOF_SCHEDULED", "SYSTEM_ROOT_DIVERGENCE"},
    ByzantineMode.REPLAY_DESYNC: {"REPLAY_DESYNC_SKIP", "SYSTEM_ROOT_DIVERGENCE"},
    ByzantineMode.DELAYED_SNAPSHOT: {"DELAY_SCHEDULED", "SYSTEM_ROOT_DIVERGENCE"},
}


@dataclass
class StressMetrics:
    time_to_fork_detection_epochs: List[int] = field(default_factory=list)
    time_to_slash_epochs: List[int] = field(default_factory=list)
    false_positive_slashes: int = 0
    consensus_divergence_depth: int = 0
    max_state_root_distance: int = 0
    mean_epochs_to_detection: Optional[float] = None
    worst_case_epochs_to_detection: Optional[int] = None
    forks_injected: int = 0
    forks_detected: int = 0
    slashing_events: int = 0
    consensus_failure_rate: float = 0.0
    replay_deterministic: bool = False
    detection_latency_curve: Dict[str, int] = field(default_factory=dict)
    detection_completeness: float = 0.0
    correctness_score: float = 0.0
    layer_coverage: Dict[str, float] = field(default_factory=dict)
    attack_evaluations: List[Dict[str, Any]] = field(default_factory=list)
    non_injected_divergence_valid: bool = True
    unexpected_divergence_epochs: List[int] = field(default_factory=list)
    safe_mode_required: bool = False
    safe_mode_triggers: List[Dict[str, Any]] = field(default_factory=list)
    safe_mode_spec_satisfied: bool = True
    attributed_detection_events: List[Dict[str, Any]] = field(default_factory=list)
    coverage_score: Optional[float] = None
    weighted_coverage: Optional[float] = None
    spec_gaps: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_trace(cls, trace: ExecutionTrace) -> "StressMetrics":
        return ByzantineTraceEvaluator.evaluate(trace)


class ByzantineTraceRecorder:
    """Pass-1 trace collector — raw signals and state snapshots only."""

    def __init__(self, scenario: str, seed: int):
        self.scenario = scenario
        self.seed = seed
        self.attack_events: List[Dict[str, Any]] = []
        self.detection_signals: List[Dict[str, Any]] = []
        self.epoch_roots: List[Dict[str, Any]] = []
        self.state_diff_log: List[Dict[str, Any]] = []
        self._signal_seq = 0

    def record_attack(self, entry: Dict[str, Any]) -> None:
        mode = ByzantineMode(entry["mode"])
        contract = get_attack_contract(mode)
        entry = {
            **entry,
            "expected_effect": entry.get("expected_effect") or contract.failure_class.detection_layer,
            "expected_layer": contract.failure_class.detection_layer,
            "expected_outcome": contract.expected_outcome.value,
            "invariants_violated": list(contract.invariants_violated),
        }
        self.attack_events.append(entry)

    def record_epoch_snapshot(
        self,
        sim: EconomicVMClusterSimulator,
        epoch_id: int,
    ) -> None:
        div = sim.detect_divergence()
        eid_str = str(epoch_id)
        roots = div.roots_by_epoch.get(eid_str, {})
        merkle = div.merkle_by_epoch.get(eid_str, {})

        self.epoch_roots.append(
            {
                "epoch": epoch_id,
                "roots_by_node": roots,
                "merkle_by_node": merkle,
            }
        )
        if epoch_id in div.divergent_epochs:
            self.state_diff_log.append(
                {
                    "epoch": epoch_id,
                    "divergent_epochs": div.divergent_epochs,
                    "consensus_failure_rate": div.consensus_failure_rate,
                }
            )

        self._emit_raw_signals(sim, epoch_id, roots, merkle)

    def _emit_raw_signals(
        self,
        sim: EconomicVMClusterSimulator,
        epoch_id: int,
        roots: Dict[str, str],
        merkle: Dict[str, str],
    ) -> None:
        """Collect observations without semantic attribution."""

        db = sim.nodes[0].session()
        try:
            forks = detect_validator_forks(db)
        finally:
            db.close()
        if forks:
            self._append_signal(
                epoch_id,
                "FORK_SIGNATURE_CONFLICT",
                payload={"fork_count": len(forks)},
            )

        root_vals = list(roots.values())
        if len({v for v in root_vals if v}) > 1:
            self._append_signal(
                epoch_id,
                "SYSTEM_ROOT_DIVERGENCE",
                payload={"roots_by_node": roots},
            )
        if any(str(v or "").startswith("corrupt_") for v in root_vals):
            self._append_signal(
                epoch_id,
                "CORRUPT_ROOT_OBSERVED",
                payload={"roots_by_node": roots},
            )

        merkle_vals = [v for v in merkle.values() if v]
        if len(set(merkle_vals)) > 1:
            self._append_signal(
                epoch_id,
                "MERKLE_ROOT_SET_DIVERGENCE",
                payload={"merkle_by_node": merkle},
            )

        for sim_ev in sim.event_log:
            if sim_ev.epoch_id != epoch_id:
                continue
            if sim_ev.event_type in SIGNAL_LAYER_RULES:
                self._append_signal(
                    epoch_id,
                    sim_ev.event_type,
                    node_id=sim_ev.node_id,
                    payload=sim_ev.payload,
                )
            elif sim_ev.event_type == "FORK_DETECTED":
                self._append_signal(
                    epoch_id,
                    "FORK_DETECTED",
                    node_id=sim_ev.node_id,
                    payload=sim_ev.payload,
                )

    def _append_signal(
        self,
        epoch_id: int,
        signal_type: str,
        *,
        node_id: Optional[int] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> DetectionSignal:
        self._signal_seq += 1
        sig = DetectionSignal(
            signal_id=f"sig-{self._signal_seq:06d}",
            epoch=epoch_id,
            signal_type=signal_type,
            node_id=node_id,
            payload=payload or {},
        )
        self.detection_signals.append(sig.to_dict())
        return sig

    def build_trace(
        self,
        sim: EconomicVMClusterSimulator,
        replay: Dict[str, Any],
        fork_detection: Dict[str, Any],
    ) -> ExecutionTrace:
        div = sim.detect_divergence()
        from musicchain.adapters.simulation_mode import is_simulation_bypass

        return ExecutionTrace(
            scenario=self.scenario,
            seed=self.seed,
            attack_events=list(self.attack_events),
            detection_signals=list(self.detection_signals),
            detection_events=[],
            epoch_roots=list(self.epoch_roots),
            state_diff_log=list(self.state_diff_log),
            replay_result=replay,
            sim_event_log=[ev.to_dict() for ev in sim.event_log],
            fork_detection_summary={**fork_detection, "simulation_bypass": is_simulation_bypass()},
            divergence_summary=div.to_dict(),
        )


class ByzantineTraceEvaluator:
    """Pass-2 evaluator: trace + CFCM → correctness + SAFE_MODE verdict."""

    @classmethod
    def evaluate(cls, trace: ExecutionTrace) -> StressMetrics:
        signals = cls._load_signals(trace)
        attributed = cls._attribute_detections(trace, signals)
        evaluations = cls._evaluate_attacks(trace, attributed)

        forks_injected = sum(
            1 for a in trace.attack_events if a.get("mode") == ByzantineMode.EQUIVOCATION.value
        )
        forks_detected = int(trace.fork_detection_summary.get("forks_detected", 0) or 0)
        false_positives = max(0, forks_detected - forks_injected)

        detected_count = sum(1 for e in evaluations if e.detected)
        injected_count = len([a for a in trace.attack_events if not a.get("result", {}).get("cleared")])
        completeness = detected_count / injected_count if injected_count else 1.0
        correct_count = sum(1 for e in evaluations if e.correct)
        correctness = correct_count / len(evaluations) if evaluations else 1.0

        layer_hits: Dict[str, int] = defaultdict(int)
        layer_expected: Dict[str, int] = defaultdict(int)
        for ev in evaluations:
            fc = get_failure_class(ByzantineMode(ev.mode))
            layer_expected[fc.detection_layer] += 1
            if ev.layer_match:
                layer_hits[fc.detection_layer] += 1
        layer_coverage = {
            layer: layer_hits[layer] / layer_expected[layer]
            for layer in layer_expected
        }

        latency_curve = cls._latency_curve(attributed, evaluations)
        latencies = [v for v in latency_curve.values() if v >= 0]
        unexpected = cls._unexpected_divergence_epochs(trace)

        safe_verdict = derive_safe_mode_from_evaluations(
            evaluations,
            unexpected_divergence_epochs=unexpected,
            replay_deterministic=bool(trace.replay_result.get("honest_epochs_match", True)),
        )
        procedural = procedural_safe_mode_observed(
            {
                "fork_detection_summary": trace.fork_detection_summary,
            }
        )
        sim_bypass = bool(trace.fork_detection_summary.get("simulation_bypass"))
        spec_ok = (
            True
            if sim_bypass
            else safe_mode_spec_satisfied(safe_verdict, procedural)
        )

        return StressMetrics(
            time_to_fork_detection_epochs=latencies,
            time_to_slash_epochs=latencies if forks_detected else [],
            false_positive_slashes=false_positives,
            consensus_divergence_depth=cls._divergence_depth(trace.divergence_summary),
            max_state_root_distance=len(trace.divergence_summary.get("divergent_epochs", [])),
            mean_epochs_to_detection=(sum(latencies) / len(latencies) if latencies else None),
            worst_case_epochs_to_detection=max(latencies) if latencies else None,
            forks_injected=forks_injected,
            forks_detected=forks_detected,
            slashing_events=int(trace.fork_detection_summary.get("slashing_events", 0) or 0),
            consensus_failure_rate=float(trace.divergence_summary.get("consensus_failure_rate", 0) or 0),
            replay_deterministic=bool(trace.replay_result.get("honest_epochs_match")),
            detection_latency_curve=latency_curve,
            detection_completeness=completeness,
            correctness_score=correctness,
            layer_coverage=layer_coverage,
            attack_evaluations=[e.to_dict() for e in evaluations],
            non_injected_divergence_valid=len(unexpected) == 0,
            unexpected_divergence_epochs=unexpected,
            safe_mode_required=safe_verdict.required,
            safe_mode_triggers=[t.to_dict() for t in safe_verdict.triggers],
            safe_mode_spec_satisfied=spec_ok,
            attributed_detection_events=[e.to_dict() for e in attributed],
        )

    @classmethod
    def evaluate_dir(cls, trace_dir: str) -> StressMetrics:
        trace = ExecutionTrace.load(trace_dir)
        metrics = cls.evaluate(trace)
        trace.detection_events = metrics.attributed_detection_events
        trace.write(trace_dir)
        return metrics

    @staticmethod
    def _load_signals(trace: ExecutionTrace) -> List[DetectionSignal]:
        raw = trace.detection_signals or trace.detection_events
        return [
            DetectionSignal(
                signal_id=s.get("signal_id", f"legacy-{i}"),
                epoch=int(s["epoch"]),
                signal_type=s.get("signal_type", s.get("detection_layer", "UNKNOWN")),
                node_id=s.get("node_id"),
                payload=s.get("payload", s.get("details", {})),
            )
            for i, s in enumerate(raw)
        ]

    @classmethod
    def _attribute_detections(
        cls,
        trace: ExecutionTrace,
        signals: List[DetectionSignal],
    ) -> List[DetectionEvent]:
        """Pass-2 sole semantic authority: map raw signals → attributed detections."""
        attributed: List[DetectionEvent] = []

        for sig in signals:
            rule = SIGNAL_LAYER_RULES.get(sig.signal_type)
            if not rule:
                continue
            layer, mechanism, outcome = rule
            attributed.append(
                DetectionEvent(
                    epoch=sig.epoch,
                    detection_layer=layer,
                    detection_mechanism=mechanism,
                    outcome=outcome.value,
                    signal_ids=[sig.signal_id],
                    details={"signal_type": sig.signal_type, **sig.payload},
                )
            )

        for entry in trace.attack_events:
            if entry.get("result", {}).get("cleared"):
                continue
            mode = ByzantineMode(entry["mode"])
            attack_id = entry.get("attack_id", "")
            epoch = int(entry["epoch"])
            hints = MODE_SIGNAL_HINTS.get(mode, set())

            for det in attributed:
                if det.attack_id:
                    continue
                sig_type = det.details.get("signal_type", "")
                if sig_type not in hints:
                    continue
                if det.epoch < epoch:
                    continue
                det.attack_id = attack_id
                det.mode = mode.value

        return attributed

    @classmethod
    def _evaluate_attacks(
        cls,
        trace: ExecutionTrace,
        attributed: List[DetectionEvent],
    ) -> List[AttackEvaluation]:
        by_attack: Dict[str, DetectionEvent] = {}
        by_mode_epoch: Dict[tuple, DetectionEvent] = {}
        for det in attributed:
            if det.attack_id:
                by_attack[det.attack_id] = det
            if det.mode:
                by_mode_epoch[(det.mode, det.epoch)] = det

        results: List[AttackEvaluation] = []
        for entry in trace.attack_events:
            if entry.get("result", {}).get("cleared"):
                continue
            mode = ByzantineMode(entry["mode"])
            fc = get_failure_class(mode)
            attack_id = entry.get("attack_id", "")
            epoch = int(entry["epoch"])

            actual = by_attack.get(attack_id)
            if actual is None:
                for probe_epoch in range(epoch, epoch + 25):
                    actual = by_mode_epoch.get((mode.value, probe_epoch))
                    if actual:
                        break

            actual_layer = actual.detection_layer if actual else None
            actual_outcome = actual.outcome if actual else ConsensusOutcome.NONE.value
            detected = actual is not None
            layer_match = actual_layer == fc.detection_layer if detected else False
            outcome_match = cls._outcome_compatible(fc.expected_outcome, actual_outcome, detected)

            results.append(
                AttackEvaluation(
                    attack_id=attack_id,
                    mode=mode.value,
                    epoch=epoch,
                    expected_layer=fc.detection_layer,
                    actual_layer=actual_layer,
                    expected_outcome=fc.expected_outcome.value,
                    actual_outcome=actual_outcome,
                    detected=detected,
                    layer_match=layer_match,
                    outcome_match=outcome_match,
                    correct=detected and layer_match and outcome_match,
                    invariants_violated=list(fc.invariants_violated),
                )
            )
        return results

    @staticmethod
    def _outcome_compatible(
        expected: ConsensusOutcome,
        actual: str,
        detected: bool,
    ) -> bool:
        if not detected:
            return expected == ConsensusOutcome.NONE
        if actual == expected.value:
            return True
        reconcile_family = {ConsensusOutcome.RECONCILE.value, ConsensusOutcome.SOFT_REJECT.value}
        if expected == ConsensusOutcome.RECONCILE and actual in reconcile_family:
            return True
        if expected == ConsensusOutcome.SOFT_REJECT and actual in reconcile_family:
            return True
        if expected == ConsensusOutcome.SLASH and actual in {
            ConsensusOutcome.SLASH.value,
            ConsensusOutcome.SAFE_MODE.value,
        }:
            return True
        return False

    @staticmethod
    def _latency_curve(
        attributed: List[DetectionEvent],
        evaluations: List[AttackEvaluation],
    ) -> Dict[str, int]:
        curve: Dict[str, int] = {}
        for ev in evaluations:
            latency = -1
            for det in attributed:
                if det.attack_id == ev.attack_id or det.mode == ev.mode:
                    if det.epoch >= ev.epoch:
                        latency = det.epoch - ev.epoch
                        break
            curve[ev.attack_id] = latency
        return curve

    @staticmethod
    def _divergence_depth(div_summary: Dict[str, Any]) -> int:
        epochs = sorted(div_summary.get("divergent_epochs", []))
        if not epochs:
            return 0
        best = cur = 1
        for i in range(1, len(epochs)):
            if epochs[i] == epochs[i - 1] + 1:
                cur += 1
                best = max(best, cur)
            else:
                cur = 1
        return best

    @staticmethod
    def _unexpected_divergence_epochs(trace: ExecutionTrace) -> List[int]:
        injected_epochs: Set[int] = set()
        for entry in trace.attack_events:
            if entry.get("result", {}).get("cleared"):
                continue
            injected_epochs.add(int(entry["epoch"]))
            for diff in trace.state_diff_log:
                if int(diff["epoch"]) >= int(entry["epoch"]):
                    injected_epochs.add(int(diff["epoch"]))

        divergent = set(trace.divergence_summary.get("divergent_epochs", []))
        return sorted(e for e in divergent if e not in injected_epochs)
