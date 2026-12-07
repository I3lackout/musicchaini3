"""
Member wallet distribution — top / middle / bottom thirds + negative-net cohort.

Feeds I³ank ledger view and trust / verification economic-coherence signals.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

RESOURCES = ("itc", "mccc", "fuel", "gas")
LABELS = {"itc": "ITC", "mccc": "McCC", "fuel": "FUEL", "gas": "GAS"}
EMOJI = {"itc": "🏆", "mccc": "💎", "fuel": "⛽", "gas": "🛢️"}


def _avg_rows(rows: List[Dict[str, float]], key: str) -> float:
    if not rows:
        return 0.0
    return round(sum(float(r.get(key) or 0) for r in rows) / len(rows), 6)


def _avg_bundle(rows: List[Dict[str, float]]) -> Dict[str, float]:
    out = {res: _avg_rows(rows, res) for res in RESOURCES}
    out["net"] = _avg_rows(rows, "net")
    return out


def _vs_reference(reference: Dict[str, float], subject: Dict[str, float]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key in list(RESOURCES) + ["net"]:
        ref = float(reference.get(key) or 0)
        sub = float(subject.get(key) or 0)
        delta = round(sub - ref, 6)
        if abs(ref) > 1e-9:
            pct = round((sub - ref) / abs(ref) * 100.0, 1)
        elif abs(sub) < 1e-9:
            pct = 0.0
        else:
            pct = 100.0 if sub > 0 else -100.0
        out[key] = {"delta": delta, "pct": pct}
    return out


def _percentile_value(sorted_values: List[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    k = (len(sorted_values) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_values[int(k)])
    d0 = sorted_values[f] * (c - k)
    d1 = sorted_values[c] * (k - f)
    return float(d0 + d1)


def membership_adjusted_wallet(wallet, user, as_of: datetime) -> Dict[str, float]:
    """Credit recorded membership spend when evaluating wallet-based trust."""
    from routes.tier.tier_functions import get_tier_transition_snapshots

    cutoff = as_of.replace(tzinfo=timezone.utc) if as_of.tzinfo is None else as_of
    adjusted = {resource: float(wallet.get(resource) or 0) for resource in RESOURCES}
    snapshot_totals = {resource: 0.0 for resource in RESOURCES}
    seen = set()
    for transition in get_tier_transition_snapshots(user):
        snapshot_hash = transition.get("snapshot_hash")
        if not transition["integrity_valid"] or snapshot_hash in seen:
            continue
        try:
            effective_at = datetime.fromisoformat(transition["effective_at"])
            if effective_at.tzinfo is None or effective_at > cutoff:
                continue
        except (KeyError, TypeError, ValueError):
            continue
        seen.add(snapshot_hash)
        costs = transition.get("upgrade_costs")
        if not isinstance(costs, dict):
            continue
        for resource in RESOURCES:
            cost = costs.get(resource, 0)
            if isinstance(cost, (int, float)) and math.isfinite(cost) and cost > 0:
                snapshot_totals[resource] += cost

    for resource in RESOURCES:
        credit = snapshot_totals[resource]
        if resource in ("mccc", "fuel", "gas"):
            delivered = float(getattr(user, f"{resource}_delivered", 0) or 0)
            if math.isfinite(delivered) and delivered > credit:
                credit = delivered
        adjusted[resource] += credit
    adjusted["net"] = round(math.fsum(adjusted.values()), 6)
    return adjusted


def _member_wallet_rows(session, *, trust_as_of: Optional[datetime] = None) -> List[Dict[str, Any]]:
    from blockchain_models import User
    from musicchain.network.community_reward_pipeline import SYSTEM_CIRCULATION_EXCLUDE_USERNAMES

    query = session.query(
        User.id,
        User.username,
        User.itc_balance,
        User.mccc_balance,
        User.fuel_balance,
        User.gas_balance,
    )
    if trust_as_of is not None:
        query = query.add_columns(
            User.tier_history,
            User.mccc_delivered,
            User.fuel_delivered,
            User.gas_delivered,
        )
    if SYSTEM_CIRCULATION_EXCLUDE_USERNAMES:
        query = query.filter(~User.username.in_(tuple(SYSTEM_CIRCULATION_EXCLUDE_USERNAMES)))

    rows: List[Dict[str, Any]] = []
    for row in query.all():
        uid, username, itc, mccc, fuel, gas = row[:6]
        wallet = {
            "itc": float(itc or 0),
            "mccc": float(mccc or 0),
            "fuel": float(fuel or 0),
            "gas": float(gas or 0),
        }
        if trust_as_of is not None:
            wallet = membership_adjusted_wallet(wallet, row, trust_as_of)
        else:
            wallet["net"] = round(wallet["itc"] + wallet["mccc"] + wallet["fuel"] + wallet["gas"], 6)
        rows.append(
            {
                "user_id": int(uid),
                "username": str(username or ""),
                **wallet,
            }
        )
    return rows


def classify_user_ledger_tier(
    user_wallet: Dict[str, float],
    *,
    boundaries: Dict[str, float],
) -> str:
    """Return top | middle | bottom | negative_net."""
    net = float(user_wallet.get("net") or 0)
    if net < -1e-9:
        return "negative_net"
    p33 = float(boundaries.get("net_p33") or 0)
    p66 = float(boundaries.get("net_p66") or 0)
    if net >= p66:
        return "top"
    if net >= p33:
        return "middle"
    return "bottom"


def ledger_wallet_coherence(
    user_wallet: Dict[str, float],
    distribution: Dict[str, Any],
) -> Tuple[float, List[str]]:
    """
    0–1 signal for trust EC blend: positive middle/top alignment vs negative-net stress.
    """
    flags: List[str] = []
    boundaries = (distribution.get("boundaries") or {}) if distribution else {}
    tier = classify_user_ledger_tier(user_wallet, boundaries=boundaries)
    net = float(user_wallet.get("net") or 0)

    if tier == "negative_net":
        flags.append("negative_net_wallet")
        ratio = float((distribution.get("trust_feed") or {}).get("negative_wallet_ratio") or 0)
        penalty = min(0.45, 0.25 + ratio * 0.5)
        return max(0.0, 0.55 - penalty), flags

    if tier == "top":
        flags.append("ledger_top_tertile")
        return 0.92, flags
    if tier == "middle":
        flags.append("ledger_middle_tertile")
        return 0.82, flags

    flags.append("ledger_bottom_tertile")
    return 0.68, flags


def build_user_resource_distribution(session, *, trust_as_of: Optional[datetime] = None) -> Dict[str, Any]:
    """Top / middle / bottom thirds + negative-net cohort with avg per user."""
    rows = _member_wallet_rows(session, trust_as_of=trust_as_of)
    n = len(rows)
    empty_avg = {res: 0.0 for res in RESOURCES} | {"net": 0.0}

    if n == 0:
        return {
            "as_of": datetime.utcnow().isoformat() + "Z",
            "total_users": 0,
            "middlepoint": {
                "label": "50% / 50% middle",
                "description": "Median member wallet — half above, half below",
                "median_per_user": dict(empty_avg),
                "middle_tertile_avg": dict(empty_avg),
            },
            "tiers": [],
            "negative_wallets": None,
            "boundaries": {"net_p33": 0.0, "net_p66": 0.0, "net_p50": 0.0},
            "trust_feed": {
                "ledger_coherence_index": 1.0,
                "negative_wallet_ratio": 0.0,
                "verification_note": "No member wallets to classify.",
                "trust_note": "Distribution neutral.",
            },
        }

    rows.sort(key=lambda r: float(r.get("net") or 0), reverse=True)
    nets_sorted = sorted(float(r["net"]) for r in rows)
    p33 = _percentile_value(nets_sorted, 33.33)
    p50 = _percentile_value(nets_sorted, 50.0)
    p66 = _percentile_value(nets_sorted, 66.67)
    boundaries = {"net_p33": round(p33, 6), "net_p50": round(p50, 6), "net_p66": round(p66, 6)}

    t1 = max(1, math.ceil(n / 3))
    t2 = max(t1 + 1, math.ceil(2 * n / 3)) if n > 1 else t1
    top_rows = rows[:t1]
    middle_rows = rows[t1:t2] if t2 > t1 else []
    bottom_rows = rows[t2:] if t2 < n else []

    negative_rows = [r for r in rows if float(r.get("net") or 0) < -1e-9]

    median_idx = n // 2
    median_user = rows[median_idx] if n else None
    median_bundle = (
        {res: round(float(median_user.get(res) or 0), 6) for res in RESOURCES}
        | {"net": round(float(median_user.get("net") or 0), 6)}
        if median_user
        else dict(empty_avg)
    )
    middle_avg = _avg_bundle(middle_rows) if middle_rows else _avg_bundle([median_user] if median_user else [])

    top_avg = _avg_bundle(top_rows)
    bottom_avg = _avg_bundle(bottom_rows) if bottom_rows else dict(empty_avg)
    negative_avg = _avg_bundle(negative_rows) if negative_rows else None

    ref = middle_avg
    tier_defs = [
        ("top", "Top third", "▲", top_rows, top_avg),
        ("middle", "Middle third", "◆", middle_rows or ([median_user] if median_user else []), middle_avg),
        ("bottom", "Bottom third", "▼", bottom_rows, bottom_avg),
    ]
    tiers: List[Dict[str, Any]] = []
    for tid, label, emoji, cohort, avg in tier_defs:
        count = len(cohort)
        tiers.append(
            {
                "id": tid,
                "label": label,
                "emoji": emoji,
                "user_count": count,
                "share_pct": round(count / n * 100.0, 1),
                "avg_per_user": avg,
                "vs_middle": _vs_reference(ref, avg),
            }
        )

    negative_block = None
    if negative_rows:
        neg_avg = negative_avg or dict(empty_avg)
        negative_block = {
            "label": "Negative net resources",
            "emoji": "⚠️",
            "user_count": len(negative_rows),
            "share_pct": round(len(negative_rows) / n * 100.0, 1),
            "avg_per_user": neg_avg,
            "vs_middle": _vs_reference(ref, neg_avg),
            "vs_top": _vs_reference(top_avg, neg_avg),
            "note": "Wallets where ITC+McCC+Fuel+Gas net below zero — compared to middle & top averages.",
        }

    neg_ratio = len(negative_rows) / n
    coherence = round(max(0.0, 1.0 - neg_ratio * 0.65 - (abs(p50) / (abs(p66 - p33) + 1e-9)) * 0.05), 4)

    return {
        "as_of": datetime.utcnow().isoformat() + "Z",
        "total_users": n,
        "middlepoint": {
            "label": "50% / 50% middle",
            "description": "Median wallet (50th percentile) and middle-third average per user",
            "median_per_user": median_bundle,
            "middle_tertile_avg": middle_avg,
            "middle_tertile_users": len(middle_rows),
        },
        "tiers": tiers,
        "negative_wallets": negative_block,
        "boundaries": boundaries,
        "trust_feed": {
            "ledger_coherence_index": coherence,
            "negative_wallet_ratio": round(neg_ratio, 4),
            "verification_note": (
                "Negative-net wallets warrant verification review; middle/top alignment supports CVA."
            ),
            "trust_note": (
                "Ledger tier feeds Economic Coherence (EC): top +0.92 · middle +0.82 · bottom +0.68 · negative penalized."
            ),
            "ec_blend_weights": {
                "top": 0.92,
                "middle": 0.82,
                "bottom": 0.68,
                "negative_net": 0.35,
            },
        },
    }
