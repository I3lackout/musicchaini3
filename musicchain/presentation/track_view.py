"""
Track view assembly — identity + state → display payloads.

Duplication of names is allowed ONLY here.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from musicchain.core.track_state import TrackState
from musicchain.identity.track_identity import TrackIdentity
from musicchain.presentation.energy_bundle import build_energy_visual_proof_from_state
from musicchain.presentation.soul_style import present_soul_bundle
from musicchain.presentation.soul_view_model import build_soul_view_model


def build_view_header(
    identity: TrackIdentity,
    *,
    soul_suffix: str = "",
) -> Dict[str, Any]:
    """
    Structured identity binding for view layer — never a bare string primitive.
    """
    code_display = identity.code
    if soul_suffix:
        code_display = f"{identity.code}{soul_suffix}"
    return {
        "schema": "view_header_v1",
        "track_id": identity.track_id,
        "track_code": identity.code,
        "track_title": code_display,
        "display_title": identity.title,
        "creator": identity.creator,
        "aliases": list(identity.aliases),
    }


def build_track_view(
    identity: TrackIdentity,
    state: TrackState,
    *,
    recent_triads: Optional[List[Dict[str, Any]]] = None,
    soul_suffix: str = "",
) -> Dict[str, Any]:
    """
    Canonical view layer — single place for track_code / display_title.

    soul_suffix: optional evolution tag e.g. \" // Memory Dominated\"
    """
    code_display = identity.code
    if soul_suffix:
        code_display = f"{identity.code}{soul_suffix}"

    state_dict = state.to_soul_state_dict(recent_triads=recent_triads)
    energy_proof = build_energy_visual_proof_from_state(state)
    header = build_view_header(identity, soul_suffix=soul_suffix)

    return {
        # Legacy flat soul keys first — view-layer fields below win on conflict
        **state_dict,
        "schema": "track_view_v1",
        "header": header,
        "track_id": identity.track_id,
        "identity": identity.to_dict(),
        "track_code": identity.code,
        "track_title": code_display,
        "display_title": identity.title,
        "creator": identity.creator,
        "aliases": list(identity.aliases),
        "interaction": state.interaction.to_dict(),
        "tfps": state.tfps.to_dict(),
        "economy": state.economy.to_dict(),
        "triad": dict(state.triad),
        "soul": {
            "genome": dict(state.soul.genome),
            "fragments": list(state.soul.fragments),
            "evolution": state.soul.evolution,
            "triad_density_pct": state.triad_density_pct(),
            "triad_metrics": dict(state.triad),
            "unified_labels": state.unified_labels(),
        },
        "state": state.to_dict(),
        "recent_triads": recent_triads or [],
        "energy_proof": energy_proof,
    }


def soul_suffix_from_state(state: TrackState) -> str:
    """Alias evolution hook: VEROM // Memory Dominated."""
    label = (state.tfps.field_state_label or "").strip()
    if label:
        return f" // {label}"
    return ""


def build_track_view_bundle(
    identity: TrackIdentity,
    state: TrackState,
    *,
    recent_triads: Optional[List[Dict[str, Any]]] = None,
    theme: str = "emoji",
) -> Dict[str, Any]:
    """View + soul presentation layers in one response."""
    suffix = soul_suffix_from_state(state)
    view = build_track_view(identity, state, recent_triads=recent_triads, soul_suffix=suffix)
    raw_state = state.to_soul_state_dict(recent_triads=recent_triads)
    soul_vm = build_soul_view_model(_attach_identity_to_raw(identity, raw_state, suffix))
    present = present_soul_bundle(raw_state, theme=theme)
    present["view"] = soul_vm
    present["identity"] = identity.to_dict()
    present["track_view"] = view
    return {
        "schema": "track_bundle_v1",
        "theme": theme,
        "identity": identity.to_dict(),
        "state": state.to_dict(),
        "view": view,
        "soul": present,
    }


def _attach_identity_to_raw(
    identity: TrackIdentity,
    raw_state: Mapping[str, Any],
    suffix: str,
) -> Dict[str, Any]:
    """View-model builder input — identity attached once for presentation only."""
    merged = dict(raw_state)
    merged["identity"] = identity.to_dict()
    merged["track_code"] = identity.code
    merged["track_title"] = f"{identity.code}{suffix}" if suffix else identity.code
    merged["display_title"] = identity.title
    merged["creator"] = identity.creator
    return merged


def legacy_soul_payload(
    identity: TrackIdentity,
    state: TrackState,
    *,
    recent_triads: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Backward-compatible /api/track/<id>/soul response.

    Top-level track_title is identity.code (+ optional field suffix), not duplicated raw fields.
    """
    return build_track_view(
        identity,
        state,
        recent_triads=recent_triads,
        soul_suffix=soul_suffix_from_state(state),
    )
