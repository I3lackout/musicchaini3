"""Read older Listening payloads that predate membership snapshots."""

import json
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from routes.tier.tier_functions import calculate_resource_gain

RESOURCES = ("mccc", "fuel", "gas")
ROLES = ("listener", "creator")


def listening_payload(data):
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            return {}
    return data if isinstance(data, dict) else {}


def _decimal(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return amount if amount.is_finite() else None


def legacy_listening_amounts(transactions, user_id):
    """Yield personal role legs once per block, with their comparable Iron amounts."""
    summary = listening_payload(transactions.get("listen_summary", {}).get("data"))
    if summary.get("membership_economics_snapshot"):
        return
    for role in ROLES:
        transaction = transactions.get(f"listen_{role}", {})
        role_data = listening_payload(transaction.get("data"))
        participant = summary.get(f"{role}_id")
        if participant is None:
            participant = transaction.get("to_user") or transaction.get("user_id")
        if str(participant) != str(user_id):
            continue
        seconds = _decimal(summary.get("delta_playtime"))
        if seconds is None:
            seconds = _decimal(role_data.get("playtime_seconds"))
        if seconds is None or seconds <= 0:
            continue
        actual = {}
        for resource in RESOURCES:
            field = f"{role}_{resource}"
            amount = _decimal(summary.get(field))
            if amount is None:
                amount = _decimal(role_data.get(field))
            if amount is not None:
                actual[resource] = amount
        if not actual:
            continue
        iron = SimpleNamespace(tier="Iron")
        baseline = calculate_resource_gain(
            "SEC", seconds, iron, iron, apply_current_policy=False
        )[role]
        yield role, seconds, actual, {resource: baseline[resource] for resource in actual}
