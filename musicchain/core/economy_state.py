"""
Economy state — event deltas + interaction-derived base + TFPS pressure.

Write path: economy_delta_from_rewards_flat() → stored on listen_triad event.
Read path: reduce_economy_projection() — formula or full event replay (?replay=1).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any, Mapping, MutableMapping, Optional, Sequence

from musicchain.core.track_field_pressure import TrackFieldPressureState
from musicchain.core.track_field_pressure_loader import apply_field_pressure_to_metrics_with_meta
from musicchain.core.track_interaction_loader import InteractionFacts, load_lifetime_interaction_facts


@dataclass
class EconomyDelta:
    mccc: float = 0.0
    fuel: float = 0.0
    gas: float = 0.0

    def to_dict(self) -> dict[str, float]:
        return asdict(self)

    def __add__(self, other: "EconomyDelta") -> "EconomyDelta":
        return EconomyDelta(
            mccc=self.mccc + other.mccc,
            fuel=self.fuel + other.fuel,
            gas=self.gas + other.gas,
        )


def economy_delta_from_rewards_flat(rewards_flat: Mapping[str, float]) -> EconomyDelta:
    """One listen commit — sum of activist + creator + bridge legs."""
    return EconomyDelta(
        mccc=float(rewards_flat.get("listener_mccc") or 0)
        + float(rewards_flat.get("creator_mccc") or 0)
        + float(rewards_flat.get("chain_mccc") or 0),
        fuel=float(rewards_flat.get("listener_fuel") or 0)
        + float(rewards_flat.get("creator_fuel") or 0)
        + float(rewards_flat.get("chain_fuel") or 0),
        gas=float(rewards_flat.get("listener_gas") or 0)
        + float(rewards_flat.get("creator_gas") or 0)
        + float(rewards_flat.get("chain_gas") or 0),
    )


def economy_delta_from_triad_payload(payload: Mapping[str, Any]) -> EconomyDelta:
    """Extract delta from stored event payload (economy_delta or legs)."""
    if not payload:
        return EconomyDelta()
    stored = payload.get("economy_delta")
    if isinstance(stored, dict):
        return EconomyDelta(
            mccc=float(stored.get("mccc") or 0),
            fuel=float(stored.get("fuel") or 0),
            gas=float(stored.get("gas") or 0),
        )
    legs = payload.get("legs") or {}
    acc = EconomyDelta()
    for leg in legs.values():
        if not isinstance(leg, dict):
            continue
        acc = acc + EconomyDelta(
            mccc=float(leg.get("mccc") or 0),
            fuel=float(leg.get("fuel") or 0),
            gas=float(leg.get("gas") or 0),
        )
    return acc


def apply_economy_delta(acc: EconomyDelta, delta: EconomyDelta) -> EconomyDelta:
    return acc + delta


def accumulate_economy_from_triad_events(
    events: Sequence[Mapping[str, Any]],
) -> EconomyDelta:
    """Fold listen_triad events into running economy totals."""
    acc = EconomyDelta()
    for ev in events:
        payload = ev.get("payload")
        if isinstance(payload, dict) and payload:
            acc = apply_economy_delta(acc, economy_delta_from_triad_payload(payload))
        elif ev.get("legs") or ev.get("economy_delta"):
            acc = apply_economy_delta(acc, economy_delta_from_triad_payload(ev))
    return acc


def _resource_constants():
    from routes.constants.constants import (
        FUEL_PER_BOOST,
        FUEL_PER_COMMENT,
        FUEL_PER_DOWNLOAD,
        FUEL_PER_LIKE,
        FUEL_PER_SEC,
        FUEL_PER_TRACK_FOLLOW,
        GAS_PER_BOOST,
        GAS_PER_COMMENT,
        GAS_PER_DOWNLOAD,
        GAS_PER_LIKE,
        GAS_PER_SEC,
        GAS_PER_TRACK_FOLLOW,
        MCCC_PER_BOOST,
        MCCC_PER_COMMENT,
        MCCC_PER_DOWNLOAD,
        MCCC_PER_LIKE,
        MCCC_PER_SEC,
        MCCC_PER_TRACK_FOLLOW,
    )

    return {
        "mccc_sec": sum(MCCC_PER_SEC.values()),
        "fuel_sec": sum(FUEL_PER_SEC.values()),
        "gas_sec": sum(GAS_PER_SEC.values()),
        "mccc_like": sum(MCCC_PER_LIKE.values()),
        "fuel_like": sum(FUEL_PER_LIKE.values()),
        "gas_like": sum(GAS_PER_LIKE.values()),
        "mccc_boost": sum(MCCC_PER_BOOST.values()),
        "fuel_boost": sum(FUEL_PER_BOOST.values()),
        "gas_boost": sum(GAS_PER_BOOST.values()),
        "mccc_follow": sum(MCCC_PER_TRACK_FOLLOW.values()),
        "fuel_follow": sum(FUEL_PER_TRACK_FOLLOW.values()),
        "gas_follow": sum(GAS_PER_TRACK_FOLLOW.values()),
        "mccc_download": sum(MCCC_PER_DOWNLOAD.values()),
        "fuel_download": sum(FUEL_PER_DOWNLOAD.values()),
        "gas_download": sum(GAS_PER_DOWNLOAD.values()),
        "mccc_comment": sum(MCCC_PER_COMMENT.values()),
        "fuel_comment": sum(FUEL_PER_COMMENT.values()),
        "gas_comment": sum(GAS_PER_COMMENT.values()),
    }


def economy_delta_from_interaction_facts(
    facts: InteractionFacts,
    *,
    include_playtime: bool = True,
) -> EconomyDelta:
    """Deterministic economy from interaction counts (progression-equivalent)."""
    c = _resource_constants()
    playtime = Decimal(str(facts.playtime)) if include_playtime else Decimal("0")
    return EconomyDelta(
        mccc=float(
            playtime * c["mccc_sec"]
            + facts.likes * c["mccc_like"]
            + facts.boosts * c["mccc_boost"]
            + facts.follows * c["mccc_follow"]
            + facts.downloads * c["mccc_download"]
            + facts.comments * c["mccc_comment"]
        ),
        fuel=float(
            playtime * c["fuel_sec"]
            + facts.likes * c["fuel_like"]
            + facts.boosts * c["fuel_boost"]
            + facts.follows * c["fuel_follow"]
            + facts.downloads * c["fuel_download"]
            + facts.comments * c["fuel_comment"]
        ),
        gas=float(
            playtime * c["gas_sec"]
            + facts.likes * c["gas_like"]
            + facts.boosts * c["gas_boost"]
            + facts.follows * c["gas_follow"]
            + facts.downloads * c["gas_download"]
            + facts.comments * c["gas_comment"]
        ),
    )


def economy_delta_from_interaction_projection(
    interaction: Any,
    *,
    include_playtime: bool = True,
) -> EconomyDelta:
    facts = InteractionFacts(
        listenings=interaction.listenings,
        playtime=interaction.playtime,
        likes=interaction.likes,
        boosts=interaction.boosts,
        follows=interaction.follows,
        downloads=interaction.downloads,
        comments=interaction.comments,
    )
    return economy_delta_from_interaction_facts(facts, include_playtime=include_playtime)


def apply_tfps_to_economy_delta(
    base: EconomyDelta,
    tfps: TrackFieldPressureState,
    *,
    as_of,
):
    from musicchain.core.track_soul_reducer import EconomyProjection

    """Apply field pressure to base economy (matches enrich_progression_with_field_pressure)."""
    metrics = {
        "roles": {
            "combined": {
                "mccc": base.mccc,
                "fuel": base.fuel,
                "gas": base.gas,
            }
        },
        "totals": {
            "mccc": base.mccc,
            "fuel": base.fuel,
            "gas": base.gas,
        },
        "roi": float(base.mccc / base.fuel) if base.fuel else 0.0,
    }
    pressured = apply_field_pressure_to_metrics_with_meta(metrics, tfps, as_of)
    totals = pressured.get("totals") or {}
    mccc = float(totals.get("mccc") or 0)
    fuel = float(totals.get("fuel") or 0)
    gas = float(totals.get("gas") or 0)
    eff = (mccc / base.mccc * 100.0) if base.mccc > 0 else None
    return EconomyProjection(
        mccc=mccc,
        fuel=fuel,
        gas=gas,
        roi=float(pressured.get("roi") or 0),
        base_mccc=base.mccc,
        base_fuel=base.fuel,
        base_gas=base.gas,
        efficiency_pct=eff,
    )


def reduce_economy_projection(
    interaction: Any,
    tfps: TrackFieldPressureState,
    *,
    as_of,
    triad_events_all: Optional[Sequence[Mapping[str, Any]]] = None,
    replay: bool = False,
):
    from musicchain.core.track_soul_reducer import EconomyProjection

    """
    Canonical economy projection.

    Normal: interaction formula (lifetime) + TFPS.
    Replay: sum(listen_triad economy deltas) + social-only interaction formula + TFPS.
    """
    if replay and triad_events_all:
        listen_acc = accumulate_economy_from_triad_events(triad_events_all)
        social = economy_delta_from_interaction_projection(
            interaction,
            include_playtime=False,
        )
        base = apply_economy_delta(listen_acc, social)
    else:
        base = economy_delta_from_interaction_projection(interaction, include_playtime=True)

    return apply_tfps_to_economy_delta(base, tfps, as_of=as_of)
