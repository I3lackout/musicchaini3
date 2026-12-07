"""
Treasury vs member-user balance equivalence — for I³ank decision support.

MusicChain treasury rows (musicchain_balance_*) are compared to summed member wallets
and optional system mirror accounts (MusicChain / Isystem3 user rows).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

RESOURCES = ("itc", "mccc", "fuel", "gas")
LABELS = {"itc": "ITC", "mccc": "McCC", "fuel": "FUEL", "gas": "GAS"}
EMOJI = {"itc": "🏆", "mccc": "💎", "fuel": "⛽", "gas": "🛢️"}

# Max |global − users| before integrity flags escalate
INTEGRITY_BALANCED_MAX = 1.0
INTEGRITY_WARNING_MAX = 5.0


def _fmt_ledger(value: float, resource: str) -> str:
    places = 4 if resource == "itc" else 4
    return f"{float(value):.{places}f}"


def _fmt_diff(value: float, resource: str) -> str:
    sign = "+" if value > 0 else ""
    return f"{sign}{float(value):.{4 if resource == 'itc' else 4}f}"


def _safe_ratio(numerator: float, denominator: float) -> Optional[float]:
    if abs(denominator) < 1e-12:
        return None
    return round(float(numerator) / float(denominator), 4)


def _sign_label(value: float) -> str:
    if value > 1e-9:
        return "positive"
    if value < -1e-9:
        return "negative"
    return "zero"


def _integrity_status(max_abs_diff: float) -> Dict[str, Any]:
    if max_abs_diff < INTEGRITY_BALANCED_MAX:
        return {
            "level": "balanced",
            "emoji": "🟢",
            "label": "Balanced",
            "color": "green",
            "alert": False,
        }
    if max_abs_diff < INTEGRITY_WARNING_MAX:
        return {
            "level": "watch",
            "emoji": "🟡",
            "label": "Minor drift",
            "color": "amber",
            "alert": False,
        }
    return {
        "level": "mismatch",
        "emoji": "⚠️",
        "label": "Ledger mismatch detected",
        "color": "red",
        "alert": True,
        "suggested_actions": [
            "Recalculate balances",
            "View transactions",
            "Replay MusicChainLog treasury",
        ],
    }


def _imbalance_note(treasury: float, members: float, resource: str) -> str:
    t_sign = _sign_label(treasury)
    m_sign = _sign_label(members)
    label = LABELS.get(resource, resource.upper())
    diff = treasury - members
    if abs(diff) < INTEGRITY_BALANCED_MAX:
        return f"{label} ledger sides aligned (Δ {diff:+.4f})."
    if t_sign == "negative" and m_sign == "negative":
        return f"Both sides negative — {label} deployed as chain investment capital."
    if t_sign == "negative" and m_sign == "positive":
        return f"Treasury {label} liability; members net positive — blockchain sink pattern."
    if t_sign == "positive" and m_sign == "positive" and abs(diff) < INTEGRITY_WARNING_MAX:
        return f"Asset split across treasury and members — internally consistent."
    return f"{label} drift Δ {diff:+.4f} — verify transaction replay."


def _policy_hints(rows: List[Dict[str, Any]], integrity: Dict[str, Any], reserve: Dict[str, Any]) -> List[str]:
    hints: List[str] = []
    if integrity.get("alert"):
        hints.append("⚠️ Ledger mismatch — reconcile before changing SEC parameters.")
        return hints[:4]

    if reserve.get("narrative") == "blockchain_investment":
        hints.append(
            "Negative Fuel/Gas reserves read as capital invested in TrackBlocks and chain growth — not necessarily failure."
        )

    by_key = {r["resource"]: r for r in rows}
    fuel = by_key.get("fuel") or {}
    gas = by_key.get("gas") or {}
    if _sign_label(float(fuel.get("treasury") or 0)) == "negative":
        fuel_drift = float(fuel.get("difference") or 0)
        if abs(fuel_drift) > INTEGRITY_BALANCED_MAX:
            hints.append("Fuel deficit growing faster than user-side mirror — consider FUEL_PER_SEC tuning.")
        else:
            hints.append("Fuel reserve negative but ledger-aligned — expansion may still exceed resource cost.")
    if _sign_label(float(gas.get("treasury") or 0)) == "negative":
        hints.append("Gas reserve is chain-lane investment — GAS_PER_SEC is the primary balancing knob.")

    mccc = by_key.get("mccc") or {}
    if float(mccc.get("treasury") or 0) > 0 and abs(float(mccc.get("difference") or 0)) < INTEGRITY_BALANCED_MAX:
        hints.append("McCC treasury ↔ users balanced — safe baseline for Digital Twin simulation.")

    if not hints:
        hints.append("Ledger internally consistent — simulate in memory, then Apply SEC knobs only if projection looks right.")
    return hints[:4]


def _mirror_user_balances(session) -> Dict[str, Dict[str, float]]:
    from blockchain_models import User
    from musicchain.network.community_reward_pipeline import SYSTEM_CIRCULATION_EXCLUDE_USERNAMES

    out: Dict[str, Dict[str, float]] = {}
    for username in SYSTEM_CIRCULATION_EXCLUDE_USERNAMES:
        user = session.query(User).filter_by(username=username).first()
        if not user:
            continue
        out[username] = {
            "itc": float(getattr(user, "itc_balance", 0) or 0),
            "mccc": float(getattr(user, "mccc_balance", 0) or 0),
            "fuel": float(getattr(user, "fuel_balance", 0) or 0),
            "gas": float(getattr(user, "gas_balance", 0) or 0),
        }
    return out


def _sum_mirror(mirror: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    totals = {key: 0.0 for key in RESOURCES}
    for wallet in mirror.values():
        for key in RESOURCES:
            totals[key] += float(wallet.get(key) or 0)
    return totals


def _build_reserve_view(treasury: Dict[str, float]) -> Dict[str, Any]:
    assets = [
        {"resource": "itc", "label": LABELS["itc"], "emoji": EMOJI["itc"], "amount": float(treasury.get("itc") or 0)},
        {"resource": "mccc", "label": LABELS["mccc"], "emoji": EMOJI["mccc"], "amount": float(treasury.get("mccc") or 0)},
    ]
    investments = [
        {
            "resource": "fuel",
            "label": LABELS["fuel"],
            "emoji": EMOJI["fuel"],
            "amount": float(treasury.get("fuel") or 0),
            "framing": "Blockchain expansion capital",
        },
        {
            "resource": "gas",
            "label": LABELS["gas"],
            "emoji": EMOJI["gas"],
            "amount": float(treasury.get("gas") or 0),
            "framing": "Chain-lane infrastructure capital",
        },
    ]
    fuel_neg = float(treasury.get("fuel") or 0) < -1e-9
    gas_neg = float(treasury.get("gas") or 0) < -1e-9
    narrative = "blockchain_investment" if fuel_neg and gas_neg else "standard"
    return {
        "assets": assets,
        "investments": investments,
        "narrative": narrative,
        "headline": (
            "Chain is investing resources — negative Fuel/Gas are deployed capital, not missing money."
            if narrative == "blockchain_investment"
            else "Treasury reserves within standard accounting bands."
        ),
    }


def _balance_sheet_counts(session) -> Dict[str, Any]:
    from sqlalchemy import func

    counts: Dict[str, Any] = {
        "track_blocks": 0,
        "track_subblocks": 0,
        "claims": 0,
        "trades": 0,
        "live_sessions": 0,
        "users": 0,
        "creators": 0,
        "contributors": 0,
        "activists": 0,
    }
    try:
        from blockchain_models import BlockModel, LiveSession, Trade, TradeHistory, User
        from i3_blockchain_pipeline import I3Block

        counts["track_blocks"] = int(session.query(func.count(BlockModel.id)).scalar() or 0)
        counts["track_subblocks"] = int(session.query(func.count(I3Block.id)).scalar() or 0)
        counts["live_sessions"] = int(session.query(func.count(LiveSession.id)).scalar() or 0)
        counts["trades"] = int(
            session.query(func.count(Trade.id)).scalar() or 0
        ) + int(session.query(func.count(TradeHistory.id)).scalar() or 0)
        counts["users"] = int(session.query(func.count(User.id)).scalar() or 0)
    except Exception:
        pass
    try:
        from musicchain.core.network_terminal import build_network_terminal_payload

        net = build_network_terminal_payload(session)
        act = net.get("active") or {}
        counts["activists"] = int(act.get("activists") or 0)
        counts["creators"] = int(act.get("creators") or 0)
        counts["contributors"] = int(act.get("contributors") or 0)
    except Exception:
        pass
    try:
        from routes.cash.claim_3day_generation import DailyCashClaim  # type: ignore

        counts["claims"] = int(session.query(func.count(DailyCashClaim.id)).scalar() or 0)
    except Exception:
        try:
            from blockchain_models import Generation

            counts["claims"] = int(session.query(func.count(Generation.id)).scalar() or 0)
        except Exception:
            pass
    return counts


def _build_balance_sheet(treasury: Dict[str, float], counts: Dict[str, Any], triad: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "assets": [
            {"label": "McCC", "emoji": "💎", "amount": float(treasury.get("mccc") or 0)},
            {"label": "ITC", "emoji": "🏆", "amount": float(treasury.get("itc") or 0)},
        ],
        "investments": [
            {"label": "TrackBlocks", "emoji": "🎵", "count": counts.get("track_blocks", 0)},
            {"label": "TrackSubBlocks", "emoji": "🧱", "count": counts.get("track_subblocks", 0)},
            {"label": "Claims", "emoji": "🎁", "count": counts.get("claims", 0)},
            {"label": "Trades", "emoji": "🔄", "count": counts.get("trades", 0)},
            {"label": "LiveSessions", "emoji": "📡", "count": counts.get("live_sessions", 0)},
        ],
        "resources": [
            {"label": "Fuel", "emoji": "⛽", "amount": float(treasury.get("fuel") or 0)},
            {"label": "Gas", "emoji": "🛢️", "amount": float(treasury.get("gas") or 0)},
        ],
        "economy": [
            {"label": "Users", "emoji": "👥", "count": counts.get("users", 0)},
            {"label": "Creators", "emoji": "🎨", "count": triad.get("creators") or counts.get("creators", 0)},
            {"label": "Contributors", "emoji": "🤝", "count": triad.get("contributors") or counts.get("contributors", 0)},
            {"label": "Activists", "emoji": "🎧", "count": triad.get("activists") or counts.get("activists", 0)},
        ],
    }


def _safe_user_distribution(session) -> Optional[Dict[str, Any]]:
    try:
        from musicchain.economics.user_resource_distribution import build_user_resource_distribution

        return build_user_resource_distribution(session)
    except Exception:
        return None


def build_balance_equivalence(
    session,
    *,
    treasury: Optional[Dict[str, float]] = None,
    triad: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compare MusicChain treasury balances to all member user wallets — two sides of one ledger."""
    from blockchain_models import MusicChain
    from musicchain.network.community_reward_pipeline import aggregate_system_resource_totals

    if treasury is None:
        row = session.query(MusicChain).order_by(MusicChain.id.asc()).first()
        treasury = {
            "itc": float(getattr(row, "musicchain_balance_itc", 0) or 0) if row else 0.0,
            "mccc": float(getattr(row, "musicchain_balance_mccc", 0) or 0) if row else 0.0,
            "fuel": float(getattr(row, "musicchain_balance_fuel", 0) or 0) if row else 0.0,
            "gas": float(getattr(row, "musicchain_balance_gas", 0) or 0) if row else 0.0,
        }

    system = aggregate_system_resource_totals(session, treasury=treasury)
    mirror_accounts = _mirror_user_balances(session)
    mirror_totals = _sum_mirror(mirror_accounts)

    try:
        from hybrid_bridge import MUSICCHAIN_GENESIS_BALANCES

        genesis = dict(MUSICCHAIN_GENESIS_BALANCES)
    except Exception:
        genesis = {"itc": 31.0, "mccc": 265.0, "fuel": -72.0, "gas": -208.0}

    rows: List[Dict[str, Any]] = []
    diffs: Dict[str, float] = {}
    max_abs_diff = 0.0

    for key in RESOURCES:
        treas = float(system["treasury"][key])
        members = float(system["circulation"][key])
        total = float(system["total"][key])
        diff = round(treas - members, 9)
        diffs[key] = diff
        max_abs_diff = max(max_abs_diff, abs(diff))
        mirror_sum = float(mirror_totals.get(key) or 0)
        genesis_val = float(genesis.get(key) or 0)

        rows.append(
            {
                "resource": key,
                "label": LABELS[key],
                "emoji": EMOJI[key],
                "global": treas,
                "all_users": members,
                "difference": diff,
                "difference_fmt": _fmt_diff(diff, key),
                "global_fmt": _fmt_ledger(treas, key),
                "all_users_fmt": _fmt_ledger(members, key),
                "treasury": treas,
                "member_users": members,
                "system_total": total,
                "genesis_treasury": genesis_val,
                "treasury_drift_from_genesis": round(treas - genesis_val, 9),
                "members_per_treasury": _safe_ratio(members, treas),
                "treasury_share_pct": round(treas / total * 100.0, 2) if abs(total) > 1e-12 else 0.0,
                "member_share_pct": round(members / total * 100.0, 2) if abs(total) > 1e-12 else 0.0,
                "treasury_sign": _sign_label(treas),
                "member_sign": _sign_label(members),
                "mirror_gap": round(treas - mirror_sum, 9),
                "imbalance_note": _imbalance_note(treas, members, key),
            }
        )

    integrity = _integrity_status(max_abs_diff)
    mccc_row = next((r for r in rows if r["resource"] == "mccc"), rows[0] if rows else {})
    reserve = _build_reserve_view(system["treasury"])
    counts = _balance_sheet_counts(session)
    balance_sheet = _build_balance_sheet(system["treasury"], counts, triad or {})

    circulation = system["circulation"]
    return {
        "as_of": datetime.utcnow().isoformat() + "Z",
        "ledger": {
            "columns": ["global", "all_users"],
            "global_label": "Global",
            "all_users_label": "All Users",
            "rows": rows,
            "differences": diffs,
        },
        "economy_integrity": {
            **integrity,
            "max_abs_difference": round(max_abs_diff, 6),
            "highlight_resource": "mccc",
            "highlight": {
                "label": "McCC",
                "emoji": "💎",
                "global": float(mccc_row.get("global") or 0),
                "all_users": float(mccc_row.get("all_users") or 0),
                "difference": float(mccc_row.get("difference") or 0),
                "difference_fmt": mccc_row.get("difference_fmt"),
            },
        },
        "reserve": reserve,
        "balance_sheet": balance_sheet,
        "user_distribution": _safe_user_distribution(session),
        "treasury": dict(system["treasury"]),
        "member_users": {
            "itc": float(circulation["itc"]),
            "mccc": float(circulation["mccc"]),
            "fuel": float(circulation["fuel"]),
            "gas": float(circulation["gas"]),
            "wallet_count": int(circulation.get("users") or 0),
        },
        "system_total": dict(system["total"]),
        "mirror_accounts": mirror_accounts,
        "mirror_totals": mirror_totals,
        "genesis_reference": genesis,
        "rows": rows,
        "policy_hints": _policy_hints(rows, integrity, reserve),
        "explain": (
            "Two sides of one ledger: Global = musicchain_balance_* treasury row. "
            "All Users = sum of member wallets (excludes MusicChain / Isystem3 system accounts). "
            "Difference = Global − All Users. Small deltas mean internal consistency."
        ),
    }
