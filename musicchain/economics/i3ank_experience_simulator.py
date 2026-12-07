"""Read-only, parameterized I3ank / Experience Pool cycle simulations.

This module never writes to a database, wallet, balance, or ledger. It is a
projection over already-recorded EconomicLayerEventRow deltas. Policy rates,
eligible source types, and pool splits must be supplied explicitly because
the production policy and historic preference choices are not yet defined.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Mapping, Sequence

RESOURCES = ("mccc", "fuel", "gas", "itc")
PREFERENCES = ("favourites", "neutral", "high")
PERIOD_DAYS = 5
CYCLE_DAYS = 132
FULL_PERIODS = 26
FINAL_PERIOD_DAYS = 2
PERIOD_COUNT = FULL_PERIODS + 1

DELTA_COLUMNS = {
    "mccc": "mccc_delta",
    "fuel": "fuel_delta",
    "gas": "gas_delta",
    "itc": "itc_delta",
}


def _decimal(value: Any, *, name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite decimal") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be a finite decimal")
    return result


def _aware_utc(value: datetime, *, name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f"{name} must be a datetime")
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def preference_periods(signup_at: datetime) -> list[tuple[datetime, datetime]]:
    """Return 26 five-day intervals and the final two-day interval."""
    start = _aware_utc(signup_at, name="signup_at")
    out: list[tuple[datetime, datetime]] = []
    cursor = start
    for _ in range(FULL_PERIODS):
        end = cursor + timedelta(days=PERIOD_DAYS)
        out.append((cursor, end))
        cursor = end
    out.append((cursor, cursor + timedelta(days=FINAL_PERIOD_DAYS)))
    return out


def _validate_policy(
    *,
    preference_rates: Mapping[str, Any],
    inactivity_rate: Any,
    pool_shares: Mapping[str, Any],
) -> tuple[dict[str, Decimal], Decimal, dict[str, Decimal]]:
    rates: dict[str, Decimal] = {}
    for preference in PREFERENCES:
        if preference not in preference_rates:
            raise ValueError(f"Missing adjustment rate for {preference}")
        rate = _decimal(preference_rates[preference], name=f"{preference}_rate")
        if rate < 0 or rate > 1:
            raise ValueError(f"{preference} rate must be between 0 and 1")
        rates[preference] = rate

    inactive = _decimal(inactivity_rate, name="inactivity_rate")
    if inactive < 0 or inactive > 1:
        raise ValueError("inactivity_rate must be between 0 and 1")

    buckets = ("sustainability", "experience", "reserve", "fees")
    shares: dict[str, Decimal] = {}
    for bucket in buckets:
        if bucket not in pool_shares:
            raise ValueError(f"Missing pool share for {bucket}")
        share = _decimal(pool_shares[bucket], name=f"{bucket}_share")
        if share < 0 or share > 1:
            raise ValueError(f"{bucket} share must be between 0 and 1")
        shares[bucket] = share
    if sum(shares.values(), Decimal("0")) != Decimal("1"):
        raise ValueError("Pool shares must sum exactly to 1")
    return rates, inactive, shares


def _new_resources() -> dict[str, Decimal]:
    return {resource: Decimal("0") for resource in RESOURCES}


def _new_split() -> dict[str, dict[str, Decimal]]:
    return {bucket: _new_resources() for bucket in ("sustainability", "experience", "reserve", "fees")}


def _event_value(event: Any, key: str, default: Any = None) -> Any:
    if isinstance(event, Mapping):
        return event.get(key, default)
    return getattr(event, key, default)


def _json_safe(value: Any) -> Any:
    """Keep Decimal precision while making the result API/JSON friendly."""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def simulate_experience_cycle(
    events: Iterable[Any],
    *,
    signup_at: datetime,
    as_of: datetime,
    eligible_source_types: Sequence[str],
    preference_schedule: Sequence[str] | None = None,
    preference_rates: Mapping[str, Any],
    inactivity_rate: Any,
    pool_shares: Mapping[str, Any],
    independent_experience_funding: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Project one user's completed 132-day cycle without persisting anything.

    Rates are modeled as hypothetical shares of positive, actually credited
    eligible deltas in each period. This does not assert that the proposal's
    final policy will deduct earned balances; the caller must label the result
    as a scenario until that policy is approved.
    """
    start = _aware_utc(signup_at, name="signup_at")
    now = _aware_utc(as_of, name="as_of")
    periods = preference_periods(start)
    cycle_end = periods[-1][1]
    if now < cycle_end:
        raise ValueError("The 132-day cycle is not complete as of as_of")
    schedule: list[str] | None = None
    if preference_schedule is not None:
        if len(preference_schedule) != PERIOD_COUNT:
            raise ValueError("preference_schedule must contain exactly 27 selections")
        schedule = [str(item).strip().lower() for item in preference_schedule]
        if any(item not in PREFERENCES for item in schedule):
            raise ValueError("Each preference must be favourites, neutral, or high")
    source_types = {str(item).strip() for item in eligible_source_types if str(item).strip()}
    if not source_types:
        raise ValueError("eligible_source_types must be explicitly supplied")

    rates, inactive_rate, shares = _validate_policy(
        preference_rates=preference_rates,
        inactivity_rate=inactivity_rate,
        pool_shares=pool_shares,
    )
    seed_input = independent_experience_funding or {}
    seed = {
        resource: _decimal(seed_input.get(resource, 0), name=f"{resource}_seed")
        for resource in RESOURCES
    }
    if any(amount < 0 for amount in seed.values()):
        raise ValueError("Independent Experience Pool funding cannot be negative")

    # Track both net deltas and positive credits. Only positive credits are
    # eligible for this proposal's contribution base; debits remain visible.
    net_actual = _new_resources()
    credited_actual = _new_resources()
    credited_by_period = [_new_resources() for _ in periods]
    matched_events = 0
    ignored_out_of_cycle = 0
    ignored_source = 0

    for event in events:
        source = str(_event_value(event, "source_type", "") or "").strip()
        layer = str(_event_value(event, "economic_layer", "") or "").strip().lower()
        if source not in source_types or layer != "runtime_tfps" or source.lower().startswith("claim"):
            ignored_source += 1
            continue
        committed = _event_value(event, "committed_at")
        if not isinstance(committed, datetime):
            ignored_out_of_cycle += 1
            continue
        committed = _aware_utc(committed, name="event.committed_at")
        period_index = next(
            (i for i, (period_start, period_end) in enumerate(periods)
             if period_start <= committed < period_end),
            None,
        )
        if period_index is None:
            ignored_out_of_cycle += 1
            continue

        matched_events += 1
        for resource, column in DELTA_COLUMNS.items():
            amount = _decimal(_event_value(event, column, 0) or 0, name=column)
            net_actual[resource] += amount
            if amount > 0:
                credited_actual[resource] += amount
                credited_by_period[period_index][resource] += amount

    def project(period_rates: Sequence[Decimal], label: str) -> dict[str, Any]:
        contribution = _new_resources()
        retained = _new_resources()
        buckets = _new_split()
        for index, rate in enumerate(period_rates):
            for resource in RESOURCES:
                base = credited_by_period[index][resource]
                amount = base * rate
                contribution[resource] += amount
                retained[resource] += base - amount
                for bucket, share in shares.items():
                    buckets[bucket][resource] += amount * share

        # Independently funded support is reported separately; it is not
        # silently blended into the participant contribution reconciliation.
        reward_budget = {
            resource: buckets["experience"][resource] + seed[resource]
            for resource in RESOURCES
        }
        return {
            "scenario": label,
            "adjustment_by_resource": contribution,
            "retained_credited_earnings": retained,
            "allocation": buckets,
            "participant_contribution_total": contribution,
            "independent_experience_funding": dict(seed),
            "experience_reward_budget_max": reward_budget,
            "reconciles": {
                resource: contribution[resource]
                == sum((buckets[bucket][resource] for bucket in buckets), Decimal("0"))
                for resource in RESOURCES
            },
        }

    scenarios = {
        "all_favourites": project([rates["favourites"]] * PERIOD_COUNT, "all_favourites"),
        "all_neutral": project([rates["neutral"]] * PERIOD_COUNT, "all_neutral"),
        "all_high": project([rates["high"]] * PERIOD_COUNT, "all_high"),
        "inactivity": project([inactive_rate] * PERIOD_COUNT, "inactivity"),
    }
    if schedule is not None:
        scenarios["preference_schedule_projection"] = project(
            [rates[value] for value in schedule], "preference_schedule_projection"
        )

    result = {
        "read_only": True,
        "persisted": False,
        "user_balance_modified": False,
        "cycle": {
            "starts_at": start.isoformat(),
            "ends_at": cycle_end.isoformat(),
            "duration_days": CYCLE_DAYS,
            "period_count": PERIOD_COUNT,
            "full_periods": FULL_PERIODS,
            "final_period_days": FINAL_PERIOD_DAYS,
            "preference_schedule": schedule,
        },
        "data_quality": {
            "eligible_source_types": sorted(source_types),
            "matched_event_count": matched_events,
            "ignored_source_event_count": ignored_source,
            "ignored_out_of_cycle_or_invalid_time_count": ignored_out_of_cycle,
            "historic_preferences_available": False,
            "historic_rates_are_policy": False,
            "thermodynamic_eligibility_is_caller_defined": True,
        },
        "historical_actual": {
            "net_deltas": net_actual,
            "positive_credited_deltas": credited_actual,
        },
        "policy_inputs": {
            "preference_rates": rates,
            "inactivity_rate": inactive_rate,
            "pool_shares": shares,
            "independent_experience_funding": seed,
            "rate_interpretation": "hypothetical share of positive eligible credits",
        },
        "scenarios": scenarios,
        "limitations": [
            "Preference choices are supplied for simulation; historical choices are not stored on these events.",
            "Eligible source types are supplied by the caller; the event store does not itself prove thermodynamic eligibility.",
            "Rates and allocation shares are scenario inputs, not approved production policy.",
            "No Experience Maker ranking or reward distribution is performed; only a funded maximum budget is reported.",
        ],
    }
    return _json_safe(result)


