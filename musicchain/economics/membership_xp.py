"""Read-only replay of saved activity for the current membership stage."""

import json
from collections import defaultdict, deque
from datetime import timedelta, timezone
from decimal import Decimal, InvalidOperation


TARGETS = {
    ("Iron", "Bronze"): 531,
    ("Bronze", "Silver"): 1713,
    ("Silver", "Gold"): 5931,
    ("Gold", "Platinum"): 12879,
    ("Platinum", "Emerald"): 27141,
    ("Emerald", "Diamond"): 55667,
    ("Diamond", "Saphir"): 102183,
    ("Saphir", "Pearl"): 171537,
}
INTERACTION_XP = {
    "like": Decimal("0.25"),
    "boost": Decimal("0.50"),
    "comment": Decimal("0.40"),
}
THERMAL_CAP = Decimal("0.15")
THERMAL_STATES = {
    "hot": "hot", "saturated": "hot",
    "neutral": "neutral", "resonating": "neutral",
    "emerging": "emerging", "rising": "emerging",
    "cold": "cold", "dormant": "cold",
    "frozen": "frozen",
}


def _payload(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def _number(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _saved_thermal_state(snapshot):
    field = _payload(snapshot.get("thermodynamic_field_projection"))
    for key in ("state_before_event", "state_after_event"):
        state = _payload(field.get(key))
        label = state.get("thermal_state") or state.get("heat_state")
        if isinstance(label, str) and label.lower() in THERMAL_STATES:
            return THERMAL_STATES[label.lower()]
    return "unclassified"


def _interaction_snapshot(raw_payload):
    payload = _payload(raw_payload)
    snapshot = payload.get("economic_snapshot")
    if snapshot is True:
        return payload
    return _payload(snapshot)


def replay_membership_xp(listens, interactions, *, current_tier, target):
    """Score saved commits and snapshots using provisional activity rates."""
    seconds_by_day = defaultdict(Decimal)
    xp_by_thermal_state = defaultdict(Decimal)
    seen_blocks = set()
    listening_xp = interaction_xp = thermal_xp = Decimal(0)
    listening_seconds = Decimal(0)
    field_coverage = 0
    for block_id, timestamp, raw_payload in listens:
        if block_id in seen_blocks:
            continue
        payload = _payload(raw_payload)
        seconds = _number(payload.get("delta_playtime"))
        if seconds is None or seconds <= 0:
            continue
        seen_blocks.add(block_id)
        listening_seconds += seconds
        day = timestamp.astimezone(timezone.utc).date() if timestamp.tzinfo else timestamp.date()
        seconds_by_day[day] += seconds
        base = seconds / Decimal(600)
        listening_xp += base
        snapshot = _payload(payload.get("membership_economics_snapshot"))
        field = _payload(snapshot.get("thermodynamic_field_projection"))
        before = _payload(field.get("state_before_event"))
        pressure = _number(before.get("pressure_final"))
        bonus = Decimal(0)
        if pressure is not None:
            field_coverage += 1
            bonus = base * THERMAL_CAP * max(Decimal(0), min(Decimal(1), pressure))
            thermal_xp += bonus
        xp_by_thermal_state[_saved_thermal_state(snapshot)] += base + bonus

    seen_likes = set()
    for kind, track_id, raw_payload in interactions:
        snapshot = _interaction_snapshot(raw_payload)
        if kind not in INTERACTION_XP or not snapshot:
            continue
        if kind == "like":
            if track_id is None or track_id in seen_likes:
                continue
            seen_likes.add(track_id)
        interaction_xp += INTERACTION_XP[kind]
        xp_by_thermal_state[_saved_thermal_state(snapshot)] += INTERACTION_XP[kind]

    recent_days = deque()
    qualified = False
    for day in sorted(day for day, seconds in seconds_by_day.items() if seconds >= 14400):
        while recent_days and day - recent_days[0] >= timedelta(days=7):
            recent_days.popleft()
        recent_days.append(day)
        if len(recent_days) >= 3:
            qualified = True
            break

    base_xp = listening_xp + interaction_xp
    total = base_xp + min(thermal_xp, base_xp * THERMAL_CAP)
    return {
        "status": "available",
        "target_xp": target,
        "listening_commits": len(seen_blocks),
        "listening_seconds": float(listening_seconds),
        "listening_xp": float(listening_xp),
        "interaction_xp": float(interaction_xp),
        "thermal_xp": float(total - base_xp),
        "listening_commits_with_prior_pressure": field_coverage,
        "activity_xp": float(total),
        "xp_by_thermal_state": {key: float(value) for key, value in xp_by_thermal_state.items()},
        "listening_week_required": current_tier == "Iron",
        "listening_week_qualified": qualified,
    }


def preview_membership_xp(session, user_id, start, end, *, current_tier, target, require_saved_tier=False):
    from blockchain_models import BlockModel, TInteraction, TransactionModel

    lower, upper = start.replace(tzinfo=None), end.replace(tzinfo=None)
    listens = session.query(TransactionModel.block_id, TransactionModel.timestamp, TransactionModel.data).join(
        BlockModel, BlockModel.id == TransactionModel.block_id
    ).filter(
        BlockModel.block_type == "listenings",
        TransactionModel.tx_type == "listen_summary",
        TransactionModel.user_id == user_id,
        TransactionModel.timestamp.between(lower, upper),
    ).order_by(TransactionModel.id)
    interactions = session.query(TInteraction.interaction_type, TInteraction.track_id, TInteraction.data).filter(
        TInteraction.user_id == user_id,
        TInteraction.interaction_type.in_(tuple(INTERACTION_XP)),
        TInteraction.timestamp.between(lower, upper),
    )
    if require_saved_tier:
        def matches_tier(snapshot):
            membership = _payload(snapshot.get("membership_at_event"))
            return membership.get("listener") == current_tier

        listens = (
            row for row in listens
            if matches_tier(_payload(_payload(row.data).get("membership_economics_snapshot")))
        )
        interactions = (row for row in interactions if matches_tier(_interaction_snapshot(row.data)))

    result = replay_membership_xp(listens, interactions, current_tier=current_tier, target=target)
    if require_saved_tier:
        result["status"] = "saved_tier_only"
    return result


def apply_membership_xp_requirement(evaluation, progress):
    """Combine the normal path result with verified activity and capped bonus XP."""
    evaluation = dict(evaluation)
    evaluation["normal_path_eligible"] = evaluation["eligible"]
    if not evaluation["next_tier"]:
        return evaluation

    target = TARGETS.get((evaluation["current_tier"], evaluation["next_tier"]))
    activity = progress.get("activity_preview") or {}
    pilot = progress.get("test_pilot_bonus") or {}

    activity_xp = activity.get("activity_xp", 0)
    bonus_xp = pilot.get("preview_xp", 0)
    total_xp = Decimal(str(activity_xp)) + Decimal(str(bonus_xp))
    listening_required = evaluation["current_tier"] == "Iron"
    listening_qualified = activity.get("listening_week_qualified", False)
    available = target is not None and activity.get("status") == "available"
    xp_eligible = bool(
        available and total_xp >= target
        and (not listening_required or listening_qualified)
    )
    evaluation["xp_requirement"] = {
        "status": activity.get("status", "unavailable"),
        "target_xp": target,
        "activity_xp": activity_xp,
        "test_pilot_xp": bonus_xp,
        "total_xp": float(total_xp),
        "listening_week_required": listening_required,
        "listening_week_qualified": listening_qualified,
        "met": xp_eligible,
    }
    if evaluation["eligible"] and not xp_eligible:
        evaluation["eligible"] = False
        evaluation["reason"] = "membership_xp"
        if not available:
            evaluation["message"] = "Membership XP could not be verified for this stage."
        elif listening_required and not listening_qualified:
            evaluation["message"] = "Complete the stage XP target and the listening-week qualification to upgrade."
        else:
            evaluation["message"] = f"Reach {target:,} Membership XP for this stage to upgrade."
    return evaluation


