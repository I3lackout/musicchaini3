"""Before / operations / after state transitions for replayable economics."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any, Mapping

from musicchain.economics.layer_identity import resource_state


def _d(value: Any) -> Decimal:
    try:
        return Decimal(str(value or 0))
    except Exception:
        return Decimal("0")


def treasury_state_from_musicchain(row) -> dict[str, str]:
    if row is None:
        return resource_state()
    return resource_state(
        mccc=getattr(row, "musicchain_balance_mccc", 0),
        fuel=getattr(row, "musicchain_balance_fuel", 0),
        gas=getattr(row, "musicchain_balance_gas", 0),
        itc=getattr(row, "musicchain_balance_itc", 0),
    )


def build_operations_from_event_types(
    event_types: Mapping[str, int] | None,
    *,
    net_mccc: Any = 0,
    net_fuel: Any = 0,
    net_gas: Any = 0,
    net_itc: Any = 0,
) -> list[dict[str, Any]]:
    ops: list[dict[str, Any]] = []
    for event_type, count in sorted((event_types or {}).items()):
        ops.append(
            {
                "type": str(event_type),
                "count": int(count or 0),
                "net_delta": resource_state(),
            }
        )
    if any(_d(v) for v in (net_mccc, net_fuel, net_gas, net_itc)):
        ops.append(
            {
                "type": "resource_net",
                "count": 1,
                "net_delta": resource_state(
                    mccc=net_mccc,
                    fuel=net_fuel,
                    gas=net_gas,
                    itc=net_itc,
                ),
            }
        )
    return ops


def build_state_transition(
    *,
    before: Mapping[str, Any],
    operations: list[dict[str, Any]],
    after: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "state_before": dict(before),
        "operations": operations,
        "state_after": dict(after),
        "invariant_ok": _states_match(
            _apply_operations(before, operations),
            after,
        ),
    }


def _apply_operations(before: Mapping[str, Any], operations: list[dict[str, Any]]) -> dict[str, str]:
    totals = {k: _d(before.get(k, 0)) for k in ("mccc", "fuel", "gas", "itc")}
    for op in operations:
        delta = op.get("net_delta") or {}
        for key in totals:
            totals[key] += _d(delta.get(key, 0))
    return resource_state(**totals)


def _states_match(expected: Mapping[str, Any], actual: Mapping[str, Any]) -> bool:
    for key in ("mccc", "fuel", "gas", "itc"):
        if _d(expected.get(key, 0)) != _d(actual.get(key, 0)):
            return False
    return True


def merge_event_type_counts(*maps: Mapping[str, int] | None) -> dict[str, int]:
    merged: dict[str, int] = defaultdict(int)
    for item in maps:
        for key, value in (item or {}).items():
            merged[str(key)] += int(value or 0)
    return dict(merged)
