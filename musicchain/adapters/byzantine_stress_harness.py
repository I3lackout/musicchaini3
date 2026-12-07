"""
Phase 17.2 — Byzantine stress harness V2: systematic adversarial phase-space scanner.

Pass 1: deterministic execution → trace artifacts.
Pass 2: CFCM-backed evaluation (``ByzantineTraceEvaluator``).
"""

from __future__ import annotations

import json
import logging
import tempfile
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from musicchain.adapters.byzantine_types import ByzantineMode
from musicchain.adapters.byzantine_trace_evaluator import (
    ByzantineTraceEvaluator,
    ByzantineTraceRecorder,
    StressMetrics,
)
from musicchain.adapters.consensus_failure_matrix import (
    expected_effect_for_mode,
    get_attack_contract,
)
from musicchain.adapters.economic_vm_cluster_simulator import EconomicVMClusterSimulator

# Re-export canonical types for backward compatibility
from musicchain.adapters.byzantine_attack_synthesizer import (  # noqa: F401
    ByzantineAttackSynthesizer,
    CoverageReport,
    SpecGapReport,
    compute_coverage,
    compute_spec_gaps,
    run_spec_closure_loop,
)
from musicchain.adapters.spec_fixed_point_closure import (  # noqa: F401
    CompletenessBounds,
    FixedPointVerdict,
    SpecFixedPointEngine,
    enumerate_template_catalog,
    run_fixed_point_closure,
)
from musicchain.adapters.safe_mode_spec import (  # noqa: F401
    SafeModeVerdict,
    derive_safe_mode_from_evaluations,
)
from musicchain.adapters.consensus_failure_matrix import (  # noqa: F401
    BYZANTINE_ATTACK_CONTRACTS,
    CONSENSUS_FAILURE_MATRIX,
    ConsensusFailureClass,
    DETECTION_LAYERS,
)

logger = logging.getLogger(__name__)


@dataclass
class AttackStep:
    epoch: int
    mode: ByzantineMode
    target_validator: Optional[str] = None
    target_node_id: Optional[int] = None
    intensity: float = 1.0
    phase: str = "pre"  # pre | post
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ByzantineScenario:
    name: str
    seed: int
    steps: List[AttackStep]
    total_epochs: int = 10
    validator_count: int = 3
    node_count: int = 3
    expect_divergence: bool = False
    expect_fork_detection: bool = False


@dataclass
class StressScenarioResult:
    scenario: str
    seed: int
    metrics: StressMetrics
    attack_log: List[Dict[str, Any]]
    artifacts_path: Optional[str] = None
    correctness_score: float = 0.0
    detection_completeness: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario": self.scenario,
            "seed": self.seed,
            "metrics": self.metrics.to_dict(),
            "attack_log": self.attack_log,
            "artifacts_path": self.artifacts_path,
            "correctness_score": self.correctness_score,
            "detection_completeness": self.detection_completeness,
        }


