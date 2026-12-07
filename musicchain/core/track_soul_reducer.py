"""
Deterministic Track Soul reducer — single ordered pipeline for all projections.

    listen_triad events (13d) + interaction day-buckets
        → TFPS → triad metrics → fragments/genome → economy totals
        = TrackSoulState

UI layers (Track-Blockchain block, /api/track/<id>/soul) must render projections
of this state, not recompute formulas independently.

See docs/track_soul_reducer_spec.md
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Dict, List, Mapping, Optional, Sequence

from musicchain.core.listen_triad import (
    MEMORY_DAYS,
    ListenTriadEvent,
    TrackTriadMetrics,
    aggregate_triad_metrics,
    build_listen_triad,
    build_mccc_genealogy_metadata,
    derive_fragments,
    derive_genome_axes,
    evolution_stage,
)
from musicchain.core.triad_state import compute_triad_state
from musicchain.core.track_field_pressure import TrackFieldPressureState
from musicchain.core.track_field_pressure_loader import (
    compute_tfps_for_track,
    tfps_to_response,
)

REDUCER_VERSION = 1


@dataclass
class InteractionProjection:
    listenings: int = 0
    playtime: float = 0.0
    likes: int = 0
    boosts: int = 0
    comments: int = 0
    follows: int = 0
    downloads: int = 0
    triad_commits_13d: int = 0
    attraction_score: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TFPSProjection:
    field_pressure_version: int = 1
    as_of: str = ""
    day_label: str = ""
    pressure_current: float = 0.0
    pressure_resonance: float = 0.0
    pressure_final: float = 0.0
    heat_badge: str = ""
    field_state: str = ""
    field_state_label: str = ""
    momentum_display: str = ""

    @classmethod
    def from_state(cls, state: TrackFieldPressureState, *, as_of: str) -> TFPSProjection:
        raw = tfps_to_response(state, date.fromisoformat(as_of) if as_of else date.today())
        return cls(
            field_pressure_version=int(raw.get("field_pressure_version") or 1),
            as_of=as_of,
            day_label=str(raw.get("day_label") or as_of),
            pressure_current=float(raw.get("pressure_current") or 0),
            pressure_resonance=float(raw.get("pressure_resonance") or 0),
            pressure_final=float(raw.get("pressure_final") or 0),
            heat_badge=str(raw.get("heat_badge") or ""),
            field_state=str(raw.get("field_state") or ""),
            field_state_label=str(raw.get("field_state_label") or ""),
            momentum_display=str(raw.get("momentum_display") or raw.get("momentum_label") or ""),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SemanticProjection:
    triad_metrics: Dict[str, Any] = field(default_factory=dict)
    fragments: List[str] = field(default_factory=list)
    genome: Dict[str, int] = field(default_factory=dict)
    evolution: str = "Seed"
    triad_density_pct: int = 0
    avg_stabilizer: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EconomyProjection:
    mccc: float = 0.0
    fuel: float = 0.0
    gas: float = 0.0
    roi: float = 0.0
    base_mccc: float = 0.0
    base_fuel: float = 0.0
    base_gas: float = 0.0
    efficiency_pct: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TrackSoulState:
    """Canonical reduced state — all UI projections derive from this."""

    reducer_version: int
    track_id: int
    as_of: str
    memory_days: int
    interaction: InteractionProjection
    tfps: TFPSProjection
    semantic: SemanticProjection
    economy: EconomyProjection

    def to_soul_api(self, *, track_title: str = "", recent_triads: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Deprecated — use TrackState.to_soul_state_dict() + TrackIdentity in view layer."""
        from musicchain.core.track_state import TrackState

        state = TrackState.from_track_soul_state(self)
        payload = state.to_soul_state_dict(recent_triads=recent_triads)
        if track_title:
            payload["track_title"] = track_title
        return payload

    def to_block_projections(self) -> Dict[str, Any]:
        """Named views for Track-Blockchain template partials."""
        return {
            "interaction": self.interaction.to_dict(),
            "tfps": self.tfps.to_dict(),
            "semantic": self.semantic.to_dict(),
            "economy": self.economy.to_dict(),
        }


