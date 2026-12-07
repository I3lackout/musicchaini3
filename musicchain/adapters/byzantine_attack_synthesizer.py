"""
Phase 17.2.2 — CFCM generative spec: gap analysis, coverage scoring, attack synthesis.

Closes the spec reflexivity loop::

    invariants → gaps → synthesize attacks → execute → evaluate → update gaps
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from musicchain.adapters.byzantine_types import ByzantineMode
from musicchain.adapters.consensus_failure_matrix import CONSENSUS_FAILURE_MATRIX
from musicchain.adapters.system_invariants import SYSTEM_INVARIANTS, SystemInvariant

logger = logging.getLogger(__name__)

COVERAGE_WEAK_THRESHOLD = 0.85
LAYER_WEAK_THRESHOLD = 0.80


@dataclass
class SpecGapReport:
    undetected_invariants: List[str] = field(default_factory=list)
    weak_layers: List[str] = field(default_factory=list)
    under_constrained_modes: List[str] = field(default_factory=list)
    invariant_coverage: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CoverageReport:
    covered_invariants: int = 0
    total_invariants: int = 0
    coverage_score: float = 0.0
    weighted_coverage: float = 0.0
    per_invariant: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AttackTemplate:
    base_mode: ByzantineMode
    mutation: Dict[str, Any]
    target_invariant: str
    violation_signature: str

    def scenario_seed(self) -> int:
        digest = hashlib.sha256(
            json.dumps(
                {
                    "mode": self.base_mode.value,
                    "mutation": self.mutation,
                    "invariant": self.target_invariant,
                },
                sort_keys=True,
            ).encode()
        ).hexdigest()
        return int(digest[:8], 16) % 1_000_000


def compute_coverage(metrics_list: Sequence[Any]) -> CoverageReport:
    """
    Weighted invariant coverage across one or more scenario metrics.

    weighted_coverage =
        Σ(severity × detected_cases) / Σ(severity × total_cases)
    """
    inv_stats: Dict[str, Dict[str, float]] = {
        name: {"total": 0.0, "detected": 0.0, "correct": 0.0}
        for name in SYSTEM_INVARIANTS
    }

    for metrics in metrics_list:
        evaluations = getattr(metrics, "attack_evaluations", []) or []
        for raw in evaluations:
            mode = ByzantineMode(raw["mode"])
            fc = CONSENSUS_FAILURE_MATRIX[mode]
            for inv_name in fc.invariants_violated:
                if inv_name not in inv_stats:
                    inv_stats[inv_name] = {"total": 0.0, "detected": 0.0, "correct": 0.0}
                inv_stats[inv_name]["total"] += 1.0
                if raw.get("detected"):
                    inv_stats[inv_name]["detected"] += 1.0
                if raw.get("correct"):
                    inv_stats[inv_name]["correct"] += 1.0

    per_invariant: Dict[str, Dict[str, Any]] = {}
    weighted_num = 0.0
    weighted_den = 0.0
    covered = 0

    for name, inv in SYSTEM_INVARIANTS.items():
        stats = inv_stats.get(name, {"total": 0.0, "detected": 0.0, "correct": 0.0})
        total = stats["total"]
        detected = stats["detected"]
        correct = stats["correct"]

        if total == 0:
            rate = 0.0
        else:
            rate = correct / total if correct else detected / total

        per_invariant[name] = {
            "severity": inv.severity,
            "domain": inv.domain,
            "cases": int(total),
            "detected": int(detected),
            "correct": int(correct),
            "rate": rate,
        }

        weighted_den += inv.severity * max(total, 1.0)
        weighted_num += inv.severity * (correct if total else 0.0)
        if total > 0 and rate >= COVERAGE_WEAK_THRESHOLD:
            covered += 1

    total_inv = len(SYSTEM_INVARIANTS)
    return CoverageReport(
        covered_invariants=covered,
        total_invariants=total_inv,
        coverage_score=covered / total_inv if total_inv else 1.0,
        weighted_coverage=weighted_num / weighted_den if weighted_den else 0.0,
        per_invariant=per_invariant,
    )


def compute_spec_gaps(
    metrics_list: Sequence[Any],
    coverage: Optional[CoverageReport] = None,
) -> SpecGapReport:
    """Identify specification weaknesses from evaluator metrics."""
    coverage = coverage or compute_coverage(metrics_list)

    undetected: List[str] = []
    for name, info in coverage.per_invariant.items():
        if info["cases"] > 0 and info["correct"] < info["cases"]:
            undetected.append(name)
        elif info["cases"] == 0:
            undetected.append(name)

    layer_scores: Dict[str, List[float]] = {}
    for metrics in metrics_list:
        for layer, score in (getattr(metrics, "layer_coverage", {}) or {}).items():
            layer_scores.setdefault(layer, []).append(float(score))

    weak_layers = sorted(
        layer
        for layer, scores in layer_scores.items()
        if scores and (sum(scores) / len(scores)) < LAYER_WEAK_THRESHOLD
    )

    under_constrained: List[str] = []
    for metrics in metrics_list:
        for raw in getattr(metrics, "attack_evaluations", []) or []:
            if not raw.get("correct"):
                under_constrained.append(raw["mode"])

    inv_cov = {
        name: float(info.get("rate", 0.0))
        for name, info in coverage.per_invariant.items()
    }

    return SpecGapReport(
        undetected_invariants=sorted(set(undetected)),
        weak_layers=weak_layers,
        under_constrained_modes=sorted(set(under_constrained)),
        invariant_coverage=inv_cov,
    )


class ByzantineAttackSynthesizer:
    """
    Generates adversarial scenarios from CFCM gaps (spec reflexivity engine).
    """

    def __init__(
        self,
        cfcm_matrix: Optional[Dict[ByzantineMode, Any]] = None,
        *,
        synthesis_round: int = 0,
    ):
        self.cfcm = cfcm_matrix or CONSENSUS_FAILURE_MATRIX
        self.synthesis_round = synthesis_round

    def generate_missing_attacks(
        self,
        gaps: SpecGapReport,
        *,
        max_scenarios: int = 8,
    ) -> List[Any]:
        """Synthesize ``ByzantineScenario`` instances targeting spec gaps."""
        from musicchain.adapters.byzantine_stress_harness import AttackStep, ByzantineScenario

        templates = self._templates_for_gaps(gaps)
        scenarios: List[ByzantineScenario] = []

        for idx, tmpl in enumerate(templates[:max_scenarios]):
            steps = self._instantiate_template(tmpl, idx)
            scenarios.append(
                ByzantineScenario(
                    name=f"auto_{tmpl.target_invariant}_{self.synthesis_round}_{idx:02d}",
                    seed=tmpl.scenario_seed() + self.synthesis_round * 1000,
                    total_epochs=max(10, 8 + self.synthesis_round * 2),
                    steps=steps,
                    expect_divergence=True,
                )
            )
        return scenarios

    def _templates_for_gaps(self, gaps: SpecGapReport) -> List[AttackTemplate]:
        templates: List[AttackTemplate] = []

        for inv_name in gaps.undetected_invariants:
            inv = SYSTEM_INVARIANTS.get(inv_name)
            if not inv:
                continue
            for mode in inv.primary_modes:
                templates.extend(self._mutation_templates(inv, mode, gaps))

        for mode_str in gaps.under_constrained_modes:
            try:
                mode = ByzantineMode(mode_str)
            except ValueError:
                continue
            for inv in SYSTEM_INVARIANTS.values():
                if mode in inv.primary_modes:
                    templates.extend(self._mutation_templates(inv, mode, gaps))

        for layer in gaps.weak_layers:
            templates.extend(self._layer_hardening_templates(layer))

        seen: set[tuple] = set()
        unique: List[AttackTemplate] = []
        for t in templates:
            key = (t.base_mode, t.target_invariant, json.dumps(t.mutation, sort_keys=True))
            if key not in seen:
                seen.add(key)
                unique.append(t)
        return unique

    def _mutation_templates(
        self,
        inv: SystemInvariant,
        mode: ByzantineMode,
        gaps: SpecGapReport,
    ) -> List[AttackTemplate]:
        rate = gaps.invariant_coverage.get(inv.name, 0.0)
        intensity = 0.5 + (1.0 - rate) * 0.5

        if mode == ByzantineMode.MERKLE_STALE_PROPAGATION:
            return [
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="stale_merkle_propagation",
                    mutation={
                        "delay_pattern": "non_uniform",
                        "lag_epochs": 2 + self.synthesis_round,
                        "node_subset": "partial_overlap",
                        "severity_scaling": intensity,
                    },
                ),
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="merkle_root_drift",
                    mutation={
                        "delay_pattern": "adaptive",
                        "lag_epochs": 1,
                        "node_subset": [0, 1],
                        "severity_scaling": intensity,
                    },
                ),
            ]

        if mode == ByzantineMode.CORRUPTED_DELTA:
            factor = 1.05 + intensity * 0.08
            return [
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="supply_inflation",
                    mutation={
                        "inflation_factor": round(factor, 3),
                        "node_id": 2,
                        "severity_scaling": intensity,
                    },
                ),
            ]

        if mode == ByzantineMode.PARTITIONED_QUORUM:
            return [
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="partition_divergence",
                    mutation={
                        "group_a": [0],
                        "group_b": [1, 2],
                        "clear_epoch": 8 + self.synthesis_round,
                    },
                ),
            ]

        if mode == ByzantineMode.EQUIVOCATION:
            return [
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="equivocation_burst",
                    mutation={
                        "epochs": [3 + self.synthesis_round, 5 + self.synthesis_round],
                        "validator_id": "validator_001",
                    },
                ),
            ]

        if mode == ByzantineMode.REPLAY_DESYNC:
            return [
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="replay_divergence",
                    mutation={
                        "node_id": 2,
                        "skip_until_epoch": 6 + self.synthesis_round,
                    },
                ),
            ]

        if mode == ByzantineMode.TIMESTAMP_SPOOF:
            return [
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="timestamp_regression",
                    mutation={"node_id": 2, "epoch": 4 + self.synthesis_round},
                ),
            ]

        if mode == ByzantineMode.DELAYED_SNAPSHOT:
            return [
                AttackTemplate(
                    base_mode=mode,
                    target_invariant=inv.name,
                    violation_signature="delayed_replication",
                    mutation={
                        "node_id": 1,
                        "delay_intensity": intensity,
                        "epochs": [2, 6],
                    },
                ),
            ]

        return [
            AttackTemplate(
                base_mode=mode,
                target_invariant=inv.name,
                violation_signature=inv.violation_signatures[0],
                mutation={"severity_scaling": intensity},
            )
        ]

    def _layer_hardening_templates(self, layer: str) -> List[AttackTemplate]:
        layer_mode_map = {
            "merkle_verifier": ByzantineMode.MERKLE_STALE_PROPAGATION,
            "economic_invariant_checker": ByzantineMode.CORRUPTED_DELTA,
            "fork_detector": ByzantineMode.EQUIVOCATION,
            "audit_replay_engine": ByzantineMode.REPLAY_DESYNC,
            "snapshot_reconciler": ByzantineMode.DELAYED_SNAPSHOT,
            "consensus_finality_layer": ByzantineMode.PARTITIONED_QUORUM,
        }
        mode = layer_mode_map.get(layer)
        if not mode:
            return []
        inv = SYSTEM_INVARIANTS.get(next(iter(CONSENSUS_FAILURE_MATRIX[mode].invariants_violated), ""))
        if not inv:
            return []
        return self._mutation_templates(
            inv,
            mode,
            SpecGapReport(weak_layers=[layer], invariant_coverage={inv.name: 0.5}),
        )

    def _instantiate_template(self, tmpl: AttackTemplate, idx: int) -> List[Any]:
        from musicchain.adapters.byzantine_stress_harness import AttackStep

        m = tmpl.mutation
        mode = tmpl.base_mode
        steps: List[AttackStep] = []

        if mode == ByzantineMode.MERKLE_STALE_PROPAGATION:
            epoch = 5 + idx + self.synthesis_round
            node = 0 if m.get("node_subset") == "partial_overlap" else (m.get("node_subset", [2])[0] if isinstance(m.get("node_subset"), list) else 2)
            steps.append(
                AttackStep(
                    epoch,
                    mode,
                    target_node_id=node,
                    phase="post",
                    intensity=float(m.get("severity_scaling", 1.0)),
                    params={"lag_epochs": int(m.get("lag_epochs", 2))},
                )
            )

        elif mode == ByzantineMode.CORRUPTED_DELTA:
            steps.append(
                AttackStep(
                    5 + idx,
                    mode,
                    target_node_id=int(m.get("node_id", 2)),
                    phase="post",
                    params={"inflation_factor": m.get("inflation_factor", 1.08)},
                )
            )

        elif mode == ByzantineMode.PARTITIONED_QUORUM:
            steps.append(
                AttackStep(
                    4 + idx,
                    mode,
                    phase="pre",
                    params={"group_a": m.get("group_a", [0]), "group_b": m.get("group_b", [1, 2])},
                )
            )
            steps.append(
                AttackStep(
                    int(m.get("clear_epoch", 8)),
                    mode,
                    phase="pre",
                    params={"clear": True},
                )
            )

        elif mode == ByzantineMode.EQUIVOCATION:
            for ep in m.get("epochs", [3, 5]):
                steps.append(
                    AttackStep(
                        int(ep),
                        mode,
                        target_validator=m.get("validator_id", "validator_001"),
                    )
                )

        elif mode == ByzantineMode.REPLAY_DESYNC:
            steps.append(
                AttackStep(
                    3 + idx,
                    mode,
                    target_node_id=int(m.get("node_id", 2)),
                    params={"skip_until_epoch": int(m.get("skip_until_epoch", 7))},
                )
            )

        elif mode == ByzantineMode.TIMESTAMP_SPOOF:
            ep = int(m.get("epoch", 4))
            nid = int(m.get("node_id", 2))
            steps.append(AttackStep(ep, mode, target_node_id=nid))
            steps.append(
                AttackStep(
                    ep,
                    ByzantineMode.REPLAY_DESYNC,
                    target_node_id=nid,
                    params={"skip_until_epoch": 99},
                )
            )

        elif mode == ByzantineMode.DELAYED_SNAPSHOT:
            intensity = float(m.get("delay_intensity", 0.6))
            for ep in m.get("epochs", [2, 6]):
                steps.append(
                    AttackStep(
                        int(ep),
                        mode,
                        target_node_id=int(m.get("node_id", 1)),
                        intensity=intensity,
                    )
                )

        return steps


def run_spec_closure_loop(
    *,
    base_scenarios: Optional[List[Any]] = None,
    max_rounds: int = 2,
    output_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Spec reflexivity loop: evaluate → gap analysis → synthesize → re-evaluate.

    Returns aggregated coverage trajectory and synthesized scenario results.
    """
    from musicchain.adapters.byzantine_stress_harness import (
        ByzantineStressHarnessV2,
        default_scenario_library,
    )

    harness = ByzantineStressHarnessV2(output_dir=output_dir)
    scenarios = list(base_scenarios or default_scenario_library())
    all_results: List[Any] = []
    coverage_trajectory: List[Dict[str, Any]] = []
    synthesized_names: List[str] = []

    for round_idx in range(max_rounds + 1):
        round_results = harness.run_suite(scenarios)
        all_results.extend(round_results)
        metrics_batch = [r.metrics for r in round_results]
        coverage = compute_coverage(metrics_batch)
        gaps = compute_spec_gaps(metrics_batch, coverage)
        coverage_trajectory.append(
            {
                "round": round_idx,
                "coverage_score": coverage.coverage_score,
                "weighted_coverage": coverage.weighted_coverage,
                "gaps": gaps.to_dict(),
            }
        )

        if round_idx >= max_rounds:
            break
        if coverage.weighted_coverage >= COVERAGE_WEAK_THRESHOLD:
            logger.info("Spec closure converged at round %s", round_idx)
            break

        synth = ByzantineAttackSynthesizer(synthesis_round=round_idx + 1)
        new_scenarios = synth.generate_missing_attacks(gaps)
        if not new_scenarios:
            break
        synthesized_names.extend(s.name for s in new_scenarios)
        scenarios = new_scenarios

    final_metrics = [r.metrics for r in all_results]
    final_coverage = compute_coverage(final_metrics)
    final_gaps = compute_spec_gaps(final_metrics, final_coverage)

    result = {
        "rounds": len(coverage_trajectory),
        "coverage_trajectory": coverage_trajectory,
        "final_coverage": final_coverage.to_dict(),
        "final_gaps": final_gaps.to_dict(),
        "synthesized_scenarios": synthesized_names,
        "scenario_count": len(all_results),
        "note": "For formal fixed-point certificate use run_fixed_point_closure()",
    }

    if output_dir:
        from pathlib import Path

        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "spec_closure_report.json").write_text(
            json.dumps(result, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    return result
