"""Read-only I3ank Treasury & McCC -> FUEL/GAS Exchange Simulation with Double-Entry Invariants."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Literal

ConversionMode = Literal[
    "reserve_exchange",
    "treasury_rebalance",
    "resource_emission",
    "mccc_burn",
    "mccc_reserve_lock",
]

# Reference snapshot from production treasury
REFERENCE_TREASURY_SNAPSHOT = {
    "itc": Decimal("31.0000000000000"),
    "mccc": Decimal("265.090126470"),
    "fuel": Decimal("-71.816110780"),
    "gas": Decimal("-207.548282930"),
}

# Reference conversion relation: 1 McCC = 3 FUEL = 12 GAS
MCCC_TO_FUEL_RATE = Decimal("3")
MCCC_TO_GAS_RATE = Decimal("12")
QUANT_10 = Decimal("0.0000000001")


def _q(val: Decimal) -> Decimal:
    return val.quantize(QUANT_10, rounding=ROUND_HALF_EVEN)


@dataclass(frozen=True)
class LedgerLine:
    account: str
    resource: str
    delta: str  # signed decimal string


def simulate_mccc_conversion(
    *,
    mccc_amount: Decimal | str | float,
    target_resource: Literal["fuel", "gas"],
    mode: ConversionMode,
    treasury_snapshot: dict[str, Decimal] | None = None,
    burn_rate: Decimal = Decimal("0.18"),
) -> dict:
    """Strictly read-only simulation of McCC -> FUEL/GAS under explicit accounting policy.

    Never mutates database state. Validates double-entry balance and supply invariants.
    """
    try:
        raw_amt = Decimal(str(mccc_amount))
        raw_burn = Decimal(str(burn_rate))
    except Exception:
        return {"ok": False, "error": "Invalid decimal input."}
    if not raw_amt.is_finite() or raw_amt <= 0:
        return {"ok": False, "error": "mccc_amount must be finite and positive."}
    if not raw_burn.is_finite() or raw_burn < 0 or raw_burn > 1:
        return {"ok": False, "error": "burn_rate must be finite between 0 and 1."}
    amt = _q(raw_amt)
    if amt <= 0:
        return {"ok": False, "error": "mccc_amount must be positive."}
    if target_resource not in ("fuel", "gas"):
        return {"ok": False, "error": "target_resource must be 'fuel' or 'gas'."}

    try:
        snap = {
            k: Decimal(str(v))
            for k, v in (treasury_snapshot or REFERENCE_TREASURY_SNAPSHOT).items()
        }
    except Exception:
        return {"ok": False, "error": "Invalid treasury_snapshot decimal."}
    if any(not v.is_finite() for v in snap.values()):
        return {"ok": False, "error": "treasury_snapshot values must be finite."}

    rate = MCCC_TO_FUEL_RATE if target_resource == "fuel" else MCCC_TO_GAS_RATE
    gross_out = _q(amt * rate)
    burn_amt = _q(amt * raw_burn) if mode == "mccc_burn" else Decimal("0")
    net_mccc_used = _q(amt - burn_amt) if mode == "mccc_burn" else amt
    net_out = _q(net_mccc_used * rate) if mode == "mccc_burn" else gross_out

    lines: list[LedgerLine] = []
    after = dict(snap)
    net_supply_delta = {res: Decimal("0") for res in ("itc", "mccc", "fuel", "gas")}

    if mode == "reserve_exchange":
        if snap.get(target_resource, Decimal("0")) < net_out:
            return {
                "ok": False,
                "error": f"Insufficient positive {target_resource.upper()} treasury reserve for reserve_exchange.",
                "mode": mode,
                "treasury_before": {k: str(v) for k, v in snap.items()},
            }
        lines.append(LedgerLine("user_wallet", "mccc", str(-amt)))
        lines.append(LedgerLine("treasury_reserve", "mccc", str(amt)))
        lines.append(LedgerLine("treasury_reserve", target_resource, str(-net_out)))
        lines.append(LedgerLine("user_wallet", target_resource, str(net_out)))
        after["mccc"] = snap["mccc"] + amt
        after[target_resource] = snap[target_resource] - net_out

    elif mode == "treasury_rebalance":
        if snap.get(target_resource, Decimal("0")) < net_out:
            return {
                "ok": False,
                "error": f"Insufficient positive {target_resource.upper()} treasury reserve for treasury_rebalance.",
                "mode": mode,
                "treasury_before": {k: str(v) for k, v in snap.items()},
            }
        lines.append(LedgerLine("treasury_mccc_pool", "mccc", str(-amt)))
        lines.append(LedgerLine("treasury_target_backing", "mccc", str(amt)))
        lines.append(LedgerLine("treasury_target_backing", target_resource, str(-net_out)))
        lines.append(LedgerLine("user_wallet", target_resource, str(net_out)))
        after[target_resource] = snap[target_resource] - net_out

    elif mode == "resource_emission":
        lines.append(LedgerLine("user_wallet", "mccc", str(-amt)))
        lines.append(LedgerLine("treasury_reserve", "mccc", str(amt)))
        lines.append(LedgerLine("protocol_emission", target_resource, str(net_out)))
        after["mccc"] = snap["mccc"] + amt
        net_supply_delta[target_resource] = net_out

    elif mode == "mccc_burn":
        lines.append(LedgerLine("user_wallet", "mccc", str(-amt)))
        lines.append(LedgerLine("protocol_burn_sink", "mccc", str(burn_amt)))
        lines.append(LedgerLine("treasury_reserve", "mccc", str(net_mccc_used)))
        after["mccc"] = snap["mccc"] + net_mccc_used
        net_supply_delta["mccc"] = -burn_amt

    elif mode == "mccc_reserve_lock":
        lines.append(LedgerLine("user_wallet", "mccc", str(-amt)))
        lines.append(LedgerLine("treasury_locked_reserve", "mccc", str(amt)))
        after["mccc"] = snap["mccc"] + amt

    else:
        return {"ok": False, "error": f"Unsupported mode: {mode}"}

    # Double-entry invariant check across all modes:
    # - Internal transfers & burns balance to 0 across all ledger lines (burn_sink absorbs burned_mccc).
    # - Emission balances to net_supply_delta[res].
    supply_invariant_ok = True
    for res in ("mccc", "fuel", "gas"):
        total = sum((Decimal(l.delta) for l in lines if l.resource == res), Decimal("0"))
        expected_total = net_supply_delta[res] if mode == "resource_emission" else Decimal("0")
        if total != expected_total:
            supply_invariant_ok = False

    return {
        "ok": True,
        "read_only": True,
        "mode": mode,
        "reference_ratio": "1 McCC = 3 FUEL = 12 GAS",
        "input_mccc": str(amt),
        "target_resource": target_resource,
        "output_amount": str(net_out if mode != "mccc_reserve_lock" else Decimal("0")),
        "burn_amount_mccc": str(burn_amt),
        "ledger_entries": [asdict(l) for l in lines],
        "supply_invariant_ok": supply_invariant_ok,
        "net_supply_delta": {k: str(v) for k, v in net_supply_delta.items()},
        "treasury_before": {k: str(v) for k, v in snap.items()},
        "treasury_after": {k: str(v) for k, v in after.items()},
    }