def track_soul_state_from_blob(blob: Mapping[str, Any]) -> TrackSoulState:
    """Rehydrate TrackSoulState from snapshot JSON or API cache."""
    interaction_raw = blob.get("interaction") or {}
    tfps_raw = blob.get("tfps") or {}
    semantic_raw = blob.get("semantic") or {}
    economy_raw = blob.get("economy") or {}
    triad_metrics = semantic_raw.get("triad_metrics") or {}

    return TrackSoulState(
        reducer_version=int(blob.get("reducer_version") or REDUCER_VERSION),
        track_id=int(blob.get("track_id") or 0),
        as_of=str(blob.get("as_of") or ""),
        memory_days=int(blob.get("memory_days") or MEMORY_DAYS),
        interaction=InteractionProjection(**{
            k: interaction_raw.get(k, getattr(InteractionProjection(), k))
            for k in InteractionProjection.__dataclass_fields__
        }),
        tfps=TFPSProjection(**{
            k: tfps_raw.get(k, getattr(TFPSProjection(), k))
            for k in TFPSProjection.__dataclass_fields__
        }),
        semantic=SemanticProjection(
            triad_metrics=dict(triad_metrics),
            fragments=list(semantic_raw.get("fragments") or []),
            genome=dict(semantic_raw.get("genome") or {}),
            evolution=str(semantic_raw.get("evolution") or "Seed"),
            triad_density_pct=int(
                semantic_raw.get("triad_density_pct")
                or blob.get("triad_density_pct")
                or 0
            ),
            avg_stabilizer=float(
                semantic_raw.get("avg_stabilizer")
                or triad_metrics.get("avg_stabilizer")
                or 0
            ),
        ),
        economy=EconomyProjection(**{
            k: economy_raw.get(k, getattr(EconomyProjection(), k))
            for k in EconomyProjection.__dataclass_fields__
        }),
    )


def _summarize_interaction_13d(day_events, triad_commits: int) -> dict[str, int]:
    """13-day window aggregates (TFPS input only)."""
    return {
        "triad_commits_13d": int(triad_commits),
        "listenings_13d": sum(int(d.plays or 0) for d in day_events),
        "likes_13d": sum(int(d.likes or 0) for d in day_events),
        "boosts_13d": sum(int(d.boosts or 0) for d in day_events),
        "comments_13d": sum(int(d.comments or 0) for d in day_events),
        "follows_13d": sum(int(d.follows or 0) for d in day_events),
        "downloads_13d": sum(int(d.downloads or 0) for d in day_events),
    }


