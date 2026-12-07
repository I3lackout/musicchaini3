"""
Invariant-first system specification — inverse of CFCM attack → invariant mapping.

Each ``SystemInvariant`` defines violation signatures that the synthesizer
uses to generate missing adversarial coverage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

from musicchain.adapters.byzantine_types import ByzantineMode

INVARIANT_DOMAIN = ("economic", "consensus", "temporal", "cryptographic")


@dataclass(frozen=True)
class SystemInvariant:
    name: str
    domain: str
    violation_signatures: Tuple[str, ...]
    severity: int
    primary_modes: Tuple[ByzantineMode, ...]

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "domain": self.domain,
            "violation_signatures": list(self.violation_signatures),
            "severity": self.severity,
            "primary_modes": [m.value for m in self.primary_modes],
        }


SYSTEM_INVARIANTS: Dict[str, SystemInvariant] = {
    "no_double_signing": SystemInvariant(
        name="no_double_signing",
        domain="cryptographic",
        violation_signatures=("equivocation_burst", "conflicting_system_roots"),
        severity=10,
        primary_modes=(ByzantineMode.EQUIVOCATION,),
    ),
    "token_conservation": SystemInvariant(
        name="token_conservation",
        domain="economic",
        violation_signatures=("supply_inflation", "semantic_delta_corruption"),
        severity=9,
        primary_modes=(ByzantineMode.CORRUPTED_DELTA,),
    ),
    "mccc_fuel_balance": SystemInvariant(
        name="mccc_fuel_balance",
        domain="economic",
        violation_signatures=("burn_mismatch", "fuel_supply_drift"),
        severity=9,
        primary_modes=(ByzantineMode.CORRUPTED_DELTA,),
    ),
    "single_final_chain": SystemInvariant(
        name="single_final_chain",
        domain="consensus",
        violation_signatures=("partition_divergence", "dual_finality"),
        severity=10,
        primary_modes=(ByzantineMode.PARTITIONED_QUORUM,),
    ),
    "quorum_continuity": SystemInvariant(
        name="quorum_continuity",
        domain="consensus",
        violation_signatures=("quorum_gap", "partial_quorum"),
        severity=10,
        primary_modes=(ByzantineMode.PARTITIONED_QUORUM, ByzantineMode.DELAYED_SNAPSHOT),
    ),
    "merkle_consistency": SystemInvariant(
        name="merkle_consistency",
        domain="cryptographic",
        violation_signatures=("stale_merkle_propagation", "merkle_root_drift"),
        severity=6,
        primary_modes=(ByzantineMode.MERKLE_STALE_PROPAGATION,),
    ),
    "temporal_ordering": SystemInvariant(
        name="temporal_ordering",
        domain="temporal",
        violation_signatures=("timestamp_regression", "edge_clock_spoof"),
        severity=7,
        primary_modes=(ByzantineMode.TIMESTAMP_SPOOF,),
    ),
    "deterministic_replay": SystemInvariant(
        name="deterministic_replay",
        domain="temporal",
        violation_signatures=("replay_divergence", "state_desync"),
        severity=8,
        primary_modes=(ByzantineMode.REPLAY_DESYNC,),
    ),
    "snapshot_continuity": SystemInvariant(
        name="snapshot_continuity",
        domain="consensus",
        violation_signatures=("snapshot_gap", "delayed_replication"),
        severity=5,
        primary_modes=(ByzantineMode.DELAYED_SNAPSHOT,),
    ),
}


def invariants_for_mode(mode: ByzantineMode) -> Tuple[SystemInvariant, ...]:
    return tuple(inv for inv in SYSTEM_INVARIANTS.values() if mode in inv.primary_modes)
