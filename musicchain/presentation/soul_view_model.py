"""
Soul View Model — structured UI data derived from raw Soul API.

Pure projection: no emoji, no HTML, no reducer access.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _field_theme_hints(tfps: Mapping[str, Any]) -> Dict[str, Any]:
    """TFPS-aware presentation hints (theme layer reads these; not stored in state)."""
    field = str(tfps.get("field_state") or "").lower().replace(" ", "_")
    label = str(tfps.get("field_state_label") or "")

    if "memory" in field or "memory" in label.lower():
        return {
            "field_state": field or "memory_dominated",
            "badge_key": "memory_dominated",
            "glow": "cyan",
            "intensity": 0.9,
        }
    if "expand" in field or "expand" in label.lower():
        return {
            "field_state": field or "expanding",
            "badge_key": "expanding",
            "glow": "purple",
            "intensity": 0.6,
        }
    if "saturat" in field or "saturat" in label.lower():
        return {
            "field_state": field or "saturated",
            "badge_key": "saturated",
            "glow": "orange",
            "intensity": 0.75,
        }
    if "balanced" in field or "balanced" in label.lower():
        return {
            "field_state": field or "balanced",
            "badge_key": "balanced",
            "glow": "green",
            "intensity": 0.5,
        }
    return {
        "field_state": field or "unknown",
        "badge_key": "default",
        "glow": "neutral",
        "intensity": 0.4,
    }


def build_soul_view_model(raw: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Raw Soul API → structured view model for UI components.

    Numbers stay numeric; labels stay semantic strings.
    """
    tfps = dict(raw.get("tfps") or {})
    unified = dict(raw.get("unified_labels") or {})
    metrics = dict(raw.get("triad_metrics") or {})
    genome = dict(raw.get("genome") or {})

    stabilizer = float(
        unified.get("stabilizer")
        or metrics.get("avg_stabilizer")
        or 0
    )
    density_pct = int(raw.get("triad_density_pct") or 0)

    return {
        "schema": "soul_view_v1",
        "track_id": raw.get("track_id"),
        "track_code": raw.get("track_code")
        or (raw.get("identity") or {}).get("code")
        or "",
        "display_title": raw.get("display_title")
        or (raw.get("identity") or {}).get("title")
        or "",
        "creator": raw.get("creator") or (raw.get("identity") or {}).get("creator") or "",
        "reducer_version": raw.get("reducer_version"),
        "as_of": raw.get("as_of"),
        "label": unified.get("field") or tfps.get("field_state_label") or "",
        "heat": unified.get("heat") or tfps.get("heat_badge") or "",
        "evolution": raw.get("evolution") or unified.get("evolution") or "Seed",
        "bars": {
            "triad_density": _clamp01(density_pct / 100.0),
            "triad_density_pct": density_pct,
            "stabilizer": _clamp01(stabilizer),
            "genome_axes": dict(genome),
        },
        "fragments": list(raw.get("fragments") or []),
        "genome": dict(genome),
        "tfps": {
            "field_state": tfps.get("field_state"),
            "field_state_label": tfps.get("field_state_label"),
            "heat_badge": tfps.get("heat_badge"),
            "momentum_display": tfps.get("momentum_display"),
            "pressure_final": tfps.get("pressure_final"),
        },
        "metrics": dict(metrics),
        "theme_hints": _field_theme_hints(tfps),
        "recent_triads": list(raw.get("recent_triads") or []),
    }
