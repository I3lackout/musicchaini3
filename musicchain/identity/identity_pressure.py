"""
Identity Pressure — continuous creator authenticity field.

Verification is a signal, not a permission gate. Identity Pressure grows as the
network accumulates evidence (external proofs, track history, community, internal
consistency). Economic effects (withdrawal delay, export privileges) follow smooth
curves — new creators start at zero without exclusion.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def _bar_filled(pct: float, width: int = 10) -> int:
    return max(0, min(width, int(round((pct / 100.0) * width))))


def _component_bar(pct: float, width: int = 10) -> Dict[str, Any]:
    filled = _bar_filled(pct, width)
    return {
        "pct": round(max(0.0, min(100.0, pct)), 1),
        "filled": filled,
        "empty": width - filled,
        "width": width,
    }


def score_website_proof(*, verified: bool) -> float:
    return 85.0 if verified else 0.0


def score_social_proof(*, verified: bool) -> float:
    return 75.0 if verified else 0.0


def score_community_proof(community_score: float) -> float:
    """Attestations weighted by attester influence (0–100)."""
    return round(min(100.0, max(0.0, community_score) * 22.0), 1)


def score_track_history(
    *,
    track_evidence: float,
    upload_count: int,
    listenings_total: int,
) -> float:
    """
    On-chain upload lineage + audience reception.
    Grows for MusicChain-primary creators even without external links.
    """
    upload_signal = min(40.0, upload_count * 6.0)
    listen_signal = min(25.0, math.log1p(max(0, listenings_total)) * 4.5)
    claim_signal = min(35.0, track_evidence * 0.35)
    return round(min(100.0, upload_signal + listen_signal + claim_signal), 1)


def score_internal_consistency(
    *,
    account_age_days: float,
    upload_count: int,
    listenings_total: int,
    interaction_events: int = 0,
) -> float:
    """
    Proof-of-creation on MusicChain — consistency without external platforms.
    """
    age = min(20.0, account_age_days / 9.0)
    uploads = min(35.0, upload_count * 5.0)
    listens = min(25.0, math.log1p(max(0, listenings_total)) * 3.5)
    activity = min(20.0, interaction_events * 0.5)
    return round(min(100.0, age + uploads + listens + activity), 1)


def score_fingerprint_match(*, match_confidence: Optional[float] = None) -> float:
    """Placeholder for spectral / ownership fingerprint pipeline (SoundCloud-style scan)."""
    if match_confidence is None:
        return 0.0
    return round(max(0.0, min(100.0, float(match_confidence))), 1)


def score_signature_continuity(signature_confidence: float) -> float:
    return round(max(0.0, min(100.0, signature_confidence)), 1)


def compute_identity_pressure(components: Dict[str, float]) -> float:
    """
    Weighted blend — external proofs matter, internal history matters more for
    MusicChain-native creators.
    """
    weights = {
        "website_proof": 0.12,
        "social_proof": 0.08,
        "community_proof": 0.14,
        "track_history": 0.28,
        "internal_consistency": 0.22,
        "fingerprint_match": 0.06,
        "signature_continuity": 0.10,
    }
    total_w = sum(weights.values())
    blended = sum(components.get(k, 0.0) * w for k, w in weights.items()) / total_w
    return round(min(100.0, max(0.0, blended)), 1)


def withdrawal_delay_hours(identity_pressure: float) -> float:
    """
    Trust delay — protection without exclusion.
    Piecewise curve aligned with network design targets.
    """
    p = max(0.0, min(100.0, identity_pressure))
    if p >= 80.0:
        return 0.0
    if p >= 50.0:
        return 48.0
    if p >= 20.0:
        return 168.0  # 7 days
    if p >= 5.0:
        return 336.0  # 14 days
    return 504.0  # 21 days — brand-new creators


def consensus_state(identity_pressure: float, *, disputed: bool = False) -> str:
    if disputed:
        return "DISPUTED"
    p = identity_pressure
    if p >= 80.0:
        return "TRUSTED"
    if p >= 50.0:
        return "ESTABLISHED"
    if p >= 20.0:
        return "BUILDING"
    return "EMERGING"


def trackblock_export_enabled(identity_pressure: float, *, disputed: bool = False) -> bool:
    return not disputed and identity_pressure >= 75.0


def build_authenticity_field(
    *,
    website_verified: bool,
    social_verified: bool,
    community_score: float,
    track_evidence: float,
    upload_count: int,
    listenings_total: int,
    account_age_days: float,
    signature_confidence: float,
    interaction_events: int = 0,
    fingerprint_confidence: Optional[float] = None,
    disputed: bool = False,
) -> Dict[str, Any]:
    """Full Creator Authenticity payload for API + terminal visualization."""
    components = {
        "website_proof": score_website_proof(verified=website_verified),
        "social_proof": score_social_proof(verified=social_verified),
        "community_proof": score_community_proof(community_score),
        "track_history": score_track_history(
            track_evidence=track_evidence,
            upload_count=upload_count,
            listenings_total=listenings_total,
        ),
        "internal_consistency": score_internal_consistency(
            account_age_days=account_age_days,
            upload_count=upload_count,
            listenings_total=listenings_total,
            interaction_events=interaction_events,
        ),
        "fingerprint_match": score_fingerprint_match(match_confidence=fingerprint_confidence),
        "signature_continuity": score_signature_continuity(signature_confidence),
    }
    identity_pressure = compute_identity_pressure(components)
    delay_h = withdrawal_delay_hours(identity_pressure)
    state = consensus_state(identity_pressure, disputed=disputed)
    export_ok = trackblock_export_enabled(identity_pressure, disputed=disputed)

    labels = {
        "website_proof": "Website Proof",
        "social_proof": "Social Proof",
        "community_proof": "Community Proof",
        "track_history": "Track History",
        "internal_consistency": "Internal Consistency",
        "fingerprint_match": "Fingerprint Match",
        "signature_continuity": "Signature Continuity",
    }

    bars: List[Dict[str, Any]] = []
    for key, label in labels.items():
        bar = _component_bar(components[key])
        bars.append({"key": key, "label": label, **bar})

    pressure_bar = _component_bar(identity_pressure, width=14)

    return {
        "identity_pressure": identity_pressure,
        "components": components,
        "bars": bars,
        "pressure_bar": pressure_bar,
        "withdrawal_delay_hours": delay_h,
        "withdrawal_delay_label": _format_delay(delay_h),
        "consensus_state": state,
        "trackblock_export_enabled": export_ok,
        "philosophy": (
            "Identity Pressure is a living field — evidence accumulates over time. "
            "Low pressure adds trust delay; it does not block creation or listening."
        ),
    }


def _format_delay(hours: float) -> str:
    if hours <= 0:
        return "Instant"
    if hours < 48:
        return f"{int(hours)}h"
    days = hours / 24.0
    if days < 2:
        return f"{int(hours)}h"
    return f"{int(round(days))}d"


def network_identity_pressure_pct(pressures: List[float]) -> float:
    if not pressures:
        return 0.0
    return round(sum(pressures) / len(pressures), 1)
