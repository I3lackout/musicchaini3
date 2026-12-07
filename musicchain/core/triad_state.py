"""
Canonical triad layer — single function for all triad-derived scalars.

    triad_state = compute_triad_state(listen_triads)

Downstream layers read density / repeat_ratio / stabilizer from TriadState only.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Mapping, Sequence

from musicchain.core.listen_triad import (
    RITUAL_MIN_TRIADS,
    TrackTriadMetrics,
    aggregate_triad_metrics,
)


@dataclass(frozen=True)
class TriadState:
    """Compressed behavioral history over the memory window."""

    triad_count: int = 0
    unique_listeners: int = 0
    repeat_ratio: float = 0.0
    avg_stabilizer: float = 0.0
    founding_weighted_triads: float = 0.0
    density_pct: int = 0

    def to_metrics_dict(self) -> Dict[str, Any]:
        return {
            "triad_count": self.triad_count,
            "unique_listeners": self.unique_listeners,
            "repeat_ratio": round(self.repeat_ratio, 4),
            "avg_stabilizer": round(self.avg_stabilizer, 4),
            "founding_weighted_triads": round(self.founding_weighted_triads, 2),
        }

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["triad_metrics"] = self.to_metrics_dict()
        return d


def triad_density_pct(metrics: TrackTriadMetrics) -> int:
    if metrics.triad_count <= 0:
        return 0
    return min(100, int(100 * metrics.triad_count / RITUAL_MIN_TRIADS))


def compute_triad_state(events: Sequence[Mapping[str, Any]]) -> TriadState:
    """Single canonical triad projection from listen_triad events."""
    metrics = aggregate_triad_metrics(events)
    return TriadState(
        triad_count=metrics.triad_count,
        unique_listeners=metrics.unique_listeners,
        repeat_ratio=float(metrics.repeat_ratio),
        avg_stabilizer=float(metrics.avg_stabilizer),
        founding_weighted_triads=float(metrics.founding_weighted_triads),
        density_pct=triad_density_pct(metrics),
    )
