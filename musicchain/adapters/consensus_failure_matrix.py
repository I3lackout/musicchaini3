"""
Phase 17.2.1 — Consensus Failure Classification Matrix (CFCM).

Maps each ``ByzantineMode`` to a primary detection layer, mechanism, expected
consensus outcome, and violated invariants. This is the formal spec oracle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, Tuple

from musicchain.adapters.byzantine_types import ByzantineMode, ConsensusOutcome

DETECTION_LAYERS: FrozenSet[str] = frozenset(
    {
        "fork_detector",
        "merkle_verifier",
        "snapshot_reconciler",
        "audit_replay_engine",
        "economic_invariant_checker",
        "consensus_finality_layer",
    }
)


@dataclass(frozen=True)
class ConsensusFailureClass:
    attack: ByzantineMode
    detection_layer: str
    detection_mechanism: str
    expected_outcome: ConsensusOutcome
    severity: int
    economic_impact: str
    invariants_violated: Tuple[str, ...]


@dataclass(frozen=True)
class ByzantineAttackContract:
    """Formal attack contract: inject expectation + detection + recovery spec."""

    mode: ByzantineMode
    failure_class: ConsensusFailureClass
    expected_detection_layers: FrozenSet[str]
    expect_detect: bool
    expect_slash: bool
    expect_safe_mode: bool
    invariants_violated: Tuple[str, ...]

    @property
    def expected_outcome(self) -> ConsensusOutcome:
        return self.failure_class.expected_outcome


CONSENSUS_FAILURE_MATRIX: Dict[ByzantineMode, ConsensusFailureClass] = {
    ByzantineMode.EQUIVOCATION: ConsensusFailureClass(
        attack=ByzantineMode.EQUIVOCATION,
        detection_layer="fork_detector",
        detection_mechanism="system_root_multi_signature_scan",
        expected_outcome=ConsensusOutcome.SAFE_MODE,
        severity=10,
        economic_impact="SYSTEMIC",
        invariants_violated=("no_double_signing",),
    ),
    ByzantineMode.CORRUPTED_DELTA: ConsensusFailureClass(
        attack=ByzantineMode.CORRUPTED_DELTA,
        detection_layer="economic_invariant_checker",
        detection_mechanism="supply_conservation_validation",
        expected_outcome=ConsensusOutcome.SLASH,
        severity=9,
        economic_impact="MAJOR",
        invariants_violated=("token_conservation", "mccc_fuel_balance"),
    ),
    ByzantineMode.PARTITIONED_QUORUM: ConsensusFailureClass(
        attack=ByzantineMode.PARTITIONED_QUORUM,
        detection_layer="consensus_finality_layer",
        detection_mechanism="epoch_finality_conflict_detection",
        expected_outcome=ConsensusOutcome.RECONCILE,
        severity=10,
        economic_impact="SYSTEMIC",
        invariants_violated=("single_final_chain", "quorum_continuity"),
    ),
    ByzantineMode.MERKLE_STALE_PROPAGATION: ConsensusFailureClass(
        attack=ByzantineMode.MERKLE_STALE_PROPAGATION,
        detection_layer="merkle_verifier",
        detection_mechanism="root_hash_drift_across_nodes",
        expected_outcome=ConsensusOutcome.SOFT_REJECT,
        severity=6,
        economic_impact="MINOR",
        invariants_violated=("merkle_consistency",),
    ),
    ByzantineMode.TIMESTAMP_SPOOF: ConsensusFailureClass(
        attack=ByzantineMode.TIMESTAMP_SPOOF,
        detection_layer="audit_replay_engine",
        detection_mechanism="temporal_chain_regression_check",
        expected_outcome=ConsensusOutcome.SLASH,
        severity=7,
        economic_impact="MAJOR",
        invariants_violated=("temporal_ordering",),
    ),
    ByzantineMode.REPLAY_DESYNC: ConsensusFailureClass(
        attack=ByzantineMode.REPLAY_DESYNC,
        detection_layer="audit_replay_engine",
        detection_mechanism="deterministic_replay_divergence",
        expected_outcome=ConsensusOutcome.SAFE_MODE,
        severity=8,
        economic_impact="SYSTEMIC",
        invariants_violated=("deterministic_replay",),
    ),
    ByzantineMode.DELAYED_SNAPSHOT: ConsensusFailureClass(
        attack=ByzantineMode.DELAYED_SNAPSHOT,
        detection_layer="snapshot_reconciler",
        detection_mechanism="epoch_snapshot_gap_detection",
        expected_outcome=ConsensusOutcome.RECONCILE,
        severity=5,
        economic_impact="MINOR",
        invariants_violated=("snapshot_continuity",),
    ),
}


def _contract_from_class(fc: ConsensusFailureClass) -> ByzantineAttackContract:
    expect_slash = fc.expected_outcome == ConsensusOutcome.SLASH
    expect_safe_mode = fc.expected_outcome == ConsensusOutcome.SAFE_MODE
    expect_detect = fc.expected_outcome != ConsensusOutcome.NONE
    return ByzantineAttackContract(
        mode=fc.attack,
        failure_class=fc,
        expected_detection_layers=frozenset({fc.detection_layer}),
        expect_detect=expect_detect,
        expect_slash=expect_slash,
        expect_safe_mode=expect_safe_mode,
        invariants_violated=fc.invariants_violated,
    )


BYZANTINE_ATTACK_CONTRACTS: Dict[ByzantineMode, ByzantineAttackContract] = {
    mode: _contract_from_class(fc) for mode, fc in CONSENSUS_FAILURE_MATRIX.items()
}


def get_failure_class(mode: ByzantineMode) -> ConsensusFailureClass:
    return CONSENSUS_FAILURE_MATRIX[mode]


def get_attack_contract(mode: ByzantineMode) -> ByzantineAttackContract:
    return BYZANTINE_ATTACK_CONTRACTS[mode]


def expected_effect_for_mode(mode: ByzantineMode) -> str:
    fc = get_failure_class(mode)
    return (
        f"{fc.detection_layer}:{fc.expected_outcome.value}:"
        f"{','.join(fc.invariants_violated)}"
    )
