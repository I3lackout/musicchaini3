"""
TrackState — reducer output with NO display names.

Only track_id + physics vectors. Identity is resolved separately.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from musicchain.core.track_soul_reducer import (
    EconomyProjection,
    InteractionProjection,
    SemanticProjection,
    TFPSProjection,
    TrackSoulState,
)


@dataclass
class TrackState:
    """Materialized truth — IDs and projections only."""

    track_id: int
    reducer_version: int
    as_of: str
    memory_days: int
    interaction: InteractionProjection
    tfps: TFPSProjection
    economy: EconomyProjection
    triad: Dict[str, Any]
    soul: SemanticProjection
    updated_at: Optional[str] = None

    @classmethod
    def from_track_soul_state(
        cls,
        soul: TrackSoulState,
        *,
        updated_at: Optional[datetime] = None,
    ) -> TrackState:
        ts = updated_at or datetime.now(timezone.utc)
        return cls(
            track_id=int(soul.track_id),
            reducer_version=int(soul.reducer_version),
            as_of=str(soul.as_of),
            memory_days=int(soul.memory_days),
            interaction=soul.interaction,
            tfps=soul.tfps,
            economy=soul.economy,
            triad=dict(soul.semantic.triad_metrics or {}),
            soul=soul.semantic,
            updated_at=ts.isoformat(),
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serialize state — never includes code/title/creator."""
        return {
            "schema": "track_state_v1",
            "track_id": self.track_id,
            "reducer_version": self.reducer_version,
            "as_of": self.as_of,
            "memory_days": self.memory_days,
            "updated_at": self.updated_at,
            "interaction": self.interaction.to_dict(),
            "tfps": self.tfps.to_dict(),
            "economy": self.economy.to_dict(),
            "triad": dict(self.triad),
            "soul": self.soul.to_dict(),
        }

    def triad_density_pct(self) -> int:
        return int(self.soul.triad_density_pct or 0)

    def unified_labels(self) -> Dict[str, Any]:
        return {
            "field": self.tfps.field_state_label,
            "heat": self.tfps.heat_badge,
            "evolution": self.soul.evolution,
            "stabilizer": round(float(self.soul.avg_stabilizer or 0), 4),
        }

    def to_soul_state_dict(self, *, recent_triads: Optional[list] = None) -> Dict[str, Any]:
        """Backward-compatible soul payload shape — still no identity strings."""
        return {
            "schema": "soul_state_v1",
            "track_id": self.track_id,
            "reducer_version": self.reducer_version,
            "memory_days": self.memory_days,
            "as_of": self.as_of,
            "updated_at": self.updated_at,
            "genome": dict(self.soul.genome),
            "fragments": list(self.soul.fragments),
            "evolution": self.soul.evolution,
            "tfps": self.tfps.to_dict(),
            "triad_density_pct": self.triad_density_pct(),
            "triad_metrics": dict(self.triad),
            "interaction": self.interaction.to_dict(),
            "economy": self.economy.to_dict(),
            "recent_triads": recent_triads or [],
            "unified_labels": self.unified_labels(),
            "ritual_note": (
                "Ritual status is earned by listen_triad density — no track is hardcoded. "
                "Early visitors naturally amplify founder catalog (FOUNDING_FAVORITE weight)."
            ),
        }