def reduce_track_soul(
    session,
    track_id: int,
    *,
    as_of: Optional[date] = None,
    replay: bool = False,
) -> TrackSoulState:
    """
    Deterministic reducer — fixed order, replay from stored events.

    1. lifetime interaction facts (+ 13d triad commit count)
    2. TFPS from day-buckets
    3. triad event replay → metrics → fragments/genome
    4. economy — interaction formula or event delta fold (?replay)
    """
    from musicchain.core.economy_state import reduce_economy_projection
    from musicchain.core.track_field_pressure_loader import (
        deterministic_day_labels,
        fetch_track_day_events,
        resolve_as_of_date,
    )
    from musicchain.core.track_interaction_loader import load_lifetime_interaction_projection
    from routes.helpers.triad_helpers import (
        fetch_listen_triad_events,
        fetch_listen_triad_events_for_economy,
    )

    eval_day = resolve_as_of_date(as_of)
    as_of_str = str(eval_day)
    labels = deterministic_day_labels(eval_day)

    day_events = fetch_track_day_events(session, int(track_id), labels)
    tfps_state = compute_tfps_for_track(session, int(track_id), as_of=eval_day)
    tfps = TFPSProjection.from_state(tfps_state, as_of=as_of_str)

    triad_events = fetch_listen_triad_events(int(track_id), days=MEMORY_DAYS)
    triad_state = compute_triad_state(triad_events)
    triad_metrics = aggregate_triad_metrics(triad_events)
    triad_metrics.track_id = int(track_id)
    fragments = derive_fragments(triad_metrics)
    genome = derive_genome_axes(triad_metrics)
    stage = evolution_stage(fragments)

    triad_commits = sum(int(d.triad_commits or 0) for d in day_events)
    interaction = load_lifetime_interaction_projection(
        session,
        int(track_id),
        triad_commits_13d=triad_commits,
    )

    triad_events_all = (
        fetch_listen_triad_events_for_economy(int(track_id))
        if replay
        else None
    )
    economy = reduce_economy_projection(
        interaction,
        tfps_state,
        as_of=eval_day,
        triad_events_all=triad_events_all,
        replay=replay,
    )

    semantic = SemanticProjection(
        triad_metrics=triad_state.to_metrics_dict(),
        fragments=list(fragments),
        genome=dict(genome),
        evolution=stage,
        triad_density_pct=triad_state.density_pct,
        avg_stabilizer=triad_state.avg_stabilizer,
    )

    return TrackSoulState(
        reducer_version=REDUCER_VERSION,
        track_id=int(track_id),
        as_of=as_of_str,
        memory_days=MEMORY_DAYS,
        interaction=interaction,
        tfps=tfps,
        semantic=semantic,
        economy=economy,
    )


@dataclass
class ListenCommitResult:
    """Materialized write path result — event + projections for one play commit."""

    event_id: str
    stabilizer: float
    triad_chain_dict: Dict[str, Any]
    genealogy: Dict[str, Any]
    economy_delta: Mapping[str, float]
    triad: ListenTriadEvent


def reduce_listen_commit(
    *,
    track_id: int,
    listener_id: int,
    creator_id: int,
    seconds: float,
    rewards_flat: Mapping[str, float],
    listener_is_founding: bool = False,
    event_id: Optional[str] = None,
    field_state_hint: str = "",
) -> ListenCommitResult:
    """
    Write-path reducer — builds the canonical event and genealogy metadata.
    Does not persist; caller commits in one DB transaction.
    """
    from musicchain.core.economy_state import economy_delta_from_rewards_flat

    triad = build_listen_triad(
        track_id=track_id,
        listener_id=listener_id,
        creator_id=creator_id,
        seconds=seconds,
        rewards_flat=rewards_flat,
        listener_is_founding=listener_is_founding,
        event_id=event_id,
    )
    genealogy = build_mccc_genealogy_metadata(
        triad,
        field_state=field_state_hint,
    )
    delta = economy_delta_from_rewards_flat(rewards_flat)
    economy_delta = {
        "listener_mccc": float(rewards_flat.get("listener_mccc") or 0),
        "creator_mccc": float(rewards_flat.get("creator_mccc") or 0),
        "chain_mccc": float(rewards_flat.get("chain_mccc") or 0),
        "listener_fuel": float(rewards_flat.get("listener_fuel") or 0),
        "creator_fuel": float(rewards_flat.get("creator_fuel") or 0),
        "chain_fuel": float(rewards_flat.get("chain_fuel") or 0),
        "listener_gas": float(rewards_flat.get("listener_gas") or 0),
        "creator_gas": float(rewards_flat.get("creator_gas") or 0),
        "chain_gas": float(rewards_flat.get("chain_gas") or 0),
        "mccc": delta.mccc,
        "fuel": delta.fuel,
        "gas": delta.gas,
    }
    chain_dict = triad.to_chain_dict()
    chain_dict["economy_delta"] = {
        "mccc": delta.mccc,
        "fuel": delta.fuel,
        "gas": delta.gas,
    }
    return ListenCommitResult(
        event_id=triad.event_id,
        stabilizer=triad.stabilizer,
        triad_chain_dict=chain_dict,
        genealogy=genealogy,
        triad=triad,
        economy_delta=economy_delta,
    )
