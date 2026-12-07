"""
Explicit phase transition operators T_{p_i -> p_j} as bounded throughput factors.

These multiply the primitive flux channels in the continuity step. They encode
*who may cross which gate* under field conditions (coherence, replay, entropy,
bifurcation, confidence, impedance) without folding visibility into settlement.

Contract:
  - routing_exposure: must come from the visibility / traversal channel only.
  - It must NOT be wired into settlement probability or Γ updates elsewhere.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "FieldSignalsForPhaseTransitions",
    "PhaseTransitionThroughput",
    "transition_operator_throughput",
]


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


@dataclass(frozen=True, slots=True)
class FieldSignalsForPhaseTransitions:
    """
    Observable / model signals for gating phase edges.

    All values are expected in [0, 1] except kappa_resistance (unbounded but
    typically O(1)); kappa is compressed inside the operator.
    """

    coherence: float
    routing_exposure: float
    resonance: float
    replay_persistence: float
    stability_time: float
    entropy_pressure: float
    gamma_confidence: float
    kappa_resistance: float
    bifurcation_pressure: float


@dataclass(frozen=True, slots=True)
class PhaseTransitionThroughput:
    """
    Piece of T: multipliers in [0, 1] applied per flux channel (per kind in F).

    Identity = no additional gating beyond the continuity stub.
    """

    projected_to_active: float
    projected_to_dissipated: float
    active_to_settled: float
    active_to_dissipated: float
    settled_to_dissipated: float

    @staticmethod
    def identity() -> "PhaseTransitionThroughput":
        return PhaseTransitionThroughput(1.0, 1.0, 1.0, 1.0, 1.0)


def transition_operator_throughput(
    s: FieldSignalsForPhaseTransitions,
) -> PhaseTransitionThroughput:
    """
    Construct T multipliers from field signals (phenomenological, tunable).

    projected -> active: needs coherence, routing *surface*, resonance.
    active -> settled: replay + time stability + low entropy + low bifurcation,
                       modulated by Γ (not visibility).
    dissipation channels: stress from Ξ, (1-Γ), κ, bifurcation.
    settled -> dissipated: weak coupling to stress (structural memory is sticky).
    """
    coh = _clamp01(s.coherence)
    route = _clamp01(s.routing_exposure)
    res = _clamp01(s.resonance)
    rep = _clamp01(s.replay_persistence)
    stab_t = _clamp01(s.stability_time)
    xi = _clamp01(s.entropy_pressure)
    gam = _clamp01(s.gamma_confidence)
    bif = _clamp01(s.bifurcation_pressure)
    kappa_n = _clamp01(float(s.kappa_resistance) / 4.0)

    # --- T: projected -> active (activation gate) ---
    t_pa = _clamp01(
        min(
            0.35 + 0.65 * coh,
            0.25 + 0.75 * route,
            0.3 + 0.7 * res,
        )
    )

    # --- T: active -> settled (structural confirmation gate) ---
    t_as = _clamp01(
        (0.2 + 0.35 * rep + 0.35 * stab_t)
        * (1.0 - 0.55 * xi)
        * (1.0 - 0.45 * bif)
        * (0.35 + 0.65 * gam)
    )

    # --- stress aggregate: drives dissipation, not settlement ---
    stress = _clamp01(
        0.5 * xi
        + 0.28 * (1.0 - gam)
        + 0.22 * kappa_n
        + 0.38 * bif
    )

    t_pd = _clamp01(0.15 + 0.85 * stress)
    t_ad = _clamp01(0.12 + 0.88 * stress)
    t_sd = _clamp01(0.04 + 0.35 * stress)

    return PhaseTransitionThroughput(
        projected_to_active=t_pa,
        projected_to_dissipated=t_pd,
        active_to_settled=t_as,
        active_to_dissipated=t_ad,
        settled_to_dissipated=t_sd,
    )
