"""
Emergent projection resistance (κ), settlement diagnostics, and channel separation.

κ must not be a lone constant: projection is linear in the naive update while
topology-adjacent visibility tends to compound multiplicatively. The damped
increment R̂_{t+1} = R̂_t + ΔΦ / (1 + κ R̂_t) keeps projected liquidity from
self-amplifying without a hard cap.

κ itself rises with congestion (entropy, bifurcation, local crowding, saturation).

Settlement efficiency Σ = R_settled / R_projected is an anti-bubble diagnostic.

Visibility / routing exposure is intentionally isolated: it may bias traversal
and routing weights but must not directly mutate internal confidence or
settlement likelihood (callers should not feed these dict values back into Γ).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

__all__ = [
    "TopologyCongestionSignals",
    "emergent_kappa",
    "damped_projection_increment",
    "step_projected_scalar",
    "settlement_efficiency",
    "TopologicalBankruptcyMemory",
    "visibility_routing_exposure",
    "projected_stock_vector_norm",
]


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


@dataclass(frozen=True, slots=True)
class TopologyCongestionSignals:
    """
    Congestion inputs for κ(Z).

    E(Z): entropy pressure (disorder / noise injection proxy)
    B(Z): bifurcation pressure (topology deformation / branchiness)
    ρ(Z): local attractor density / crowding proxy
    Ω:    projection saturation (normalized projected stock)
    """

    entropy_pressure: float
    bifurcation_pressure: float
    attractor_density: float
    projection_saturation: float

    @classmethod
    def from_field_topology(
        cls,
        global_entropy: float,
        bifurcation_pressure: float,
        attractor_density: float,
        projection_saturation: float,
    ) -> "TopologyCongestionSignals":
        return cls(
            entropy_pressure=_clamp01(global_entropy),
            bifurcation_pressure=_clamp01(bifurcation_pressure),
            attractor_density=_clamp01(attractor_density),
            projection_saturation=_clamp01(projection_saturation),
        )


def emergent_kappa(
    signals: TopologyCongestionSignals,
    kappa_0: float = 0.35,
    bankruptcy_multiplier: float = 1.0,
) -> float:
    """
    κ = κ0 · (1 + aE + bB + cρ + dΩ) · m_fail, clamped to a sane numeric band.

    bankruptcy_multiplier encodes thermodynamic "memory of failed coherence"
    and should stay ≥ 0.25 so exploration never fully freezes from noise alone.
    """
    kappa = kappa_0 * (
        1.0
        + 1.2 * signals.entropy_pressure
        + 1.0 * signals.bifurcation_pressure
        + 0.8 * signals.attractor_density
        + 1.5 * signals.projection_saturation
    ) * max(float(bankruptcy_multiplier), 0.25)
    return float(max(0.05, min(50.0, kappa)))


def damped_projection_increment(r_hat: float, delta_phi: float, kappa: float) -> float:
    """ΔR̂ = ΔΦ / (1 + κ R̂) with nonnegative stock in the denominator term."""
    denom = 1.0 + float(kappa) * max(float(r_hat), 0.0)
    return float(delta_phi) / denom


def step_projected_scalar(r_hat: float, delta_phi: float, kappa: float) -> float:
    """One update of scalar projected liquidity stock."""
    return max(0.0, float(r_hat) + damped_projection_increment(r_hat, delta_phi, kappa))


def settlement_efficiency(r_settled: float, r_projected: float) -> Optional[float]:
    """
    Σ = R_settled / R_projected (moderate Σ healthy; tiny Σ = projection bubble).

    Returns None when the denominator is negligible to avoid divide-by-zero noise.
    """
    if r_projected <= 1e-18:
        return None
    return float(r_settled) / float(r_projected)


@dataclass(slots=True)
class TopologicalBankruptcyMemory:
    """EWMA of failed stabilization sharpens κ without explicit moderation rules."""

    ewma_failure: float = 0.0
    ewma_alpha: float = 0.15

    def observe(
        self,
        predicted_stability: float,
        observed_stability: float,
        gap_threshold: float = 0.25,
    ) -> float:
        """
        Record a topology outcome. Failure = observed coherence materially below
        what the field predicted would stabilize.
        """
        failed = (
            1.0
            if float(observed_stability) + float(gap_threshold) < float(predicted_stability)
            else 0.0
        )
        a = self.ewma_alpha
        self.ewma_failure = (1.0 - a) * self.ewma_failure + a * failed
        return float(self.ewma_failure)

    def bankruptcy_multiplier(self, min_m: float = 1.0, max_m: float = 4.0) -> float:
        """Maps failure memory into multiplicative κ pressure."""
        return float(min_m + (max_m - min_m) * _clamp01(self.ewma_failure))

    def relieve(self, rate: float = 0.02) -> None:
        """Slow cooling after realized coherence (successful settlement paths)."""
        r = max(0.0, min(0.5, float(rate)))
        self.ewma_failure *= 1.0 - r


def visibility_routing_exposure(
    exploration_entropy: float,
    resonance: float,
    visibility_boost: float,
    structural_coherence: float,
) -> Dict[str, float]:
    """
    Traversal / routing weights ONLY.

    These values are safe to couple to UI surfacing and organic discovery.
    They must not be wired into confidence Γ or settlement thresholds.

    Contract: visibility_boost must only influence P(surface interaction),
    never P(structural persistence) or settlement likelihood. Callers must
    not pass these outputs into activate()/settle() or confidence updates.
    """
    vb = _clamp01(visibility_boost)
    return {
        "traversal_bias": _clamp01(0.5 * float(exploration_entropy) + 0.5 * vb),
        "routing_weight": _clamp01(0.6 * float(resonance) + 0.4 * vb),
        "perturbation_headroom": _clamp01(0.3 + 0.7 * float(structural_coherence)),
    }


def projected_stock_vector_norm(m: float, f: float, g: float) -> float:
    """L1 norm of projected stocks for saturation Ω (cheap, monotone)."""
    return abs(float(m)) + abs(float(f)) + abs(float(g))
