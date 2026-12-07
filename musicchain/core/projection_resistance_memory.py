"""
Multi-scope projection resistance memory (collective thermodynamic distrust).

User-local bankruptcy is insufficient when loops are regional (genre niches,
clusters, topology basins, temporal hype waves). This registry keeps parallel
EWMA failure memories keyed by (scope, id) and folds them into one effective
multiplier for κ so the field can cool collectively without moderation tables.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Dict, Iterator, List, Optional, Tuple

from musicchain.core.projection_field_physics import TopologicalBankruptcyMemory

__all__ = [
    "ProjectionResistanceContext",
    "ProjectionResistanceRegistry",
    "combine_projection_bankruptcy_multiplier",
    "current_temporal_wave_id",
    "iter_resistance_scope_keys",
]


def current_temporal_wave_id(when: Optional[datetime] = None) -> str:
    """ISO year-week bucket for temporal-wave memory (UTC)."""
    dt = when or datetime.now(timezone.utc)
    year, week, _ = dt.isocalendar()
    return f"{year}-W{int(week):02d}"


def combine_projection_bankruptcy_multiplier(
    user_m: float,
    *,
    cluster_m: float = 1.0,
    genre_m: float = 1.0,
    region_m: float = 1.0,
    wave_m: float = 1.0,
    cap: float = 6.0,
    regional_coupling: float = 0.55,
) -> float:
    """
    Fold scopes into one κ multiplier with contagion: hot regions lift resistance
    even for users with cleaner local memory (bounded).
    """
    regional_m = max(
        float(cluster_m),
        float(genre_m),
        float(region_m),
        float(wave_m),
    )
    contagion = 1.0 + float(regional_coupling) * max(0.0, regional_m - 1.0)
    raw = max(0.25, float(user_m)) * contagion
    return float(min(float(cap), raw))


def iter_resistance_scope_keys(ctx: "ProjectionResistanceContext") -> Iterator[Tuple[str, str]]:
    yield ("user", str(ctx.user_id))
    if ctx.cluster_id:
        yield ("cluster", str(ctx.cluster_id))
    if ctx.genre:
        yield ("genre", str(ctx.genre))
    if ctx.topology_region:
        yield ("topology_region", str(ctx.topology_region))
    if ctx.temporal_wave:
        yield ("temporal_wave", str(ctx.temporal_wave))


@dataclass(frozen=True, slots=True)
class ProjectionResistanceContext:
    """
    Optional regional keys for collective κ / bankruptcy.

    temporal_wave: e.g. '2026-W19' from current_temporal_wave_id(); may be None
    and filled by the engine when auto_temporal_wave is enabled.
    """

    user_id: str
    cluster_id: Optional[str] = None
    genre: Optional[str] = None
    topology_region: Optional[str] = None
    temporal_wave: Optional[str] = None

    def with_defaults(self, *, temporal_wave: Optional[str] = None) -> "ProjectionResistanceContext":
        tw = self.temporal_wave if self.temporal_wave is not None else temporal_wave
        if tw == self.temporal_wave:
            return self
        return replace(self, temporal_wave=tw)


class ProjectionResistanceRegistry:
    """
    Sparse (scope, key) → TopologicalBankruptcyMemory cells.

    observe_failure updates every scope present in the context (collective record).
    relieve_success cools the same cells after realized settlement.
    """

    def __init__(self) -> None:
        self._cells: Dict[Tuple[str, str], TopologicalBankruptcyMemory] = {}

    def _cell(self, scope: str, key: str) -> TopologicalBankruptcyMemory:
        sk = (scope, key)
        if sk not in self._cells:
            self._cells[sk] = TopologicalBankruptcyMemory()
        return self._cells[sk]

    def scope_multiplier(self, scope: str, key: Optional[str]) -> float:
        if not key:
            return 1.0
        mem = self._cells.get((scope, str(key)))
        if mem is None:
            return 1.0
        return mem.bankruptcy_multiplier()

    def observe_failure(
        self,
        ctx: ProjectionResistanceContext,
        predicted_stability: float,
        observed_stability: float,
        gap_threshold: float = 0.25,
    ) -> Dict[str, float]:
        """Returns per-scope ewma_failure after update (only touched scopes)."""
        out: Dict[str, float] = {}
        for scope, key in iter_resistance_scope_keys(ctx):
            ew = self._cell(scope, key).observe(
                predicted_stability, observed_stability, gap_threshold=gap_threshold
            )
            out[f"{scope}:{key}"] = ew
        return out

    def relieve_success(
        self,
        ctx: ProjectionResistanceContext,
        rate: float = 0.02,
    ) -> None:
        for scope, key in iter_resistance_scope_keys(ctx):
            mem = self._cells.get((scope, key))
            if mem is not None:
                mem.relieve(rate)

    def multipliers_for_context(self, ctx: ProjectionResistanceContext) -> Dict[str, float]:
        return {
            "user": self.scope_multiplier("user", str(ctx.user_id)),
            "cluster": self.scope_multiplier("cluster", ctx.cluster_id),
            "genre": self.scope_multiplier("genre", ctx.genre),
            "topology_region": self.scope_multiplier("topology_region", ctx.topology_region),
            "temporal_wave": self.scope_multiplier("temporal_wave", ctx.temporal_wave),
        }

    def combined_multiplier(self, ctx: ProjectionResistanceContext) -> float:
        m = self.multipliers_for_context(ctx)
        return combine_projection_bankruptcy_multiplier(
            m["user"],
            cluster_m=m["cluster"],
            genre_m=m["genre"],
            region_m=m["topology_region"],
            wave_m=m["temporal_wave"],
        )

    def failure_ewma(self, scope: str, key: str) -> float:
        mem = self._cells.get((scope, str(key)))
        return float(mem.ewma_failure) if mem is not None else 0.0

    def snapshot_keys(self) -> List[Tuple[str, str]]:
        return sorted(self._cells.keys())
