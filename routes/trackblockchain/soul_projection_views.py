"""
Projection views — transform TrackSoulState → UI dicts (no computation).

Track-Blockchain and APIs render these; they never re-run TFPS/triad math.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, MutableMapping, Optional

from musicchain.core.track_soul_reducer import TrackSoulState
from musicchain.presentation.energy_bundle import resolve_economy_display


def interaction_view(state: TrackSoulState) -> Dict[str, Any]:
    return dict(state.interaction.to_dict())


def tfps_view(state: TrackSoulState) -> Dict[str, Any]:
    return dict(state.tfps.to_dict())


def economy_view(state: TrackSoulState) -> Dict[str, Any]:
    return dict(state.economy.to_dict())


def semantic_view(state: TrackSoulState) -> Dict[str, Any]:
    return dict(state.semantic.to_dict())


def soul_view(
    state: TrackSoulState,
    *,
    identity: Optional[Any] = None,
    track_title: str = "",
    recent_triads: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    from musicchain.core.track_state import TrackState
    from musicchain.presentation.track_view import legacy_soul_payload

    track_state = TrackState.from_track_soul_state(state)
    if identity is not None:
        return legacy_soul_payload(identity, track_state, recent_triads=recent_triads)
    return track_state.to_soul_state_dict(recent_triads=recent_triads)


def apply_soul_state_to_per_track_totals(
    totals: MutableMapping[str, Any],
    state: TrackSoulState,
) -> None:
    """Full four-domain overlay — single reducer authority for block panels."""
    ix = interaction_view(state)
    ec = economy_view(state)
    display = resolve_economy_display(ec)
    tfps = tfps_view(state)

    totals.update({
        "listenings": ix.get("listenings", 0),
        "playtime": ix.get("playtime", 0),
        "likes": ix.get("likes", 0),
        "boosts": ix.get("boosts", 0),
        "track_follows": ix.get("follows", 0),
        "follows": ix.get("follows", 0),
        "downloads": ix.get("downloads", 0),
        "comments": ix.get("comments", 0),
        "triad_commits_13d": ix.get("triad_commits_13d", 0),
        "attraction_score": ix.get("attraction_score", 0),
        "mccc": display["mccc"],
        "fuel": display["fuel"],
        "gas": display["gas"],
        "roi": display["roi"],
        "base_mccc": display["base_mccc"],
        "base_fuel": display["base_fuel"],
        "base_gas": display["base_gas"],
        "field_pressure": tfps,
        "reducer_version": state.reducer_version,
        "soul_as_of": state.as_of,
    })


def apply_soul_state_to_block(
    block: MutableMapping[str, Any],
    state: TrackSoulState,
) -> None:
    """Align serialized block economy fields with reducer projections."""
    ec = economy_view(state)
    display = resolve_economy_display(ec)
    ix = interaction_view(state)
    block["total_mccc"] = display["mccc"]
    block["total_fuel"] = display["fuel"]
    block["total_gas"] = display["gas"]
    block["mccc"] = display["mccc"]
    block["fuel"] = display["fuel"]
    block["gas"] = display["gas"]
    block["roi"] = display["roi"]
    block["attraction_score"] = ix.get("attraction_score", 0)
    block["listenings"] = ix.get("listenings", 0)
    block["playtime"] = ix.get("playtime", 0)
    block["likes"] = ix.get("likes", 0)
    block["boosts"] = ix.get("boosts", 0)
    block["follows"] = ix.get("follows", 0)
    block["downloads"] = ix.get("downloads", 0)
    block["comments"] = ix.get("comments", 0)
    prog = block.get("progression_json")
    if isinstance(prog, dict):
        prog.update({
            "mccc": display["mccc"],
            "fuel": display["fuel"],
            "gas": display["gas"],
            "roi": display["roi"],
            "base_mccc": display["base_mccc"],
            "base_fuel": display["base_fuel"],
            "base_gas": display["base_gas"],
            "field_pressure": tfps_view(state),
            "listenings": ix.get("listenings", 0),
            "playtime": ix.get("playtime", 0),
            "likes": ix.get("likes", 0),
            "boosts": ix.get("boosts", 0),
            "follows": ix.get("follows", 0),
            "downloads": ix.get("downloads", 0),
            "comments": ix.get("comments", 0),
            "attraction_score": ix.get("attraction_score", 0),
        })
        block["progression_json"] = prog


# Back-compat alias
overlay_per_track_totals = apply_soul_state_to_per_track_totals


def block_domain_snapshot(
    state: TrackSoulState,
    *,
    track_title: str = "",
    recent_triads: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Four-domain projection bundle for one Track-Blockchain block."""
    return {
        "interaction": interaction_view(state),
        "tfps": tfps_view(state),
        "semantic": semantic_view(state),
        "economy": economy_view(state),
        "soul": soul_view(state, track_title=track_title, recent_triads=recent_triads),
    }
