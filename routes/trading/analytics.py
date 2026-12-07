"""Trade analytics aggregation for the trading market dashboard."""

MCCC_EQUIV_PER_UNIT = {
    "mccc": 1.0,
    "fuel": 1.0 / 3.0,
    "gas": 1.0 / 12.0,
}
TRADE_ANALYTICS_RESOURCES = (
    "mccc",
    "fuel",
    "gas",
    "pinteraction",
    "tinteraction",
)
TRADE_RESOURCE_LABELS = {
    "mccc": "McCC 💎",
    "fuel": "FUEL ⛽",
    "gas": "GAS 🛢️",
    "pinteraction": "PIA 💥⚡",
    "tinteraction": "TIA 💥📼",
}
TRADE_FEE_RATE = 0.065
TRADE_PIA_COST = 5.0
TRADE_TIA_COST = 3.0


def _empty_resource_map():
    return {resource: 0.0 for resource in TRADE_ANALYTICS_RESOURCES}


def _to_mccc_equiv(amount, resource):
    rate = MCCC_EQUIV_PER_UNIT.get(str(resource or "").lower())
    if rate is None:
        return None
    return float(amount or 0.0) * rate


def _delta(user_id, resource, delta, role, side):
    return {
        "user_id": user_id,
        "resource": str(resource or "").lower(),
        "delta": round(float(delta or 0.0), 10),
        "role": role,
        "side": side,
    }


def build_signed_trade_deltas(
    creator_id,
    accepter_id,
    resource_from,
    amount_from,
    resource_to,
    amount_to,
    fee_creator=None,
    fee_accepter=None,
):
    resource_from = str(resource_from or "").lower()
    resource_to = str(resource_to or "").lower()
    amount_from = float(amount_from or 0.0)
    amount_to = float(amount_to or 0.0)
    fee_creator = float(fee_creator if fee_creator is not None else amount_to * TRADE_FEE_RATE)
    fee_accepter = float(fee_accepter if fee_accepter is not None else amount_from * TRADE_FEE_RATE)
    return [
        _delta(creator_id, resource_from, -amount_from, "creator", "gave"),
        _delta(creator_id, resource_to, amount_to - fee_creator, "creator", "received"),
        _delta(accepter_id, resource_to, -amount_to, "accepter", "gave"),
        _delta(accepter_id, resource_from, amount_from - fee_accepter, "accepter", "received"),
        _delta(creator_id, "pinteraction", -TRADE_PIA_COST, "creator", "fee"),
        _delta(creator_id, "tinteraction", -TRADE_TIA_COST, "creator", "fee"),
        _delta(accepter_id, "pinteraction", -TRADE_PIA_COST, "accepter", "fee"),
        _delta(accepter_id, "tinteraction", -TRADE_TIA_COST, "accepter", "fee"),
    ]


def signed_deltas_from_trade_data(data, accepter_id, creator_id):
    data = data or {}
    signed = data.get("signed_deltas")
    if isinstance(signed, list) and signed:
        return [entry for entry in signed if isinstance(entry, dict)]
    return build_signed_trade_deltas(
        creator_id,
        accepter_id,
        data.get("resource_from"),
        data.get("amount_from"),
        data.get("resource_to"),
        data.get("amount_to"),
        data.get("fee_on_to"),
        data.get("fee_on_from"),
    )


def aggregate_signed_trade_deltas(rows):
    totals = _empty_resource_map()
    per_user = {}
    for data, accepter_id, creator_id in rows:
        for entry in signed_deltas_from_trade_data(data, accepter_id, creator_id):
            resource = str(entry.get("resource") or "").lower()
            if resource not in totals:
                continue
            delta = float(entry.get("delta") or 0.0)
            totals[resource] += delta
            user_id = entry.get("user_id")
            if user_id is None:
                continue
            user_key = str(user_id)
            user_totals = per_user.setdefault(user_key, _empty_resource_map())
            user_totals[resource] += delta
    return {
        resource: round(delta, 10) for resource, delta in totals.items()
    }, {
        user_id: {resource: round(delta, 10) for resource, delta in values.items()}
        for user_id, values in per_user.items()
    }