def load_user_cycle_events(
    session,
    *,
    user_id: int,
    signup_at: datetime,
    eligible_source_types: Sequence[str],
) -> list[Any]:
    """Read cycle events for simulation; never mutates the session or rows."""
    source_types = [str(item).strip() for item in eligible_source_types if str(item).strip()]
    if not source_types:
        raise ValueError("eligible_source_types must be explicitly supplied")
    start = _aware_utc(signup_at, name="signup_at")
    end = start + timedelta(days=CYCLE_DAYS)
    from musicchain.models.economic_layer_store import EconomicLayerEventRow

    return (
        session.query(EconomicLayerEventRow)
        .filter(
            EconomicLayerEventRow.user_id == int(user_id),
            EconomicLayerEventRow.economic_layer == "runtime_tfps",
            EconomicLayerEventRow.source_type.in_(source_types),
            ~EconomicLayerEventRow.source_type.ilike("claim%"),
            EconomicLayerEventRow.committed_at >= start,
            EconomicLayerEventRow.committed_at < end,
        )
        .order_by(EconomicLayerEventRow.committed_at.asc(), EconomicLayerEventRow.event_id.asc())
        .all()
    )


def aggregate_experience_cycles(
    cycles_by_user: Mapping[int, Mapping[str, Any]],
    *,
    independent_experience_funding: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Aggregate per-user simulations without retaining public user identities.

    Keys must be unique user IDs and each input must represent that user's
    single completed signup cycle. Independent pool funding is supplied once
    here (not once per member), preventing accidental multiplication by cohort
    size. This function does no DB access or writes.
    """
    if not cycles_by_user:
        raise ValueError("At least one completed user cycle is required")
    user_ids = [int(user_id) for user_id in cycles_by_user]
    if any(user_id <= 0 for user_id in user_ids):
        raise ValueError("Cycle mapping keys must be positive user IDs")
    if len(user_ids) != len(set(user_ids)):
        raise ValueError("Each user may contribute only one cycle")

    cycle_values = list(cycles_by_user.values())
    if any(
        item.get("read_only") is not True
        or item.get("persisted") is not False
        or item.get("user_balance_modified") is not False
        for item in cycle_values
    ):
        raise ValueError("All inputs must be read-only per-user simulation results")

    reference_policy = cycle_values[0].get("policy_inputs") or {}
    for item in cycle_values[1:]:
        policy = item.get("policy_inputs") or {}
        for field in ("preference_rates", "inactivity_rate", "pool_shares", "rate_interpretation"):
            if policy.get(field) != reference_policy.get(field):
                raise ValueError(f"All member cycles must use the same {field}")
        if any(Decimal(str(amount)) != 0 for amount in (policy.get("independent_experience_funding") or {}).values()):
            raise ValueError(
                "Pass independent Experience Pool funding once to the community aggregation, "
                "not inside each member simulation"
            )

    seed_input = independent_experience_funding or {}
    seed = {
        resource: _decimal(seed_input.get(resource, 0), name=f"{resource}_seed")
        for resource in RESOURCES
    }
    if any(amount < 0 for amount in seed.values()):
        raise ValueError("Independent Experience Pool funding cannot be negative")

    scenario_names = set(cycle_values[0].get("scenarios") or {})
    for item in cycle_values[1:]:
        scenario_names.intersection_update((item.get("scenarios") or {}).keys())
    if not scenario_names:
        raise ValueError("No common scenario results are available to aggregate")

    totals = {
        "net_deltas": _new_resources(),
        "positive_credited_deltas": _new_resources(),
    }
    matched_events = 0
    ignored_source_events = 0
    ignored_cycle_events = 0
    for item in cycle_values:
        actual = item.get("historical_actual") or {}
        for metric in totals:
            values = actual.get(metric) or {}
            for resource in RESOURCES:
                totals[metric][resource] += _decimal(values.get(resource, 0), name=f"{metric}.{resource}")
        quality = item.get("data_quality") or {}
        matched_events += int(quality.get("matched_event_count") or 0)
        ignored_source_events += int(quality.get("ignored_source_event_count") or 0)
        ignored_cycle_events += int(quality.get("ignored_out_of_cycle_or_invalid_time_count") or 0)

    aggregated_scenarios: dict[str, Any] = {}
    for scenario_name in sorted(scenario_names):
        aggregate = {
            "adjustment_by_resource": _new_resources(),
            "retained_credited_earnings": _new_resources(),
            "allocation": _new_split(),
        }
        for item in cycle_values:
            scenario = (item.get("scenarios") or {})[scenario_name]
            for field in ("adjustment_by_resource", "retained_credited_earnings"):
                values = scenario.get(field) or {}
                for resource in RESOURCES:
                    aggregate[field][resource] += _decimal(
                        values.get(resource, 0), name=f"{scenario_name}.{field}.{resource}"
                    )
            for bucket in aggregate["allocation"]:
                values = (scenario.get("allocation") or {}).get(bucket) or {}
                for resource in RESOURCES:
                    aggregate["allocation"][bucket][resource] += _decimal(
                        values.get(resource, 0), name=f"{scenario_name}.{bucket}.{resource}"
                    )

        contribution = aggregate["adjustment_by_resource"]
        aggregate["participant_contribution_total"] = contribution
        aggregate["independent_experience_funding"] = dict(seed)
        aggregate["experience_reward_budget_max"] = {
            resource: aggregate["allocation"]["experience"][resource] + seed[resource]
            for resource in RESOURCES
        }
        aggregate["reconciles"] = {
            resource: contribution[resource]
            == sum((aggregate["allocation"][bucket][resource] for bucket in aggregate["allocation"]), Decimal("0"))
            for resource in RESOURCES
        }
        aggregate["scenario"] = scenario_name
        aggregated_scenarios[scenario_name] = aggregate

    result = {
        "read_only": True,
        "persisted": False,
        "user_balances_modified": False,
        "cohort": {
            "completed_user_cycles": len(cycle_values),
            "member_ids_returned": False,
            "independent_experience_funding": seed,
        },
        "historical_actual": totals,
        "data_quality": {
            "matched_event_count": matched_events,
            "ignored_source_event_count": ignored_source_events,
            "ignored_out_of_cycle_or_invalid_time_count": ignored_cycle_events,
            "cycles_must_be_disjoint_by_user": True,
        },
        "policy_inputs": reference_policy,
        "scenarios": aggregated_scenarios,
        "limitations": [
            "Community totals aggregate separate completed user signup cycles; member IDs are not returned.",
            "Independent funding is added once at community level and is not part of participant contribution reconciliation.",
            "This reports funded maximum reward budgets, not Experience Maker awards or guaranteed returns.",
        ],
    }
    return _json_safe(result)
