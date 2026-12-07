"""
Resource liquidity as R(kind, phase): thermodynamic type × state.

Each resource kind (MCCC, Fuel, Gas) may exist simultaneously in different
thermodynamic phases (projected / active / settled / dissipated). This is the
minimal substrate for circulation analysis, phase-transition costs, and
Σ-style health metrics per phase without collapsing everything into one score.

DB mapping (PredictedResourceState):
  potential_*  → PROJECTED (anticipation)
  active_*     → ACTIVE (kinetic / circulation)
  settled_*    → SETTLED (structural memory)
  decayed row  → DISSIPATED (collapsed anticipation; amounts zero unless tracked)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Iterable, List, Mapping, Optional

from musicchain.core.projection_field_physics import settlement_efficiency

__all__ = [
    "ResourceKind",
    "ThermodynamicPhase",
    "ResourcePhaseTensor",
    "tensor_from_internal_projected_hat",
    "aggregate_predicted_rows_phase_tensor",
]


class ResourceKind(str, Enum):
    MCCC = "mccc"
    FUEL = "fuel"
    GAS = "gas"


class ThermodynamicPhase(str, Enum):
    """Latent thermodynamic phase; orthogonal to on-disk FSM label on the row."""

    PROJECTED = "projected"
    ACTIVE = "active"
    SETTLED = "settled"
    DISSIPATED = "dissipated"


def _cell_key(kind: ResourceKind, phase: ThermodynamicPhase) -> str:
    return f"{kind.value}:{phase.value}"


@dataclass
class ResourcePhaseTensor:
    """
    Sparse nonnegative amounts indexed by (ResourceKind, ThermodynamicPhase).

    Invariants (soft): amounts are >= 0; not all combinations need be populated.
    """

    amounts: Dict[str, float] = field(default_factory=dict)

    @classmethod
    def zeros(cls) -> "ResourcePhaseTensor":
        return cls(amounts={})

    def get(self, kind: ResourceKind, phase: ThermodynamicPhase) -> float:
        return float(self.amounts.get(_cell_key(kind, phase), 0.0))

    def set(self, kind: ResourceKind, phase: ThermodynamicPhase, value: float) -> None:
        v = max(0.0, float(value))
        key = _cell_key(kind, phase)
        if v <= 0.0:
            self.amounts.pop(key, None)
        else:
            self.amounts[key] = v

    def add(self, kind: ResourceKind, phase: ThermodynamicPhase, delta: float) -> float:
        new_v = max(0.0, self.get(kind, phase) + float(delta))
        self.set(kind, phase, new_v)
        return new_v

    def total_for_kind(self, kind: ResourceKind) -> float:
        return sum(self.get(kind, p) for p in ThermodynamicPhase)

    def total_for_phase(self, phase: ThermodynamicPhase) -> float:
        return sum(self.get(k, phase) for k in ResourceKind)

    def total_liquidity(self) -> float:
        return sum(self.amounts.values())

    def as_nested_dict(self) -> Dict[str, Dict[str, float]]:
        """{kind: {phase: amount}} for JSON-friendly introspection."""
        out: Dict[str, Dict[str, float]] = {k.value: {} for k in ResourceKind}
        for kind in ResourceKind:
            for phase in ThermodynamicPhase:
                v = self.get(kind, phase)
                if v > 0.0:
                    out[kind.value][phase.value] = v
        return out

    def settlement_realization_ratio(self) -> Optional[float]:
        """
        Σ_tensor = sum(settled) / sum(projected) across kinds (global slice).

        None if no projected stock (avoid spurious infinity).
        """
        s_set = self.total_for_phase(ThermodynamicPhase.SETTLED)
        s_proj = self.total_for_phase(ThermodynamicPhase.PROJECTED)
        return settlement_efficiency(s_set, s_proj)

    @classmethod
    def from_predicted_resource_row(cls, row: Any) -> "ResourcePhaseTensor":
        """
        Build phase tensor from a PredictedResourceState-like object (duck-typed).

        When row.state == 'decayed', non-dissipated buckets are still read if
        present; callers may zero them before persistence.
        """
        t = cls.zeros()
        t.set(ResourceKind.MCCC, ThermodynamicPhase.PROJECTED, float(getattr(row, "potential_mccc", 0.0) or 0.0))
        t.set(ResourceKind.FUEL, ThermodynamicPhase.PROJECTED, float(getattr(row, "potential_fuel", 0.0) or 0.0))
        t.set(ResourceKind.GAS, ThermodynamicPhase.PROJECTED, float(getattr(row, "potential_gas", 0.0) or 0.0))

        t.set(ResourceKind.MCCC, ThermodynamicPhase.ACTIVE, float(getattr(row, "active_mccc", 0.0) or 0.0))
        t.set(ResourceKind.FUEL, ThermodynamicPhase.ACTIVE, float(getattr(row, "active_fuel", 0.0) or 0.0))
        t.set(ResourceKind.GAS, ThermodynamicPhase.ACTIVE, float(getattr(row, "active_gas", 0.0) or 0.0))

        t.set(ResourceKind.MCCC, ThermodynamicPhase.SETTLED, float(getattr(row, "settled_mccc", 0.0) or 0.0))
        t.set(ResourceKind.FUEL, ThermodynamicPhase.SETTLED, float(getattr(row, "settled_fuel", 0.0) or 0.0))
        t.set(ResourceKind.GAS, ThermodynamicPhase.SETTLED, float(getattr(row, "settled_gas", 0.0) or 0.0))

        if str(getattr(row, "state", "") or "").lower() == "decayed":
            # Collapsed anticipation: attribute remainder to dissipated bucket by kind
            for k in ResourceKind:
                lost = t.get(k, ThermodynamicPhase.PROJECTED) + t.get(k, ThermodynamicPhase.ACTIVE)
                if lost > 0.0:
                    t.set(k, ThermodynamicPhase.DISSIPATED, lost + t.get(k, ThermodynamicPhase.DISSIPATED))
                    t.set(k, ThermodynamicPhase.PROJECTED, 0.0)
                    t.set(k, ThermodynamicPhase.ACTIVE, 0.0)

        return t

    @classmethod
    def merge(cls, tensors: Mapping[str, "ResourcePhaseTensor"]) -> "ResourcePhaseTensor":
        """Labelled merge (e.g. per-track tensors) by summing nonnegative cells."""
        out = cls.zeros()
        for _, tensor in tensors.items():
            for key, val in tensor.amounts.items():
                kind_s, phase_s = key.split(":", 1)
                out.add(ResourceKind(kind_s), ThermodynamicPhase(phase_s), float(val))
        return out

    def plus(self, delta: "ResourcePhaseTensor") -> "ResourcePhaseTensor":
        """Cell-wise nonnegative sum R' = R + ΔR (for explicit continuity steps)."""
        return ResourcePhaseTensor.merge({"base": self, "delta": delta})