class ByzantineStressHarnessV2:
    """
    Scenario generator with two-pass execution / evaluation separation.

    Same scenario + seed → identical trace and CFCM correctness score.
    """

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = output_dir
        self._forks_injected = 0

    def run_scenario(self, scenario: ByzantineScenario) -> StressScenarioResult:
        _, trace_dir = self._execute_pass(scenario)
        metrics = ByzantineTraceEvaluator.evaluate_dir(trace_dir)
        return StressScenarioResult(
            scenario=scenario.name,
            seed=scenario.seed,
            metrics=metrics,
            attack_log=_load_attack_log(trace_dir),
            artifacts_path=str(trace_dir),
            correctness_score=metrics.correctness_score,
            detection_completeness=metrics.detection_completeness,
        )

    def run_suite(self, scenarios: List[ByzantineScenario]) -> List[StressScenarioResult]:
        return [self.run_scenario(s) for s in scenarios]

    def _execute_pass(self, scenario: ByzantineScenario) -> tuple:
        """Pass 1: run simulator and write trace artifacts only."""
        sim = EconomicVMClusterSimulator(
            scenario.seed,
            scenario.validator_count,
            node_count=scenario.node_count,
        )
        recorder = ByzantineTraceRecorder(scenario.name, scenario.seed)
        self._forks_injected = 0
        pre_by_epoch = _group_steps(scenario.steps, "pre")
        post_by_epoch = _group_steps(scenario.steps, "post")

        for epoch_id in range(1, scenario.total_epochs + 1):
            for step in pre_by_epoch.get(epoch_id, []):
                _apply_step(sim, recorder, step, epoch_id, self)

            sim.step_epoch(epoch_id)

            for step in post_by_epoch.get(epoch_id, []):
                _apply_step(sim, recorder, step, epoch_id, self)

            recorder.record_epoch_snapshot(sim, epoch_id)

        replay = sim.replay_from_event_log()
        detection = sim.run_fork_detection_all()
        trace = recorder.build_trace(sim, replay, detection)

        out_dir = self.output_dir
        if out_dir is None:
            out_dir = tempfile.mkdtemp(prefix=f"mc_byzantine_{scenario.name}_")
        trace.write(out_dir)
        metrics = ByzantineTraceEvaluator.evaluate_dir(out_dir)
        sim.export_artifacts(out_dir)
        (Path(out_dir) / "cfcm_matrix.json").write_text(
            json.dumps(
                {
                    mode.value: {
                        "attack": fc.attack.value,
                        "detection_layer": fc.detection_layer,
                        "detection_mechanism": fc.detection_mechanism,
                        "expected_outcome": fc.expected_outcome.value,
                        "severity": fc.severity,
                        "economic_impact": fc.economic_impact,
                        "invariants_violated": list(fc.invariants_violated),
                    }
                    for mode, fc in CONSENSUS_FAILURE_MATRIX.items()
                },
                indent=2,
                sort_keys=True,
                default=str,
            ),
            encoding="utf-8",
        )
        (Path(out_dir) / "stress_metrics.json").write_text(
            json.dumps(metrics.to_dict(), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        (Path(out_dir) / "safe_mode_verdict.json").write_text(
            json.dumps(
                {
                    "required": metrics.safe_mode_required,
                    "triggers": metrics.safe_mode_triggers,
                    "spec_satisfied": metrics.safe_mode_spec_satisfied,
                },
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        return sim, out_dir


def _load_attack_log(trace_dir: str | Path) -> List[Dict[str, Any]]:
    path = Path(trace_dir) / "attack_log.jsonl"
    if not path.exists():
        return []
    return [
        json.loads(ln)
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]


def _group_steps(
    steps: List[AttackStep], phase: str
) -> Dict[int, List[AttackStep]]:
    grouped: Dict[int, List[AttackStep]] = defaultdict(list)
    for step in steps:
        if step.phase == phase:
            grouped[step.epoch].append(step)
    return grouped


def _apply_step(
    sim: EconomicVMClusterSimulator,
    recorder: ByzantineTraceRecorder,
    step: AttackStep,
    epoch_id: int,
    harness: ByzantineStressHarnessV2,
) -> Dict[str, Any]:
    node_id = step.target_node_id if step.target_node_id is not None else 0
    validator_id = step.target_validator or sim.validator_ids[
        min(node_id, len(sim.validator_ids) - 1)
    ]
    contract = get_attack_contract(step.mode)
    attack_id = f"{step.mode.value}:{epoch_id}:{node_id}"

    if step.mode == ByzantineMode.EQUIVOCATION:
        result = sim.inject_fork(validator_id, epoch_id, node_id=node_id)
        harness._forks_injected += 1
    elif step.mode == ByzantineMode.DELAYED_SNAPSHOT:
        delay = max(1, int(step.intensity * 5))
        sim.inject_delayed_snapshot(node_id, epoch_id, delay)
        result = {"delayed": True, "delay_steps": delay}
    elif step.mode == ByzantineMode.CORRUPTED_DELTA:
        factor = step.params.get("inflation_factor", 1.0 + step.intensity * 0.05)
        result = sim.inject_corrupted_delta(
            node_id, epoch_id, inflation_factor=factor
        )
    elif step.mode == ByzantineMode.PARTITIONED_QUORUM:
        if step.params.get("clear"):
            sim.clear_partition(epoch_id)
            result = {"cleared": True}
        else:
            group_a = step.params.get("group_a", [0])
            group_b = step.params.get("group_b", [1, 2])
            result = sim.inject_partition(group_a, group_b, epoch_id=epoch_id)
    elif step.mode == ByzantineMode.REPLAY_DESYNC:
        skip_until = step.params.get(
            "skip_until_epoch", epoch_id + max(1, int(step.intensity * 3))
        )
        result = sim.inject_replay_desync(node_id, skip_until)
    elif step.mode == ByzantineMode.MERKLE_STALE_PROPAGATION:
        lag = step.params.get("lag_epochs", max(1, int(step.intensity * 2)))
        result = sim.inject_stale_merkle(node_id, epoch_id, lag_epochs=lag)
    elif step.mode == ByzantineMode.TIMESTAMP_SPOOF:
        result = sim.inject_timestamp_spoof(node_id, epoch_id)
    else:
        result = {"success": False, "error": f"Unknown mode {step.mode}"}

    entry = {
        "attack_id": attack_id,
        "epoch": epoch_id,
        "mode": step.mode.value,
        "phase": step.phase,
        "node_id": node_id,
        "validator_id": validator_id,
        "intensity": step.intensity,
        "expected_effect": expected_effect_for_mode(step.mode),
        "expected_layer": contract.failure_class.detection_layer,
        "expected_outcome": contract.expected_outcome.value,
        "invariants_violated": list(contract.invariants_violated),
        "result": result,
    }
    recorder.record_attack(entry)
    return entry


# ---------------------------------------------------------------------------
# Formal scenario library (deterministic attack programs)
# ---------------------------------------------------------------------------

def scenario_single_validator_equivocation_burst() -> ByzantineScenario:
    return ByzantineScenario(
        name="single_validator_equivocation_burst",
        seed=101,
        total_epochs=8,
        expect_fork_detection=True,
        steps=[
            AttackStep(3, ByzantineMode.EQUIVOCATION, target_validator="validator_001"),
            AttackStep(5, ByzantineMode.EQUIVOCATION, target_validator="validator_001"),
        ],
    )


def scenario_slow_partition_drift() -> ByzantineScenario:
    return ByzantineScenario(
        name="slow_partition_drift",
        seed=202,
        total_epochs=12,
        node_count=3,
        expect_divergence=True,
        steps=[
            AttackStep(
                4,
                ByzantineMode.PARTITIONED_QUORUM,
                phase="pre",
                params={"group_a": [0], "group_b": [1, 2]},
            ),
            AttackStep(
                8,
                ByzantineMode.PARTITIONED_QUORUM,
                phase="pre",
                params={"clear": True},
            ),
        ],
    )


def scenario_economic_inflation_attack() -> ByzantineScenario:
    return ByzantineScenario(
        name="economic_inflation_attack",
        seed=303,
        total_epochs=10,
        expect_divergence=True,
        steps=[
            AttackStep(
                5,
                ByzantineMode.CORRUPTED_DELTA,
                target_node_id=2,
                phase="post",
                intensity=1.0,
                params={"inflation_factor": 1.08},
            ),
        ],
    )


def scenario_merkle_cache_poisoning_test() -> ByzantineScenario:
    return ByzantineScenario(
        name="merkle_cache_poisoning_test",
        seed=404,
        total_epochs=10,
        expect_divergence=True,
        steps=[
            AttackStep(
                6,
                ByzantineMode.MERKLE_STALE_PROPAGATION,
                target_node_id=0,
                phase="post",
                params={"lag_epochs": 2},
            ),
        ],
    )


def scenario_delayed_snapshot_drift() -> ByzantineScenario:
    return ByzantineScenario(
        name="delayed_snapshot_drift",
        seed=505,
        total_epochs=10,
        expect_divergence=True,
        steps=[
            AttackStep(
                2,
                ByzantineMode.DELAYED_SNAPSHOT,
                target_node_id=1,
                intensity=0.6,
            ),
            AttackStep(
                6,
                ByzantineMode.DELAYED_SNAPSHOT,
                target_node_id=2,
                intensity=0.8,
            ),
        ],
    )


def scenario_replay_desync_recovery() -> ByzantineScenario:
    return ByzantineScenario(
        name="replay_desync_recovery",
        seed=606,
        total_epochs=12,
        expect_divergence=True,
        steps=[
            AttackStep(
                3,
                ByzantineMode.REPLAY_DESYNC,
                target_node_id=2,
                params={"skip_until_epoch": 7},
            ),
        ],
    )


def scenario_timestamp_spoof_isolation() -> ByzantineScenario:
    return ByzantineScenario(
        name="timestamp_spoof_isolation",
        seed=707,
        total_epochs=8,
        expect_divergence=True,
        steps=[
            AttackStep(4, ByzantineMode.TIMESTAMP_SPOOF, target_node_id=2),
            AttackStep(
                4,
                ByzantineMode.REPLAY_DESYNC,
                target_node_id=2,
                params={"skip_until_epoch": 99},
            ),
        ],
    )


def scenario_mixed_byzantine_stress() -> ByzantineScenario:
    return ByzantineScenario(
        name="mixed_byzantine_stress_30pct_nodes",
        seed=808,
        total_epochs=15,
        node_count=3,
        expect_divergence=True,
        expect_fork_detection=True,
        steps=[
            AttackStep(2, ByzantineMode.DELAYED_SNAPSHOT, target_node_id=1, intensity=0.4),
            AttackStep(4, ByzantineMode.EQUIVOCATION, target_validator="validator_002"),
            AttackStep(
                5,
                ByzantineMode.PARTITIONED_QUORUM,
                params={"group_a": [0, 1], "group_b": [2]},
            ),
            AttackStep(
                7,
                ByzantineMode.CORRUPTED_DELTA,
                target_node_id=2,
                phase="post",
                params={"inflation_factor": 1.05},
            ),
            AttackStep(
                9,
                ByzantineMode.MERKLE_STALE_PROPAGATION,
                target_node_id=1,
                phase="post",
                params={"lag_epochs": 1},
            ),
            AttackStep(10, ByzantineMode.TIMESTAMP_SPOOF, target_node_id=2),
        ],
    )


def default_scenario_library() -> List[ByzantineScenario]:
    return [
        scenario_single_validator_equivocation_burst(),
        scenario_slow_partition_drift(),
        scenario_economic_inflation_attack(),
        scenario_merkle_cache_poisoning_test(),
        scenario_delayed_snapshot_drift(),
        scenario_replay_desync_recovery(),
        scenario_timestamp_spoof_isolation(),
        scenario_mixed_byzantine_stress(),
    ]


def run_byzantine_scenario_suite(
    scenarios: Optional[List[ByzantineScenario]] = None,
    *,
    output_dir: Optional[str] = None,
) -> List[StressScenarioResult]:
    """Run the full formal Byzantine scenario library with CFCM evaluation."""
    harness = ByzantineStressHarnessV2(output_dir=output_dir)
    results = harness.run_suite(scenarios or default_scenario_library())
    for r in results:
        logger.info(
            "Byzantine scenario %s: correctness=%.2f completeness=%.2f replay_ok=%s",
            r.scenario,
            r.correctness_score,
            r.detection_completeness,
            r.metrics.replay_deterministic,
        )
    return results
