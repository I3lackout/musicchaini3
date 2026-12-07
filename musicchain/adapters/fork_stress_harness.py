"""
Phase 17.2 — Adversarial fork stress harness for the Economic VM cluster.

Legacy random-injection harness. For systematic Byzantine coverage use
``byzantine_stress_harness.ByzantineStressHarnessV2``.
"""

from __future__ import annotations

import logging
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from musicchain.adapters.economic_vm_cluster_simulator import (
    ClusterSimulationArtifacts,
    EconomicVMClusterSimulator,
)
from musicchain.adapters.simulation_rng import DeterministicRNG

logger = logging.getLogger(__name__)


@dataclass
class ForkStressConfig:
    seed: int = 42
    validator_count: int = 3
    node_count: int = 3
    epochs: int = 10
    equivocation_prob: float = 0.15
    delay_prob: float = 0.1
    delay_steps: int = 2
    output_dir: Optional[str] = None


@dataclass
class ForkStressReport:
    seed: int
    epochs_simulated: int
    forks_injected: int
    forks_detected: int
    slashing_events: int
    false_positives: int
    time_to_detection_ms: Optional[float]
    consensus_failure_rate: float
    replay_deterministic: bool
    artifacts_path: Optional[str] = None
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ForkStressHarness:
    """Run adversarial scenarios against EconomicVMClusterSimulator."""

    def __init__(self, config: Optional[ForkStressConfig] = None):
        self.config = config or ForkStressConfig()
        self.rng = DeterministicRNG(self.config.seed, "stress_harness")
        self._forks_injected = 0
        self._slashes: List[Dict[str, Any]] = []

    def run(self) -> ForkStressReport:
        cfg = self.config
        sim = EconomicVMClusterSimulator(
            cfg.seed,
            cfg.validator_count,
            node_count=cfg.node_count,
        )

        for epoch_id in range(1, cfg.epochs + 1):
            if self.rng.random() < cfg.equivocation_prob:
                validator_id = self.rng.choice(sim.validator_ids)
                node_id = self.rng.randint(0, cfg.node_count - 1)
                result = sim.inject_fork(validator_id, epoch_id, node_id=node_id)
                self._forks_injected += 1
                self._slashes.append(result)

            if self.rng.random() < cfg.delay_prob:
                node_id = self.rng.randint(0, cfg.node_count - 1)
                sim.inject_delayed_snapshot(node_id, epoch_id, cfg.delay_steps)

            sim.step_epoch(epoch_id)

        div = sim.detect_divergence()
        replay = sim.replay_from_event_log()

        out_dir = cfg.output_dir
        artifacts: Optional[ClusterSimulationArtifacts] = None
        if out_dir is None:
            out_dir = tempfile.mkdtemp(prefix="mc_fork_stress_")
        artifacts = sim.export_artifacts(out_dir)

        forks_detected = div.fork_events_detected
        false_positives = max(0, forks_detected - self._forks_injected)

        return ForkStressReport(
            seed=cfg.seed,
            epochs_simulated=cfg.epochs,
            forks_injected=self._forks_injected,
            forks_detected=forks_detected,
            slashing_events=forks_detected,
            false_positives=false_positives,
            time_to_detection_ms=artifacts.time_to_detection_ms,
            consensus_failure_rate=div.consensus_failure_rate,
            replay_deterministic=bool(replay.get("honest_epochs_match")),
            artifacts_path=str(out_dir),
        )


def run_fork_stress_suite(
    *,
    seed: int = 42,
    epochs: int = 10,
    equivocation_prob: float = 0.15,
    output_dir: Optional[str] = None,
) -> ForkStressReport:
    """Convenience entry point for CI / manual adversarial runs."""
    harness = ForkStressHarness(
        ForkStressConfig(
            seed=seed,
            epochs=epochs,
            equivocation_prob=equivocation_prob,
            output_dir=output_dir,
        )
    )
    report = harness.run()
    logger.info(
        "Fork stress complete: injected=%s detected=%s replay_ok=%s",
        report.forks_injected,
        report.forks_detected,
        report.replay_deterministic,
    )
    return report