def tensor_from_internal_projected_hat(
    hat: Mapping[str, float],
) -> ResourcePhaseTensor:
    """
    Map internal κ-saturation hat (mccc/fuel/gas) into PROJECTED phase liquidity.

    This is not the same as DB `potential_*` (row-level); it is the engine's
    anticipatory pressure stock used for Ω / damping.
    """
    t = ResourcePhaseTensor.zeros()
    t.set(ResourceKind.MCCC, ThermodynamicPhase.PROJECTED, float(hat.get("mccc", 0.0) or 0.0))
    t.set(ResourceKind.FUEL, ThermodynamicPhase.PROJECTED, float(hat.get("fuel", 0.0) or 0.0))
    t.set(ResourceKind.GAS, ThermodynamicPhase.PROJECTED, float(hat.get("gas", 0.0) or 0.0))
    return t


def aggregate_predicted_rows_phase_tensor(rows: Iterable[Any]) -> ResourcePhaseTensor:
    """Sum phase tensors across many PredictedResourceState-like rows (e.g. per user)."""
    parts: Dict[str, ResourcePhaseTensor] = {}
    for i, row in enumerate(rows):
        parts[str(i)] = ResourcePhaseTensor.from_predicted_resource_row(row)
    return ResourcePhaseTensor.merge(parts)