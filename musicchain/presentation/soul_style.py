"""
Soul Presentation — themed formatting DSL over view model / raw soul.

Never writes back to state store or reducer.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Mapping, Optional

from musicchain.presentation.soul_view_model import build_soul_view_model

ThemeFn = Callable[[Mapping[str, Any]], Dict[str, Any]]

_GENOME_ICONS: Dict[str, str] = {
    "love": "❤️",
    "energy": "⚡",
    "flow": "🌊",
    "hype": "🔥",
    "community": "🌐",
}

_EVOLUTION_EMOJI: Dict[str, str] = {
    "Seed": "🌱 Seed",
    "Rising": "📈 Rising",
    "Stable": "⚖️ Stable",
    "Falling": "📉 Falling",
    "Transcendent": "✨ Transcendent",
}

_FIELD_BADGES: Dict[str, str] = {
    "memory_dominated": "🧠 Memory Heavy",
    "expanding": "🌌 Expanding",
    "saturated": "🔥 Saturated",
    "balanced": "⚖️ Balanced",
    "default": "🌐 Field",
}

_GENOME_TERMINAL: Dict[str, str] = {
    "love": "LOV",
    "energy": "NRG",
    "flow": "FLW",
    "hype": "HYP",
    "community": "COM",
}


def _format_genome(
    genome: Mapping[str, Any],
    *,
    prefix_map: Mapping[str, str],
    suffix: str = "",
) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for key, value in genome.items():
        prefix = prefix_map.get(key, key.upper()[:3])
        out[key] = f"{prefix} {value}{suffix}".strip()
    return out


def _present_emoji(view: Mapping[str, Any]) -> Dict[str, Any]:
    genome = view.get("genome") or {}
    bars = view.get("bars") or {}
    hints = view.get("theme_hints") or {}
    badge_key = hints.get("badge_key") or "default"
    stabilizer = float(bars.get("stabilizer") or 0)
    density_pct = int(bars.get("triad_density_pct") or 0)
    filled = min(10, max(0, density_pct // 10))

    return {
        "schema": "soul_present_v1",
        "theme": "emoji",
        "title": "🔺 Track Soul",
        "label": view.get("label") or "",
        "heat": view.get("heat") or "",
        "evolution": _EVOLUTION_EMOJI.get(
            str(view.get("evolution") or ""),
            str(view.get("evolution") or ""),
        ),
        "genome": {
            k: f"{_GENOME_ICONS.get(k, '•')} {v}"
            for k, v in genome.items()
        },
        "fragments": [
            f"✨ {str(f).replace('_', ' ').title()}" for f in (view.get("fragments") or [])
        ],
        "stabilizer": f"🧱 Stabilizer {stabilizer * 100:.0f}%",
        "triad_density": f"{density_pct}% " + ("█" * filled + "░" * (10 - filled)),
        "field": {
            "badge": _FIELD_BADGES.get(badge_key, _FIELD_BADGES["default"]),
            "glow": hints.get("glow") or "neutral",
            "intensity": hints.get("intensity") or 0.4,
        },
        "metrics_line": (
            f"Triads {view.get('metrics', {}).get('triad_count', 0)} · "
            f"listeners {view.get('metrics', {}).get('unique_listeners', 0)}"
        ),
    }


def _present_minimal(view: Mapping[str, Any]) -> Dict[str, Any]:
    bars = view.get("bars") or {}
    stabilizer = float(bars.get("stabilizer") or 0)
    return {
        "schema": "soul_present_v1",
        "theme": "minimal",
        "title": "Track Soul",
        "label": view.get("label") or "",
        "heat": view.get("heat") or "",
        "evolution": str(view.get("evolution") or ""),
        "genome": {k: str(v) for k, v in (view.get("genome") or {}).items()},
        "fragments": [str(f) for f in (view.get("fragments") or [])],
        "stabilizer": f"{stabilizer:.2f}",
        "triad_density": f"{int(bars.get('triad_density_pct') or 0)}%",
        "field": {
            "badge": view.get("label") or "",
            "glow": (view.get("theme_hints") or {}).get("glow") or "neutral",
            "intensity": (view.get("theme_hints") or {}).get("intensity") or 0.4,
        },
    }


def _present_terminal(view: Mapping[str, Any]) -> Dict[str, Any]:
    genome = view.get("genome") or {}
    bars = view.get("bars") or {}
    hints = view.get("theme_hints") or {}
    stabilizer = float(bars.get("stabilizer") or 0)
    return {
        "schema": "soul_present_v1",
        "theme": "terminal",
        "title": "[SOUL]",
        "label": f"FIELD::{view.get('label') or 'NULL'}",
        "heat": f"HEAT::{view.get('heat') or 'NULL'}",
        "evolution": f"EVO::{view.get('evolution') or 'Seed'}",
        "genome": _format_genome(genome, prefix_map=_GENOME_TERMINAL),
        "fragments": [f"FRAG::{f}" for f in (view.get("fragments") or [])],
        "stabilizer": f"STAB::{stabilizer:.4f}",
        "triad_density": f"DEN::{int(bars.get('triad_density_pct') or 0)}%",
        "field": {
            "badge": f"TFPS::{hints.get('field_state') or 'unknown'}",
            "glow": hints.get("glow") or "neutral",
            "intensity": hints.get("intensity") or 0.4,
        },
    }


_THEMES: Dict[str, ThemeFn] = {
    "emoji": _present_emoji,
    "minimal": _present_minimal,
    "terminal": _present_terminal,
}


def list_soul_themes() -> list[str]:
    return sorted(_THEMES.keys())


def present_soul(
    raw: Mapping[str, Any],
    *,
    theme: str = "emoji",
    view: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Raw soul (+ optional prebuilt view) → themed presentation dict."""
    vm = dict(view) if view is not None else build_soul_view_model(raw)
    fn = _THEMES.get(theme) or _THEMES["emoji"]
    presented = fn(vm)
    presented["track_id"] = vm.get("track_id")
    presented["track_code"] = vm.get("track_code") or ""
    presented["display_title"] = vm.get("display_title") or ""
    presented["track_title"] = vm.get("track_code") or ""
    return presented


def present_soul_bundle(
    raw: Mapping[str, Any],
    *,
    theme: str = "emoji",
) -> Dict[str, Any]:
    """All three layers for clients that want raw + view + present in one response."""
    view = build_soul_view_model(raw)
    return {
        "schema": "soul_bundle_v1",
        "theme": theme,
        "raw": dict(raw),
        "view": view,
        "present": present_soul(raw, theme=theme, view=view),
    }
