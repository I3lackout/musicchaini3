"""
Three-ledger economic accounting.

Layer 1 — Runtime TFPS (playback): listens, playtime, engagement, McCC flow, playback fuel.
Layer 2 — Creation (upload): FUEL↓ / GAS↑ genesis cost, creator attribution at upload.
Layer 3 — Settlement (chain): burn/sink, redistribution, equilibrium correction.

Upload events NEVER consume runtime TFPS fuel; they only touch the creation ledger.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Mapping, Optional


class EconomicLayer(str, Enum):
    RUNTIME_TFPS = "runtime_tfps"
    CREATION = "creation"
    SETTLEMENT = "settlement"


LAYER_LABELS: Dict[EconomicLayer, str] = {
    EconomicLayer.RUNTIME_TFPS: "Runtime TFPS",
    EconomicLayer.CREATION: "Creation Ledger",
    EconomicLayer.SETTLEMENT: "Chain Settlement",
}

# MusicChainLog.reason → layer
_REASON_LAYER: Dict[str, EconomicLayer] = {
    "listen": EconomicLayer.RUNTIME_TFPS,
    "interaction": EconomicLayer.RUNTIME_TFPS,
    "track_upload": EconomicLayer.CREATION,
    "pinteraction": EconomicLayer.RUNTIME_TFPS,
    "daily_claim": EconomicLayer.SETTLEMENT,
    "generation_claim": EconomicLayer.SETTLEMENT,
    "claim_reward_daily": EconomicLayer.SETTLEMENT,
    "claim_reward_generation": EconomicLayer.SETTLEMENT,
    "claim_reward_both": EconomicLayer.SETTLEMENT,
}

# TransactionModel.tx_type → layer
_TX_LAYER: Dict[str, EconomicLayer] = {
    "track_upload": EconomicLayer.CREATION,
    "listen_summary": EconomicLayer.RUNTIME_TFPS,
    "listen_listener": EconomicLayer.RUNTIME_TFPS,
    "listen_creator": EconomicLayer.RUNTIME_TFPS,
    "listen_chain": EconomicLayer.SETTLEMENT,
    "listen_triad": EconomicLayer.RUNTIME_TFPS,
    "shop": EconomicLayer.SETTLEMENT,
}


def classify_musicchain_reason(reason: Optional[str]) -> EconomicLayer:
    if not reason:
        return EconomicLayer.RUNTIME_TFPS
    key = str(reason).strip().lower()
    if key in _REASON_LAYER:
        return _REASON_LAYER[key]
    if key.startswith("burned_tinteraction"):
        return EconomicLayer.RUNTIME_TFPS
    if key.startswith("live_session"):
        return EconomicLayer.RUNTIME_TFPS
    if key.startswith("claim"):
        return EconomicLayer.SETTLEMENT
    return EconomicLayer.RUNTIME_TFPS


def classify_tx_type(tx_type: Optional[str]) -> EconomicLayer:
    if not tx_type:
        return EconomicLayer.RUNTIME_TFPS
    key = str(tx_type).strip().lower()
    return _TX_LAYER.get(key, EconomicLayer.RUNTIME_TFPS)


def _f(daily: Mapping[str, Any], key: str) -> float:
    return float(daily.get(key) or 0.0)


def _i(daily: Mapping[str, Any], key: str) -> int:
    return int(daily.get(key) or 0)


def empty_layer_totals() -> Dict[str, Dict[str, Any]]:
    blank = {
        "fuel": 0.0,
        "gas": 0.0,
        "mccc": 0.0,
        "itc": 0.0,
    }
    return {
        EconomicLayer.RUNTIME_TFPS.value: {
            **blank,
            "label": LAYER_LABELS[EconomicLayer.RUNTIME_TFPS],
            "listenings": 0,
            "playtime": 0.0,
            "interactions": 0,
        },
        EconomicLayer.CREATION.value: {
            **blank,
            "label": LAYER_LABELS[EconomicLayer.CREATION],
            "uploads": 0,
        },
        EconomicLayer.SETTLEMENT.value: {
            **blank,
            "label": LAYER_LABELS[EconomicLayer.SETTLEMENT],
            "claims": 0,
            "shop_purchases": 0,
            "chain_mccc": 0.0,
            "chain_fuel": 0.0,
            "chain_gas": 0.0,
        },
    }


def split_daily_aggregate_layers(daily: Mapping[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    Split canonical aggregate_daily_data() output into three ledgers.

    Combined totals (daily['fuel'], etc.) remain the full rollup for backward compatibility.
    Runtime excludes upload (tracks_*) so TFPS / behavioral stats stay clean.
    """
    creation_fuel = _f(daily, "tracks_fuel")
    creation_gas = _f(daily, "tracks_gas")
    creation_mccc = _f(daily, "tracks_mccc")

    runtime_fuel = (
        _f(daily, "listens_fuel")
        + _f(daily, "interactions_fuel")
        + _f(daily, "live_fuel")
        + _f(daily, "tia_fuel")
        + _f(daily, "pia_fuel")
        + _f(daily, "aia_fuel")
        + _f(daily, "ad_fuel")
    )
    runtime_gas = (
        _f(daily, "listens_gas")
        + _f(daily, "interactions_gas")
        + _f(daily, "live_gas")
        + _f(daily, "tia_gas")
        + _f(daily, "pia_gas")
        + _f(daily, "aia_gas")
        + _f(daily, "ad_gas")
    )
    runtime_mccc = (
        _f(daily, "listens_mccc")
        + _f(daily, "interactions_mccc")
        + _f(daily, "live_mccc")
        + _f(daily, "tia_mccc")
        + _f(daily, "pia_mccc")
        + _f(daily, "aia_mccc")
        + _f(daily, "ad_mccc")
    )
    runtime_itc = (
        _f(daily, "listens_itc")
        + _f(daily, "interactions_itc")
        + _f(daily, "live_itc")
        + _f(daily, "tia_itc")
        + _f(daily, "pia_itc")
    )

    settlement_fuel = (
        _f(daily, "claims_fuel")
        + _f(daily, "shop_fuel")
        + _f(daily, "generation_chain_fuel")
    )
    settlement_gas = (
        _f(daily, "claims_gas")
        + _f(daily, "shop_gas")
        + _f(daily, "generation_chain_gas")
    )
    settlement_mccc = (
        _f(daily, "claims_mccc")
        + _f(daily, "shop_mccc")
        + _f(daily, "generation_chain_mccc")
    )
    settlement_itc = _f(daily, "claims_itc")

    combined_fuel = _f(daily, "fuel")
    combined_gas = _f(daily, "gas")
    combined_mccc = _f(daily, "mccc")

    return {
        EconomicLayer.RUNTIME_TFPS.value: {
            "label": LAYER_LABELS[EconomicLayer.RUNTIME_TFPS],
            "listenings": _i(daily, "listens_music") or _i(daily, "listens"),
            "playtime": _f(daily, "playtime_tracks"),
            "interactions": _i(daily, "interactions"),
            "fuel": round(runtime_fuel, 12),
            "gas": round(runtime_gas, 12),
            "mccc": round(runtime_mccc, 12),
            "itc": round(runtime_itc, 10),
            "tagline": "Playback field — listens, playtime, engagement",
        },
        EconomicLayer.CREATION.value: {
            "label": LAYER_LABELS[EconomicLayer.CREATION],
            "uploads": _i(daily, "tracks"),
            "fuel": round(creation_fuel, 12),
            "gas": round(creation_gas, 12),
            "mccc": round(creation_mccc, 12),
            "itc": round(_f(daily, "tracks_itc"), 10),
            "tagline": "Origin layer — upload FUEL↓ / GAS↑ (never runtime TFPS)",
        },
        EconomicLayer.SETTLEMENT.value: {
            "label": LAYER_LABELS[EconomicLayer.SETTLEMENT],
            "claims": _i(daily, "claims"),
            "shop_purchases": _i(daily, "shop_purchases"),
            "chain_mccc": round(_f(daily, "generation_chain_mccc"), 12),
            "chain_fuel": round(_f(daily, "generation_chain_fuel"), 12),
            "chain_gas": round(_f(daily, "generation_chain_gas"), 12),
            "fuel": round(settlement_fuel, 12),
            "gas": round(settlement_gas, 12),
            "mccc": round(settlement_mccc, 12),
            "itc": round(settlement_itc, 10),
            "tagline": "Aggregation — chain sink, claims, redistribution",
        },
        "combined": {
            "fuel": round(combined_fuel, 12),
            "gas": round(combined_gas, 12),
            "mccc": round(combined_mccc, 12),
            "itc": round(_f(daily, "itc"), 10),
            "playtime": _f(daily, "playtime"),
        },
        "invariant": {
            "upload_isolated": True,
            "runtime_excludes_upload_fuel": True,
            "note": "UPLOAD → creation only · PLAYBACK → runtime · chain/claims → settlement",
        },
    }
