"""Protocol Digital Twin — project network economics from live baselines."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from datetime_utils import today_berlin
from sqlalchemy import func

from musicchain.economics.ethereum_settlement import (
    SETTLEMENT_EPOCH_DAYS,
    epoch_bounds,
    epoch_index_for_day,
)

IX3_ACTIVIST_CHUNK_TARGET = 13000
IX3_ARTIST_CHUNK_TARGET = 31000
IX3_CHAIN_CHUNK_TARGET = 103000
ITC_SUBBLOCKS_PER_BLOCK = 30
ITC_BLOCKS_PER_MAIN_BLOCK = 13
ITC_PER_MAIN_BLOCK = 13

# Baseline telemetry quality — weak sources must not infer huge per-user rates.
TRUSTED_EVENT_SOURCES = frozenset(
    {
        "ix3_chunks_30d",
        "ix3_chunks_lifetime",
        "main_blocks_30d",
        "consensus_events_30d",
    }
)
MAX_INFERRED_INTERACTIONS_PER_USER = 12.0
DEFAULT_INTERACTIONS_PER_USER = 1.5


@dataclass
class ScenarioInput:
    users: int
    listening_minutes_per_day: float
    interactions_per_user_per_day: float
    tracks_per_day: float = 0.0
    creators_per_day: float = 0.0
    horizon_days: int = 31
    holder_itc: float = 0.0


def _f(value) -> float:
    try:
        return float(Decimal(str(value or 0)))
    except Exception:
        return 0.0


def _synthetic_daily_events(scenario: ScenarioInput) -> float:
    """Model-driven event rate when live chunk telemetry is sparse or zero."""
    listen_boost = 0.75 + min(float(scenario.listening_minutes_per_day or 45) / 120.0, 1.25)
    tracks_boost = 1.0 + min(float(scenario.tracks_per_day or 0) / 500.0, 0.15)
    creators_boost = 1.0 + min(float(scenario.creators_per_day or 0) / 100.0, 0.1)
    return (
        max(1, int(scenario.users or 1))
        * max(0.1, float(scenario.interactions_per_user_per_day or 1.0))
        * listen_boost
        * tracks_boost
        * creators_boost
    )


def _estimate_daily_events_from_blocks(main_blocks_30: int) -> float:
    """Inverse of the chain-lane bottleneck in simulate_scenario (when chain is limiting)."""
    if main_blocks_30 <= 0:
        return 0.0
    daily_main = main_blocks_30 / 30.0
    daily_i3 = daily_main * ITC_BLOCKS_PER_MAIN_BLOCK
    chain_share = 0.28
    pipeline_efficiency = 0.92
    # daily_i3 ≈ (daily_events * chain_share / IX3_CHAIN_CHUNK_TARGET) * pipeline_efficiency
    return daily_i3 * IX3_CHAIN_CHUNK_TARGET / max(chain_share * pipeline_efficiency, 1e-9)


def _infer_interactions_per_user(
    daily_events: float,
    users: int,
    *,
    events_source: str | None,
) -> float:
    """Derive per-user interaction rate without letting tracker noise explode ITC."""
    if users <= 0 or daily_events <= 0:
        return DEFAULT_INTERACTIONS_PER_USER
    raw = daily_events / users
    if events_source in TRUSTED_EVENT_SOURCES:
        return min(MAX_INFERRED_INTERACTIONS_PER_USER, raw)
    # Tracker / synthetic fallbacks: cap aggressively (lifetime counters are not daily rates).
    return min(3.0, max(DEFAULT_INTERACTIONS_PER_USER, raw * 0.15))


def _empirical_daily_itc(main_blocks_30: int) -> float:
    """Observed ITC mint rate from main-block production (13 ITC per main block)."""
    if main_blocks_30 <= 0:
        return 0.0
    return (main_blocks_30 / 30.0) * ITC_PER_MAIN_BLOCK


def collect_live_baseline(session) -> dict[str, Any]:
    from blockchain_models import MusicChain, Track, User
    from hybrid_bridge_models import IX3ChunkRecord, IX3ChunkTracker, IX3ConsensusEvent
    from i3_blockchain_pipeline import I3Block, I3MainBlock
    from musicchain.models.economic_history_store import ITCBirthCertificate

    now = datetime.utcnow()
    since_30 = now - timedelta(days=30)
    since_7 = now - timedelta(days=7)

    users = int(session.query(func.count(User.id)).scalar() or 0)
    tracks = int(session.query(func.count(Track.id)).scalar() or 0)
    creators = int(
        session.query(func.count(func.distinct(Track.user_id)))
        .filter(Track.user_id.isnot(None))
        .scalar()
        or 0
    )

    chunks_30 = (
        session.query(
            func.coalesce(func.sum(IX3ChunkRecord.event_count), 0),
            func.count(IX3ChunkRecord.id),
        )
        .filter(IX3ChunkRecord.created_at >= since_30)
        .first()
    )
    events_30 = int(chunks_30[0] or 0)
    chunk_rows_30 = int(chunks_30[1] or 0)
    daily_events = events_30 / 30.0 if events_30 else 0.0
    daily_chunks = chunk_rows_30 / 30.0 if chunk_rows_30 else 0.0
    events_source = "ix3_chunks_30d" if daily_events > 0 else None

    if daily_events <= 0:
        totals_all = (
            session.query(
                func.coalesce(func.sum(IX3ChunkRecord.event_count), 0),
                func.min(IX3ChunkRecord.created_at),
            )
            .first()
        )
        all_events = int(totals_all[0] or 0)
        oldest = totals_all[1]
        if all_events > 0 and oldest:
            span_days = max(1.0, (now - oldest).total_seconds() / 86400.0)
            daily_events = all_events / span_days
            events_source = "ix3_chunks_lifetime"

    if daily_events <= 0:
        # Only in-flight counters — chunks_completed is lifetime, not last-7-days.
        inflight = int(
            session.query(func.coalesce(func.sum(IX3ChunkTracker.current_count), 0)).scalar() or 0
        )
        if inflight > 0:
            daily_events = float(inflight)
            if users > 0:
                daily_events = min(daily_events, users * 40.0)
            events_source = "ix3_chunk_tracker_inflight"

    main_blocks_30 = int(
        session.query(func.count(I3MainBlock.id))
        .filter(I3MainBlock.created_at >= since_30)
        .scalar()
        or 0
    )
    if daily_events <= 0 and main_blocks_30 > 0:
        daily_events = _estimate_daily_events_from_blocks(main_blocks_30)
        events_source = "main_blocks_30d"

    if daily_events <= 0:
        consensus_30 = int(
            session.query(func.count(IX3ConsensusEvent.id))
            .filter(IX3ConsensusEvent.created_at >= since_30)
            .scalar()
            or 0
        )
        if consensus_30 > 0:
            daily_events = consensus_30 / 30.0
            events_source = "consensus_events_30d"

    i3_blocks_total = int(session.query(func.count(I3Block.id)).scalar() or 0)
    main_blocks_total = int(session.query(func.count(I3MainBlock.id)).scalar() or 0)
    certificates = int(session.query(func.count(ITCBirthCertificate.id)).scalar() or 0)

    treasury = session.query(MusicChain).first()
    treasury_itc = _f(getattr(treasury, "musicchain_balance_itc", 0) if treasury else 0)
    treasury_mccc = _f(getattr(treasury, "musicchain_balance_mccc", 0) if treasury else 0)
    treasury_fuel = _f(getattr(treasury, "musicchain_balance_fuel", 0) if treasury else 0)
    treasury_gas = _f(getattr(treasury, "musicchain_balance_gas", 0) if treasury else 0)

    avg_listening = 45.0
    if users > 0 and daily_events > 0:
        avg_listening = min(120.0, max(5.0, (daily_events / users) * 0.35))
    elif users > 0:
        avg_listening = 45.0

    interactions_per_user = _infer_interactions_per_user(
        daily_events, users, events_source=events_source
    )

    if events_source not in TRUSTED_EVENT_SOURCES and users > 0:
        # Tracker / inflight counters are not network-wide daily totals — normalize.
        daily_events = users * interactions_per_user

    if daily_events <= 0 and users > 0:
        daily_events = users * DEFAULT_INTERACTIONS_PER_USER
        interactions_per_user = DEFAULT_INTERACTIONS_PER_USER
        events_source = "users_x_default_interactions"

    daily_events_per_user = round(daily_events / users, 4) if users > 0 else 0.0
    empirical_daily_itc = _empirical_daily_itc(main_blocks_30)

    return {
        "collected_at": now.isoformat(),
        "users": users,
        "tracks": tracks,
        "creators": creators,
        "daily_events": round(daily_events, 2),
        "daily_events_per_user": daily_events_per_user,
        "daily_chunks": round(daily_chunks, 4),
        "events_source": events_source or "synthetic_default",
        "events_source_trusted": (events_source in TRUSTED_EVENT_SOURCES),
        "avg_listening_minutes_per_day": round(avg_listening, 1),
        "interactions_per_user_per_day": round(interactions_per_user, 4),
        "empirical_daily_itc": round(empirical_daily_itc, 6),
        "main_blocks_last_30d": int(main_blocks_30),
        "main_blocks_total": main_blocks_total,
        "i3_blocks_total": i3_blocks_total,
        "birth_certificates": certificates,
        "treasury": {
            "itc": treasury_itc,
            "mccc": treasury_mccc,
            "fuel": treasury_fuel,
            "gas": treasury_gas,
        },
        "chunk_targets": {
            "activist": IX3_ACTIVIST_CHUNK_TARGET,
            "artist": IX3_ARTIST_CHUNK_TARGET,
            "musicchain": IX3_CHAIN_CHUNK_TARGET,
        },
        "pipeline": {
            "subblocks_per_i3_block": ITC_SUBBLOCKS_PER_BLOCK,
            "i3_blocks_per_main": ITC_BLOCKS_PER_MAIN_BLOCK,
            "itc_per_main": ITC_PER_MAIN_BLOCK,
        },
        "windows": {"days_30_since": since_30.isoformat(), "days_7_since": since_7.isoformat()},
    }


def _scale_factor(baseline: dict[str, Any], scenario: ScenarioInput) -> float:
    user_scale = scenario.users / max(baseline.get("users", 1), 1)
    listen_scale = scenario.listening_minutes_per_day / max(
        baseline.get("avg_listening_minutes_per_day", 1), 1
    )
    interaction_scale = scenario.interactions_per_user_per_day / max(
        baseline.get("interactions_per_user_per_day", 0.01), 0.01
    )
    return user_scale * (0.65 * listen_scale + 0.35 * interaction_scale)


def _behavior_scale(baseline: dict[str, Any], scenario: ScenarioInput) -> float:
    listen_scale = scenario.listening_minutes_per_day / max(
        baseline.get("avg_listening_minutes_per_day", 1), 1
    )
    interaction_scale = scenario.interactions_per_user_per_day / max(
        baseline.get("interactions_per_user_per_day", 0.01), 0.01
    )
    return 0.65 * listen_scale + 0.35 * interaction_scale


def simulate_scenario(baseline: dict[str, Any], scenario: ScenarioInput) -> dict[str, Any]:
    scale = _scale_factor(baseline, scenario)
    base_users = max(int(baseline.get("users", 1) or 1), 1)
    base_daily = max(0.0, float(baseline.get("daily_events", 0) or 0))
    per_user_daily = float(baseline.get("daily_events_per_user", 0) or 0)
    if per_user_daily <= 0 and base_daily > 0:
        per_user_daily = base_daily / base_users

    observed_daily = max(0.0, per_user_daily * scenario.users * _behavior_scale(baseline, scenario))
    synthetic_daily = _synthetic_daily_events(scenario)

    # Do not max() weak telemetry with synthetic — that double-inflates ITC projections.
    if baseline.get("events_source_trusted") or scale > 1.05:
        daily_events = max(observed_daily, synthetic_daily)
    elif observed_daily > 0:
        daily_events = observed_daily
    else:
        daily_events = synthetic_daily

    days = max(1, int(scenario.horizon_days or 365))

    activist_units = daily_events * 0.38
    artist_units = daily_events * 0.34
    chain_units = daily_events * 0.28

    daily_chunks = {
        "activist": activist_units / IX3_ACTIVIST_CHUNK_TARGET,
        "artist": artist_units / IX3_ARTIST_CHUNK_TARGET,
        "musicchain": chain_units / IX3_CHAIN_CHUNK_TARGET,
    }
    bottleneck = min(daily_chunks.values()) if daily_chunks else 0.0
    daily_i3_blocks = bottleneck * 0.92
    daily_main_blocks = daily_i3_blocks / ITC_BLOCKS_PER_MAIN_BLOCK

    horizon_chunks = sum(daily_chunks.values()) * days
    horizon_i3_blocks = daily_i3_blocks * days
    horizon_main_blocks = daily_main_blocks * days
    horizon_itc = horizon_main_blocks * ITC_PER_MAIN_BLOCK

    empirical_daily = float(baseline.get("empirical_daily_itc", 0) or 0)
    if empirical_daily > 0:
        empirical_horizon = empirical_daily * days
        if horizon_itc > empirical_horizon * 25 and scale <= 1.05:
            horizon_itc = empirical_horizon

    treasury_itc = baseline.get("treasury", {}).get("itc", 0)
    projected_total_itc = treasury_itc + horizon_itc
    holder = _f(scenario.holder_itc)
    share_now = (holder / treasury_itc * 100) if treasury_itc > 0 and holder > 0 else 0.0
    share_after = (holder / projected_total_itc * 100) if projected_total_itc > 0 and holder > 0 else 0.0

    fuel_per_event = 0.00014
    gas_per_event = 0.00005
    mccc_per_event = 0.00031

    daily_itc = daily_main_blocks * ITC_PER_MAIN_BLOCK
    step = max(1, days // 30) if days > 31 else 1
    series_labels = [f"Day {day}" for day in range(step, days + 1, step)]
    if not series_labels or series_labels[-1] != f"Day {days}":
        series_labels.append(f"Day {days}")
    series_days = [int(label.split()[1]) for label in series_labels]
    series_itc = [round(daily_itc * day, 4) for day in series_days]
    series_main = [round(daily_main_blocks * day, 6) for day in series_days]
    series_events = [round(daily_events * day, 2) for day in series_days]

    return {
        "label": f"{scenario.users:,} users",
        "inputs": {
            "users": scenario.users,
            "listening_minutes_per_day": scenario.listening_minutes_per_day,
            "interactions_per_user_per_day": scenario.interactions_per_user_per_day,
            "tracks_per_day": scenario.tracks_per_day,
            "creators_per_day": scenario.creators_per_day,
            "horizon_days": days,
            "holder_itc": holder,
        },
        "scale_factor": round(scale, 4),
        "daily_events_observed": round(observed_daily, 2),
        "daily_events_synthetic": round(synthetic_daily, 2),
        "daily_events_per_user": round(daily_events / max(scenario.users, 1), 4),
        "daily": {
            "events": round(daily_events, 2),
            "chunks": {k: round(v, 4) for k, v in daily_chunks.items()},
            "i3_blocks": round(daily_i3_blocks, 4),
            "main_blocks": round(daily_main_blocks, 6),
            "itc_minted": round(daily_main_blocks * ITC_PER_MAIN_BLOCK, 4),
            "fuel": round(daily_events * fuel_per_event, 6),
            "gas": round(daily_events * gas_per_event, 6),
            "mccc": round(daily_events * mccc_per_event, 6),
        },
        "horizon": {
            "days": days,
            "chunks": round(horizon_chunks, 2),
            "i3_blocks": round(horizon_i3_blocks, 2),
            "main_blocks": round(horizon_main_blocks, 4),
            "itc_minted": round(horizon_itc, 4),
            "fuel": round(daily_events * fuel_per_event * days, 4),
            "gas": round(daily_events * gas_per_event * days, 4),
            "mccc": round(daily_events * mccc_per_event * days, 4),
        },
        "governance": {
            "treasury_itc_now": round(treasury_itc, 4),
            "treasury_itc_projected": round(projected_total_itc, 4),
            "holder_itc": holder,
            "share_percent_now": round(share_now, 4),
            "share_percent_after": round(share_after, 4),
            "dilution_points": round(share_now - share_after, 4),
            "inflation_percent": round(
                (horizon_itc / treasury_itc * 100) if treasury_itc > 0 else 0.0, 2
            ),
        },
        "network_energy_index": round(
            (daily_events * fuel_per_event + daily_events * gas_per_event) * 1000, 4
        ),
        "series": {
            "labels": series_labels,
            "days": series_days,
            "events_cumulative": series_events,
            "main_blocks_cumulative": series_main,
            "itc_cumulative": series_itc,
        },
    }


def compare_scenarios(
    baseline: dict[str, Any],
    scenarios: list[ScenarioInput],
) -> dict[str, Any]:
    return {
        "baseline": baseline,
        "scenarios": [simulate_scenario(baseline, item) for item in scenarios],
    }


def project_next_settlement_epoch(baseline: dict[str, Any]) -> dict[str, Any]:
    """Project the upcoming 31-day settlement epoch from live baseline."""
    today = today_berlin()
    current_idx = epoch_index_for_day(today)
    start, end = epoch_bounds(current_idx)
    days_remaining = max(1, (end - today).days or 1)

    scenario = ScenarioInput(
        users=int(baseline.get("users", 1000)),
        listening_minutes_per_day=float(baseline.get("avg_listening_minutes_per_day", 45)),
        interactions_per_user_per_day=float(baseline.get("interactions_per_user_per_day", 1)),
        horizon_days=SETTLEMENT_EPOCH_DAYS,
    )
    projection = simulate_scenario(baseline, scenario)
    daily = projection.get("daily") or {}
    horizon = projection.get("horizon") or {}
    governance = projection.get("governance") or {}

    merkle_leaves = int(round(horizon.get("main_blocks") or 0))
    gas_limit = int(os.getenv("ETH_SETTLEMENT_GAS_LIMIT", "120000"))

    return {
        "epoch_index": current_idx,
        "closes_in_days": days_remaining,
        "protocol_window": {
            "start": start.isoformat(),
            "end_inclusive": (end - timedelta(days=1)).isoformat(),
            "end_exclusive": end.isoformat(),
            "duration_days": SETTLEMENT_EPOCH_DAYS,
        },
        "expected": {
            "birth_certificates": merkle_leaves,
            "main_blocks": round(horizon.get("main_blocks") or 0, 2),
            "i3_blocks": round(horizon.get("i3_blocks") or 0, 2),
            "chunks": round(horizon.get("chunks") or 0, 2),
            "interactions": int(round((daily.get("events") or 0) * SETTLEMENT_EPOCH_DAYS)),
            "merkle_leaves": merkle_leaves,
            "settlement_size_bytes_est": merkle_leaves * 32,
            "ethereum_gas_estimate": gas_limit,
            "itc_minting": round(horizon.get("itc_minted") or 0, 4),
            "treasury_itc_growth": round(horizon.get("itc_minted") or 0, 4),
            "mccc": round(horizon.get("mccc") or 0, 4),
            "fuel": round(horizon.get("fuel") or 0, 4),
            "gas": round(horizon.get("gas") or 0, 4),
        },
        "governance": {
            "treasury_itc_now": governance.get("treasury_itc_now"),
            "treasury_itc_projected": governance.get("treasury_itc_projected"),
            "inflation_percent": governance.get("inflation_percent"),
        },
    }


def preset_scenarios(baseline: dict[str, Any]) -> list[dict[str, Any]]:
    base_users = max(int(baseline.get("users", 1) or 1), 1)
    base_listen = baseline.get("avg_listening_minutes_per_day", 45)
    base_interactions = min(
        float(baseline.get("interactions_per_user_per_day", DEFAULT_INTERACTIONS_PER_USER)),
        MAX_INFERRED_INTERACTIONS_PER_USER,
    )

    presets = [
        ScenarioInput(
            users=base_users,
            listening_minutes_per_day=base_listen,
            interactions_per_user_per_day=base_interactions,
            horizon_days=31,
        ),
        ScenarioInput(users=10_000, listening_minutes_per_day=60, interactions_per_user_per_day=2.0, horizon_days=31),
        ScenarioInput(users=100_000, listening_minutes_per_day=75, interactions_per_user_per_day=3.0, horizon_days=31),
        ScenarioInput(users=1_000_000, listening_minutes_per_day=90, interactions_per_user_per_day=4.0, horizon_days=31),
    ]
    labels = ["Current network", "Scenario A · 10k", "Scenario B · 100k", "Scenario C · 1M"]
    results = compare_scenarios(baseline, presets)
    for idx, row in enumerate(results["scenarios"]):
        row["preset_label"] = labels[idx] if idx < len(labels) else row["label"]
    return results