def count_consumed_trade_resources(rows):
    counts = _empty_resource_map()
    for data, accepter_id, creator_id in rows:
        for entry in signed_deltas_from_trade_data(data, accepter_id, creator_id):
            resource = str(entry.get("resource") or "").lower()
            if resource not in counts:
                continue
            delta = float(entry.get("delta") or 0.0)
            if delta < 0:
                counts[resource] += int(round(-delta))
    return counts


def format_signed_delta_summary(deltas, labels=None):
    labels = labels or TRADE_RESOURCE_LABELS
    grouped = {}
    for entry in deltas or []:
        role = str(entry.get("role") or "member")
        resource = str(entry.get("resource") or "").lower()
        if resource not in labels:
            continue
        role_group = grouped.setdefault(role, {})
        role_group[resource] = role_group.get(resource, 0.0) + float(entry.get("delta") or 0.0)
    parts = []
    for role, role_group in grouped.items():
        values = " · ".join(
            f"{labels[resource]} {role_group[resource]:+.9g}"
            for resource in TRADE_ANALYTICS_RESOURCES
            if abs(role_group.get(resource, 0.0)) > 1e-12
        )
        if values:
            parts.append(f"{role.capitalize()}: {values}")
    return " | ".join(parts)


def build_trade_analytics(trade_history):
    """Aggregate gave/received volumes and McCC-parity efficiency for charts."""
    gave_volume = _empty_resource_map()
    received_volume = _empty_resource_map()
    gave_counts = _empty_resource_map()
    received_counts = _empty_resource_map()
    user_totals = {}
    efficiency_trades = []

    for trade in trade_history:
        resource_from = str(trade.resource_from or "").lower()
        resource_to = str(trade.resource_to or "").lower()
        amount_from = float(trade.amount_from or 0.0)
        amount_to = float(trade.amount_to or 0.0)

        if resource_from in gave_volume:
            gave_volume[resource_from] += amount_from
            gave_counts[resource_from] += 1
        if resource_to in received_volume:
            received_volume[resource_to] += amount_to
            received_counts[resource_to] += 1

        from_name = getattr(trade, "from_display_username", None) or "Unknown"
        to_name = getattr(trade, "to_display_username", None) or "Unknown"
        user_totals[from_name] = user_totals.get(from_name, 0) + 1
        user_totals[to_name] = user_totals.get(to_name, 0) + 1

        gave_equiv = _to_mccc_equiv(amount_from, resource_from)
        received_equiv = _to_mccc_equiv(amount_to, resource_to)
        if gave_equiv is not None and received_equiv is not None and gave_equiv > 0:
            efficiency_trades.append(
                {
                    "label": f"{from_name} → {to_name}",
                    "pair": (
                        f"{amount_from:g} {resource_from.upper()} "
                        f"↔ {amount_to:g} {resource_to.upper()}"
                    ),
                    "gave_mccc_equiv": round(gave_equiv, 6),
                    "received_mccc_equiv": round(received_equiv, 6),
                    "creator_efficiency_pct": round((received_equiv / gave_equiv) * 100.0, 1),
                    "traded_at": (
                        trade.traded_at.strftime("%Y-%m-%d %H:%M")
                        if trade.traded_at
                        else ""
                    ),
                }
            )

    parity_trades = len(efficiency_trades)
    avg_efficiency_pct = None
    if parity_trades:
        avg_efficiency_pct = round(
            sum(item["creator_efficiency_pct"] for item in efficiency_trades)
            / parity_trades,
            1,
        )

    return {
        "resource_labels": [TRADE_RESOURCE_LABELS[r] for r in TRADE_ANALYTICS_RESOURCES],
        "resource_keys": list(TRADE_ANALYTICS_RESOURCES),
        "gave_volume": gave_volume,
        "received_volume": received_volume,
        "gave_counts": gave_counts,
        "received_counts": received_counts,
        "user_totals": user_totals,
        "efficiency_trades": efficiency_trades,
        "parity_note": "1 McCC = 3 FUEL = 12 GAS (100% = parity)",
        "parity_trade_count": parity_trades,
        "avg_efficiency_pct": avg_efficiency_pct,
    }
