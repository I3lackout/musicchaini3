"""
View Registry — plug-in projection layer (identity + state → renderers).

Same TrackState feeds multiple views without new Flask routes per renderer.

    Identity → State → ViewContext → ViewRegistry → projections
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from musicchain.core.track_state import TrackState
from musicchain.identity.track_identity import TrackIdentity
from musicchain.analytics.track_analytics_frame import (
    build_analytics_frame_from_state,
    build_chart_series,
)
from musicchain.presentation.energy_bundle import build_energy_visual_proof_from_state
from musicchain.presentation.soul_style import present_soul, present_soul_bundle
from musicchain.presentation.soul_view_model import build_soul_view_model
from musicchain.presentation.track_view import (
    _attach_identity_to_raw,
    build_track_view,
    build_view_header,
    soul_suffix_from_state,
)

RendererFn = Callable[["ViewContext"], Any]


@dataclass(frozen=True)
class ViewContext:
    """Immutable input for all projections — identity attached once."""

    identity: TrackIdentity
    state: TrackState
    recent_triads: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    theme: str = "emoji"
    soul_suffix: str = ""

    @classmethod
    def from_parts(
        cls,
        identity: TrackIdentity,
        state: TrackState,
        *,
        recent_triads: Optional[Sequence[Mapping[str, Any]]] = None,
        theme: str = "emoji",
        soul_suffix: Optional[str] = None,
    ) -> ViewContext:
        suffix = soul_suffix if soul_suffix is not None else soul_suffix_from_state(state)
        return cls(
            identity=identity,
            state=state,
            recent_triads=tuple(recent_triads or ()),
            theme=theme,
            soul_suffix=suffix,
        )


class ViewRegistry:
    """Named projection renderers over ViewContext."""

    def __init__(self) -> None:
        self._renderers: Dict[str, Dict[str, Any]] = {}

    def register(
        self,
        name: str,
        *,
        description: str = "",
        schema: str = "",
    ) -> Callable[[RendererFn], RendererFn]:
        def decorator(fn: RendererFn) -> RendererFn:
            self._renderers[name] = {
                "fn": fn,
                "description": description,
                "schema": schema,
            }
            return fn

        return decorator

    def names(self) -> List[str]:
        return sorted(self._renderers.keys())

    def describe(self) -> List[Dict[str, str]]:
        return [
            {
                "name": name,
                "description": meta.get("description") or "",
                "schema": meta.get("schema") or "",
            }
            for name, meta in sorted(self._renderers.items())
        ]

    def render(self, name: str, ctx: ViewContext) -> Any:
        meta = self._renderers.get(name)
        if not meta:
            raise KeyError(f"unknown projection: {name}")
        return meta["fn"](ctx)

    def render_many(
        self,
        names: Sequence[str],
        ctx: ViewContext,
    ) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for name in names:
            out[name] = self.render(name, ctx)
        return out


registry = ViewRegistry()


@registry.register(
    "core",
    description="Canonical view — header + state domains (track_view_v1)",
    schema="track_view_v1",
)
def _render_core(ctx: ViewContext) -> Dict[str, Any]:
    return build_track_view(
        ctx.identity,
        ctx.state,
        recent_triads=list(ctx.recent_triads),
        soul_suffix=ctx.soul_suffix,
    )


@registry.register(
    "header",
    description="Identity header only — structured binding, no state domains",
    schema="view_header_v1",
)
def _render_header(ctx: ViewContext) -> Dict[str, Any]:
    return build_view_header(ctx.identity, soul_suffix=ctx.soul_suffix)


@registry.register(
    "soul",
    description="Soul view model (genome, fragments, field labels)",
    schema="soul_view_v1",
)
def _render_soul(ctx: ViewContext) -> Dict[str, Any]:
    raw = ctx.state.to_soul_state_dict(recent_triads=list(ctx.recent_triads))
    merged = _attach_identity_to_raw(ctx.identity, raw, ctx.soul_suffix)
    return build_soul_view_model(merged)


@registry.register(
    "soul_present",
    description="Themed soul presentation (emoji / minimal / terminal)",
    schema="soul_present_v1",
)
def _render_soul_present(ctx: ViewContext) -> Dict[str, Any]:
    raw = ctx.state.to_soul_state_dict(recent_triads=list(ctx.recent_triads))
    merged = _attach_identity_to_raw(ctx.identity, raw, ctx.soul_suffix)
    return present_soul(merged, theme=ctx.theme)


@registry.register(
    "energy",
    description="McCC field visual proof — EnergyBundle + UI physics",
    schema="energy_proof_v1",
)
def _render_energy(ctx: ViewContext) -> Dict[str, Any]:
    return build_energy_visual_proof_from_state(ctx.state)


@registry.register(
    "blockchain",
    description="Track-Blockchain four-domain block snapshot",
    schema="blockchain_projection_v1",
)
def _render_blockchain(ctx: ViewContext) -> Dict[str, Any]:
    header = build_view_header(ctx.identity, soul_suffix=ctx.soul_suffix)
    return {
        "schema": "blockchain_projection_v1",
        "header": header,
        "track_id": ctx.identity.track_id,
        "track_title": header["track_title"],
        "creator": header["creator"],
        "interaction": ctx.state.interaction.to_dict(),
        "tfps": ctx.state.tfps.to_dict(),
        "economy": ctx.state.economy.to_dict(),
        "semantic": ctx.state.soul.to_dict(),
        "triad": dict(ctx.state.triad),
        "recent_triads": list(ctx.recent_triads),
        "reducer_version": ctx.state.reducer_version,
        "as_of": ctx.state.as_of,
    }


@registry.register(
    "bundle",
    description="Full presentation bundle — core + soul layers + theme",
    schema="track_bundle_v1",
)
def _render_bundle(ctx: ViewContext) -> Dict[str, Any]:
    core = _render_core(ctx)
    raw = ctx.state.to_soul_state_dict(recent_triads=list(ctx.recent_triads))
    present = present_soul_bundle(raw, theme=ctx.theme)
    soul_vm = build_soul_view_model(_attach_identity_to_raw(ctx.identity, raw, ctx.soul_suffix))
    present["view"] = soul_vm
    present["identity"] = ctx.identity.to_dict()
    present["track_view"] = core
    return {
        "schema": "track_bundle_v1",
        "theme": ctx.theme,
        "header": core["header"],
        "identity": ctx.identity.to_dict(),
        "state": ctx.state.to_dict(),
        "view": core,
        "soul": present,
        "projections": {
            "energy": _render_energy(ctx),
            "analytics": _render_analytics(ctx),
        },
    }


@registry.register(
    "analytics",
    description="Track Analytics Frame — flat chart-ready normalization",
    schema="track_analytics_frame_v1",
)
def _render_analytics(ctx: ViewContext) -> Dict[str, Any]:
    return build_analytics_frame_from_state(ctx.state)


@registry.register(
    "charts",
    description="Chart model definitions derived from analytics frame",
    schema="track_charts_v1",
)
def _render_charts(ctx: ViewContext) -> Dict[str, Any]:
    frame = build_analytics_frame_from_state(ctx.state)
    return build_chart_series(frame)


def parse_projection_names(raw: Optional[str]) -> List[str]:
    """Comma-separated projection list; empty → core only."""
    if not raw or not str(raw).strip():
        return []
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def build_composite_view(
    ctx: ViewContext,
    projection_names: Sequence[str],
) -> Dict[str, Any]:
    """
    Multi-projection response — header once, projections keyed by name.

    Always includes ``header``; ``core`` is included when requested or when
    it is the only projection.
    """
    names = list(projection_names)
    if not names:
        names = ["core"]

    unique: List[str] = []
    for name in names:
        if name not in unique:
            unique.append(name)

    header = build_view_header(ctx.identity, soul_suffix=ctx.soul_suffix)
    projections = registry.render_many(unique, ctx)

    return {
        "schema": "track_view_composite_v1",
        "track_id": ctx.identity.track_id,
        "header": header,
        "projections": projections,
        "available": registry.names(),
    }


def resolve_view_response(
    ctx: ViewContext,
    *,
    projections_raw: Optional[str] = None,
    single: Optional[str] = None,
) -> Any:
    """
    Route helper — single projection name, composite list, or default core.
    """
    if single:
        return registry.render(single, ctx)

    names = parse_projection_names(projections_raw)
    if names:
        if len(names) == 1:
            return registry.render(names[0], ctx)
        return build_composite_view(ctx, names)

    return registry.render("core", ctx)
