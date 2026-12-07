"""
Continuity-style circulation for R(kind, phase).

Formal target (continuous time):

    ∂_t R(k, p) = F(Φ, Γ, Σ, κ, Ξ)

This module is an explicit Euler stub: R_{t+Δ} ≈ R_t + ΔR(R_t, drivers) with
per-kind mass conservation (projected + active + settled + dissipated constant
up to numerical drift). Coefficients are phenomenological placeholders to be
fit from collapse / emergence simulations — the important part is the wiring
of drivers into allowed phase transitions without coupling visibility.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from musicchain.core.resource_phase_tensor import (
    ResourceKind,
    ResourcePhaseTensor,
    ThermodynamicPhase,
)
from musicchain.core.resource_phase_transition_operators import (
    PhaseTransitionThroughput,
)

__all__ = [
    "FieldContinuityDrivers",
    "continuity_step",
    "continuity_step_with_diagnostics",
]


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


@dataclass(frozen=True, slots=True)
class FieldContinuityDrivers:
    """
    Driver bundle for ∂_t R ≈ F(Φ, Γ, Σ, κ, Ξ).

    - phi_stability: Φ / landscape stability proxy (0..1)
    - gamma_confidence: Γ (0..1)
    - sigma_settlement_efficiency: Σ settled/projected (None → neutral 0.5)
    - kappa_resistance: κ (projection impedance; typically ≥ 0.05)
    - xi_entropy_pressure: Ξ disorder / noise injection (0..1)
    """

    phi_stability: float
    gamma_confidence: float
    sigma_settlement_efficiency: Optional[float]
    kappa_resistance: float
    xi_entropy_pressure: float


def _sigma_term(sigma: Optional[float]) -> float:
    if sigma is None:
        return 0.5
    if sigma <= 0.0:
        return 0.0
    return _clamp01(1.0 - math.exp(-float(sigma)))


def continuity_step(
    R: ResourcePhaseTensor,
    drivers: FieldContinuityDrivers,
    dt: float = 1.0,
    throughput: Optional[PhaseTransitionThroughput] = None,
) -> ResourcePhaseTensor:
    """One explicit Euler step; returns post-step tensor (nonnegative)."""
    R_next, _ = continuity_step_with_diagnostics(R, drivers, dt=dt, throughput=throughput)
    return R_next


def continuity_step_with_diagnostics(
    R: ResourcePhaseTensor,
    drivers: FieldContinuityDrivers,
    dt: float = 1.0,
    throughput: Optional[PhaseTransitionThroughput] = None,
) -> Tuple[ResourcePhaseTensor, Dict[str, Any]]:
    """
    Same as continuity_step, plus per-kind flux ledger for logging / sims.

    throughput: optional T_{p_i->p_j} multipliers from
    resource_phase_transition_operators; defaults to identity (no extra gates).
    """
    T = throughput or PhaseTransitionThroughput.identity()
    t_pa = _clamp01(T.projected_to_active)
    t_pd = _clamp01(T.projected_to_dissipated)
    t_as = _clamp01(T.active_to_settled)
    t_ad = _clamp01(T.active_to_dissipated)
    t_sd = _clamp01(T.settled_to_dissipated)

    phi = _clamp01(drivers.phi_stability)
    gam = _clamp01(drivers.gamma_confidence)
    xi = _clamp01(drivers.xi_entropy_pressure)
    kappa = max(0.05, float(drivers.kappa_resistance))
    sig = _sigma_term(drivers.sigma_settlement_efficiency)

    dt = max(0.0, float(dt))
    out = ResourcePhaseTensor.zeros()
    diag: Dict[str, Any] = {
        "kinds": {},
        "throughput": {
            "projected_to_active": T.projected_to_active,
            "projected_to_dissipated": T.projected_to_dissipated,
            "active_to_settled": T.active_to_settled,
            "active_to_dissipated": T.active_to_dissipated,
            "settled_to_dissipated": T.settled_to_dissipated,
        },
    }

    for kind in ResourceKind:
        p = R.get(kind, ThermodynamicPhase.PROJECTED)
        a = R.get(kind, ThermodynamicPhase.ACTIVE)
        s = R.get(kind, ThermodynamicPhase.SETTLED)
        diss = R.get(kind, ThermodynamicPhase.DISSIPATED)

        r_pa = (
            0.08
            * p
            * gam
            / (1.0 + 0.35 * kappa * max(p, 0.0))
            * (1.0 - 0.55 * xi)
            * t_pa
        )
        r_pd = 0.045 * p * (0.2 + xi) * (1.0 - gam * phi) * t_pd
        r_as = 0.065 * a * phi * (0.25 + 0.75 * sig) * t_as
        r_ad = 0.055 * a * (1.0 - phi) * (0.35 + xi) * t_ad
        r_sd = 0.0018 * s * (1.0 - phi) * (0.4 + xi) * t_sd

        rp = p
        f_pa = min(rp, r_pa * dt)
        rp -= f_pa
        f_pd = min(rp, r_pd * dt)
        rp -= f_pd

        ra = a + f_pa
        f_as = min(ra, r_as * dt)
        ra -= f_as
        f_ad = min(ra, r_ad * dt)
        ra -= f_ad

        rs = s + f_as
        f_sd = min(rs, r_sd * dt)
        rs -= f_sd

        p2 = max(0.0, rp)
        a2 = max(0.0, ra)
        s2 = max(0.0, rs)
        diss2 = max(0.0, diss + f_pd + f_ad + f_sd)

        out.set(kind, ThermodynamicPhase.PROJECTED, p2)
        out.set(kind, ThermodynamicPhase.ACTIVE, a2)
        out.set(kind, ThermodynamicPhase.SETTLED, s2)
        out.set(kind, ThermodynamicPhase.DISSIPATED, diss2)

        diag["kinds"][kind.value] = {
            "projected_to_active": f_pa,
            "projected_to_dissipated": f_pd,
            "active_to_settled": f_as,
            "active_to_dissipated": f_ad,
            "settled_to_dissipated": f_sd,
        }

    return out, diag
