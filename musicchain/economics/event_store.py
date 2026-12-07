"""
Append-only economic layer event store + materialized layer totals.

Write paths: upload, listen_triad (activist/creator runtime + chain settlement), claims.
Read path: aggregate [start, end) → layer_ledgers (replaces bucket inference when events exist).
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from musicchain.economics.layer_ledger import (
    EconomicLayer,
    LAYER_LABELS,
    empty_layer_totals,
    split_daily_aggregate_layers,
)

logger = logging.getLogger(__name__)


def _leg_event_id(base: str, leg: str) -> str:
    """Deterministic 36-char id for idempotent triad leg rows."""
    return hashlib.sha256(f"{base}:{leg}".encode()).hexdigest()[:36]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _layer_value(layer: EconomicLayer | str) -> str:
    return layer.value if isinstance(layer, EconomicLayer) else str(layer)


def _normalize_bounds(start, end) -> tuple[datetime, datetime]:
    def _to_aware(dt):
        if dt is None:
            return _utc_now()
        if getattr(dt, "tzinfo", None) is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt

    return _to_aware(start), _to_aware(end)


def record_economic_layer_event(
    session,
    *,
    event_id: str,
    economic_layer: EconomicLayer | str,
    source_type: str,
    fuel_delta: float = 0.0,
    gas_delta: float = 0.0,
    mccc_delta: float = 0.0,
    itc_delta: float = 0.0,
    track_id: Optional[int] = None,
    user_id: Optional[int] = None,
    source_id: Optional[str] = None,
    payload: Optional[Mapping[str, Any]] = None,
    committed_at: Optional[datetime] = None,
) -> bool:
    """Idempotent append (merge on event_id). Best-effort if table missing."""
    try:
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        when = committed_at or _utc_now()
        if getattr(when, "tzinfo", None) is None:
            when = when.replace(tzinfo=timezone.utc)

        row = EconomicLayerEventRow(
            event_id=str(event_id),
            economic_layer=_layer_value(economic_layer),
            source_type=str(source_type),
            source_id=str(source_id) if source_id is not None else None,
            track_id=int(track_id) if track_id is not None else None,
            user_id=int(user_id) if user_id is not None else None,
            fuel_delta=float(fuel_delta or 0.0),
            gas_delta=float(gas_delta or 0.0),
            mccc_delta=float(mccc_delta or 0.0),
            itc_delta=float(itc_delta or 0.0),
            payload=dict(payload or {}),
            committed_at=when,
        )
        if hasattr(session, "begin_nested"):
            with session.begin_nested():
                session.merge(row)
                session.flush()
        else:
            session.merge(row)
            session.flush()
        return True
    except SQLAlchemyError as exc:
        logger.warning("economic_layer_events write skipped: %s", exc)
        return False
    except Exception as exc:
        logger.debug("economic_layer_events table not ready: %s", exc)
        return False


def emit_upload_layer_event(
    session,
    *,
    user_id: int,
    track_id: int,
    fuel_delta: float,
    gas_delta: float,
    mccc_delta: float = 0.0,
    tier: str = "",
    source_id: Optional[str] = None,
    committed_at: Optional[datetime] = None,
) -> bool:
    eid = source_id or f"upload:{track_id}:{user_id}"
    if len(eid) > 36:
        eid = hashlib.sha256(eid.encode()).hexdigest()[:36]
    return record_economic_layer_event(
        session,
        event_id=eid,
        economic_layer=EconomicLayer.CREATION,
        source_type="track_upload",
        source_id=str(track_id),
        track_id=int(track_id),
        user_id=int(user_id),
        fuel_delta=float(fuel_delta),
        gas_delta=float(gas_delta),
        mccc_delta=float(mccc_delta),
        payload={"tier": tier, "track_id": int(track_id)},
        committed_at=committed_at,
    )


def emit_listen_triad_layer_events(
    session,
    commit,
    rewards_flat: Mapping[str, float],
    *,
    committed_at: Optional[datetime] = None,
) -> dict[str, bool]:
    """Emit activist+creator (runtime) and chain (settlement) legs for one listen commit."""
    triad = commit.triad
    base = str(commit.event_id)
    when = committed_at or _utc_now()
    common = {
        "triad_event_id": base,
        "track_id": int(triad.track_id),
        "listener_id": int(triad.listener_id),
        "creator_id": int(triad.creator_id),
        "seconds": float(triad.seconds),
    }

    activist_ok = record_economic_layer_event(
        session,
        event_id=_leg_event_id(base, "activist"),
        economic_layer=EconomicLayer.RUNTIME_TFPS,
        source_type="listen_listener",
        source_id=base,
        track_id=int(triad.track_id),
        user_id=int(triad.listener_id),
        fuel_delta=float(rewards_flat.get("listener_fuel") or 0),
        gas_delta=float(rewards_flat.get("listener_gas") or 0),
        mccc_delta=float(rewards_flat.get("listener_mccc") or 0),
        payload={**common, "leg": "activist"},
        committed_at=when,
    )
    creator_ok = record_economic_layer_event(
        session,
        event_id=_leg_event_id(base, "creator"),
        economic_layer=EconomicLayer.RUNTIME_TFPS,
        source_type="listen_creator",
        source_id=base,
        track_id=int(triad.track_id),
        user_id=int(triad.creator_id),
        fuel_delta=float(rewards_flat.get("creator_fuel") or 0),
        gas_delta=float(rewards_flat.get("creator_gas") or 0),
        mccc_delta=float(rewards_flat.get("creator_mccc") or 0),
        payload={**common, "leg": "creator"},
        committed_at=when,
    )
    chain_ok = record_economic_layer_event(
        session,
        event_id=_leg_event_id(base, "chain"),
        economic_layer=EconomicLayer.SETTLEMENT,
        source_type="listen_chain",
        source_id=base,
        track_id=int(triad.track_id),
        fuel_delta=float(rewards_flat.get("chain_fuel") or 0),
        gas_delta=float(rewards_flat.get("chain_gas") or 0),
        mccc_delta=float(rewards_flat.get("chain_mccc") or 0),
        payload={**common, "leg": "bridge"},
        committed_at=when,
    )
    return {"activist": activist_ok, "creator": creator_ok, "chain": chain_ok}


def emit_claim_layer_event(
    session,
    *,
    user_id: int,
    block_id: int,
    fuel_delta: float,
    gas_delta: float,
    mccc_delta: float,
    itc_delta: float = 0.0,
    reason: str,
    daily_claimed: bool = False,
    generation_claimed: bool = False,
    committed_at: Optional[datetime] = None,
) -> bool:
    return record_economic_layer_event(
        session,
        event_id=f"claim:{block_id}",
        economic_layer=EconomicLayer.SETTLEMENT,
        source_type=reason,
        source_id=str(block_id),
        user_id=int(user_id),
        fuel_delta=float(fuel_delta),
        gas_delta=float(gas_delta),
        mccc_delta=float(mccc_delta),
        itc_delta=float(itc_delta),
        payload={
            "daily_claimed": bool(daily_claimed),
            "generation_claimed": bool(generation_claimed),
        },
        committed_at=committed_at,
    )


def count_events_between(session, start, end) -> int:
    try:
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        start, end = _normalize_bounds(start, end)
        return int(
            session.query(func.count(EconomicLayerEventRow.event_id))
            .filter(
                EconomicLayerEventRow.committed_at >= start,
                EconomicLayerEventRow.committed_at < end,
            )
            .scalar()
            or 0
        )
    except Exception:
        return 0


def materialize_layer_ledgers_from_events(
    session,
    start,
    end,
    *,
    daily_context: Optional[Mapping[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Sum economic_layer_events in [start, end) into three ledgers.
    Returns None if table unavailable or no rows (caller should fall back).
    """
    try:
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        start, end = _normalize_bounds(start, end)
        rows = (
            session.query(
                EconomicLayerEventRow.economic_layer,
                EconomicLayerEventRow.source_type,
                func.coalesce(func.sum(EconomicLayerEventRow.fuel_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.gas_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.mccc_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.itc_delta), 0),
                func.count(EconomicLayerEventRow.event_id),
            )
            .filter(
                EconomicLayerEventRow.committed_at >= start,
                EconomicLayerEventRow.committed_at < end,
            )
            .group_by(
                EconomicLayerEventRow.economic_layer,
                EconomicLayerEventRow.source_type,
            )
            .all()
        )
        if not rows:
            return None

        totals = empty_layer_totals()
        chain_mccc = chain_fuel = chain_gas = 0.0
        uploads = claims = 0
        listen_seconds = 0.0
        listen_count = 0

        for layer, source_type, sf, sg, sm, si, cnt in rows:
            layer_key = str(layer)
            if layer_key not in totals:
                continue
            totals[layer_key]["fuel"] += float(sf)
            totals[layer_key]["gas"] += float(sg)
            totals[layer_key]["mccc"] += float(sm)
            totals[layer_key]["itc"] += float(si)

            st = str(source_type)
            if st == "track_upload":
                uploads += int(cnt)
            if st.startswith("claim_reward"):
                claims += int(cnt)
            if st == "listen_chain":
                chain_mccc += float(sm)
                chain_fuel += float(sf)
                chain_gas += float(sg)
            if st == "listen_listener":
                listen_count += int(cnt)

        # Playtime from listener-leg payloads
        listen_rows = (
            session.query(EconomicLayerEventRow.payload)
            .filter(
                EconomicLayerEventRow.committed_at >= start,
                EconomicLayerEventRow.committed_at < end,
                EconomicLayerEventRow.source_type == "listen_listener",
            )
            .all()
        )
        for (payload,) in listen_rows:
            if isinstance(payload, dict):
                listen_seconds += float(payload.get("seconds") or 0)

        ctx = dict(daily_context or {})
        runtime = totals[EconomicLayer.RUNTIME_TFPS.value]
        creation = totals[EconomicLayer.CREATION.value]
        settlement = totals[EconomicLayer.SETTLEMENT.value]

        for key in ("fuel", "gas", "mccc", "itc"):
            runtime[key] = round(runtime[key], 12 if key != "itc" else 10)
            creation[key] = round(creation[key], 12 if key != "itc" else 10)
            settlement[key] = round(settlement[key], 12 if key != "itc" else 10)

        runtime["listenings"] = listen_count or int(ctx.get("listens_music") or ctx.get("listens") or 0)
        runtime["playtime"] = round(
            listen_seconds or float(ctx.get("playtime_tracks") or ctx.get("playtime") or 0),
            2,
        )
        runtime["interactions"] = int(ctx.get("interactions") or 0)
        runtime["tagline"] = "Playback field — event-sourced runtime legs"

        creation["uploads"] = uploads or int(ctx.get("tracks") or 0)
        creation["tagline"] = "Origin layer — upload FUEL↓ / GAS↑ (event-sourced)"

        settlement["claims"] = claims or int(ctx.get("claims") or 0)
        settlement["shop_purchases"] = int(ctx.get("shop_purchases") or 0)
        settlement["chain_mccc"] = round(chain_mccc, 12)
        settlement["chain_fuel"] = round(chain_fuel, 12)
        settlement["chain_gas"] = round(chain_gas, 12)
        settlement["tagline"] = "Aggregation — chain sink + claims (event-sourced)"

        combined_fuel = runtime["fuel"] + creation["fuel"] + settlement["fuel"]
        combined_gas = runtime["gas"] + creation["gas"] + settlement["gas"]
        combined_mccc = runtime["mccc"] + creation["mccc"] + settlement["mccc"]

        return {
            **totals,
            "combined": {
                "fuel": round(combined_fuel, 12),
                "gas": round(combined_gas, 12),
                "mccc": round(combined_mccc, 12),
                "itc": round(
                    runtime["itc"] + creation["itc"] + settlement["itc"],
                    10,
                ),
                "playtime": runtime["playtime"],
            },
            "invariant": {
                "upload_isolated": True,
                "runtime_excludes_upload_fuel": True,
                "source": "economic_layer_events",
                "event_count": sum(int(r[-1]) for r in rows),
                "note": "Materialized from append-only economic_layer_events",
            },
        }
    except Exception as exc:
        logger.debug("layer event materialize skipped: %s", exc)
        return None


def resolve_layer_ledgers(
    session,
    start,
    end,
    daily: Mapping[str, Any],
) -> Dict[str, Any]:
    """Prefer event-sourced layers; fall back to bucket split from daily aggregate."""
    materialized = materialize_layer_ledgers_from_events(
        session,
        start,
        end,
        daily_context=daily,
    )
    if materialized is not None:
        return materialized
    layers = split_daily_aggregate_layers(daily)
    layers.setdefault("invariant", {})["source"] = "daily_buckets"
    return layers
