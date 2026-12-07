"""
Per-role economics (listener / creator / chain) for analytics charts.

Uses canonical rate tables — tier-neutral baseline for chart comparison.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence

from routes.constants.constants import (
    FUEL_PER_BOOST,
    FUEL_PER_COMMENT,
    FUEL_PER_DOWNLOAD,
    FUEL_PER_LIKE,
    FUEL_PER_SEC,
    FUEL_PER_TRACK_FOLLOW,
    GAS_PER_BOOST,
    GAS_PER_COMMENT,
    GAS_PER_DOWNLOAD,
    GAS_PER_LIKE,
    GAS_PER_SEC,
    GAS_PER_TRACK_FOLLOW,
    MCCC_PER_BOOST,
    MCCC_PER_COMMENT,
    MCCC_PER_DOWNLOAD,
    MCCC_PER_LIKE,
    MCCC_PER_SEC,
    MCCC_PER_TRACK_FOLLOW,
)

ROLES = ("listener", "creator", "chain")


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _empty_roles() -> Dict[str, Dict[str, float]]:
    return {role: {"mccc": 0.0, "fuel": 0.0, "gas": 0.0} for role in ROLES}


def _add_role_delta(
    acc: Dict[str, Dict[str, float]],
    mccc_map: Mapping,
    fuel_map: Mapping,
    gas_map: Mapping,
    factor: float,
) -> None:
    f = _num(factor)
    for role in ROLES:
        acc[role]["mccc"] += f * _num(mccc_map[role])
        acc[role]["fuel"] += f * _num(fuel_map[role])
        acc[role]["gas"] += f * _num(gas_map[role])


def role_economy_from_activity(
    *,
    playtime_sec: float = 0.0,
    likes: int = 0,
    boosts: int = 0,
    follows: int = 0,
    downloads: int = 0,
    comments: int = 0,
) -> Dict[str, Dict[str, float]]:
    """Lifetime role split from interaction counts + playtime."""
    out = _empty_roles()
    pt = max(0.0, _num(playtime_sec))
    if pt:
        _add_role_delta(out, MCCC_PER_SEC, FUEL_PER_SEC, GAS_PER_SEC, pt)
    if likes:
        _add_role_delta(out, MCCC_PER_LIKE, FUEL_PER_LIKE, GAS_PER_LIKE, likes)
    if boosts:
        _add_role_delta(out, MCCC_PER_BOOST, FUEL_PER_BOOST, GAS_PER_BOOST, boosts)
    if follows:
        _add_role_delta(
            out, MCCC_PER_TRACK_FOLLOW, FUEL_PER_TRACK_FOLLOW, GAS_PER_TRACK_FOLLOW, follows
        )
    if downloads:
        _add_role_delta(out, MCCC_PER_DOWNLOAD, FUEL_PER_DOWNLOAD, GAS_PER_DOWNLOAD, downloads)
    if comments:
        _add_role_delta(out, MCCC_PER_COMMENT, FUEL_PER_COMMENT, GAS_PER_COMMENT, comments)
    for role in ROLES:
        for key in ("mccc", "fuel", "gas"):
            out[role][key] = round(out[role][key], 10)
    return out


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def role_economy_from_interaction(interaction: Mapping[str, Any]) -> Dict[str, Dict[str, float]]:
    return role_economy_from_activity(
        playtime_sec=_num(interaction.get("playtime")),
        likes=int(interaction.get("likes") or 0),
        boosts=int(interaction.get("boosts") or 0),
        follows=int(interaction.get("follows") or 0),
        downloads=int(interaction.get("downloads") or 0),
        comments=int(interaction.get("comments") or 0),
    )


def role_snapshot_flat(roles: Mapping[str, Mapping[str, float]]) -> Dict[str, float]:
    """Flatten role dict onto TAF keys."""
    flat: Dict[str, float] = {}
    for role in ROLES:
        leg = roles.get(role) or {}
        flat[f"{role}_mccc"] = round(_num(leg.get("mccc")), 10)
        flat[f"{role}_fuel"] = round(_num(leg.get("fuel")), 10)
        flat[f"{role}_gas"] = round(_num(leg.get("gas")), 10)
    chain = roles.get("chain") or {}
    flat["chain_burn_mccc"] = flat["chain_mccc"]
    flat["chain_burn_fuel"] = max(0.0, flat["chain_fuel"])
    flat["chain_burn_gas"] = max(0.0, flat["chain_gas"])
    flat["chain_burn_total"] = round(
        flat["chain_burn_mccc"] + flat["chain_burn_fuel"] + flat["chain_burn_gas"],
        10,
    )
    part = participation_yield_from_roles(roles)
    prod = production_yield_from_roles(roles)
    eco = ecosystem_yield_from_roles(roles)
    flat["participation_yield"] = part
    flat["production_yield"] = prod
    flat["chain_ecosystem_yield"] = eco
    flat["reward_imbalance_index"] = reward_imbalance_index(part, prod)
    return flat


def role_reward_yield_mccc_eq(leg: Mapping[str, float]) -> float:
    """Signed net MCCC-equivalent reward for one role leg (participation or production)."""
    from musicchain.presentation.energy_bundle import FUEL_PER_MCCC, GAS_PER_MCCC

    m = _num(leg.get("mccc"))
    f = _num(leg.get("fuel"))
    g = _num(leg.get("gas"))
    f_eq = f / FUEL_PER_MCCC if FUEL_PER_MCCC else 0.0
    g_eq = g / GAS_PER_MCCC if GAS_PER_MCCC else 0.0
    return round(m + f_eq + g_eq, 10)


def participation_yield_from_roles(roles: Mapping[str, Mapping[str, float]]) -> float:
    """Activist / listener — participation yield."""
    return role_reward_yield_mccc_eq(roles.get("listener") or {})


def production_yield_from_roles(roles: Mapping[str, Mapping[str, float]]) -> float:
    """Creator — production yield."""
    return role_reward_yield_mccc_eq(roles.get("creator") or {})


def ecosystem_yield_from_roles(roles: Mapping[str, Mapping[str, float]]) -> float:
    """Chain leg — resources burned into the MusicChain ecosystem."""
    return role_reward_yield_mccc_eq(roles.get("chain") or {})


def reward_imbalance_index(participation: float, production: float) -> float:
    """Activist reward − creator reward (early-warning signal)."""
    return round(_num(participation) - _num(production), 10)


def _leg_flow_meta(yield_mccc_eq: float, role: str) -> Dict[str, Any]:
    """Human-facing flow direction — listener outlay vs creator/chain yield."""
    y = _num(yield_mccc_eq)
    if role == "activist":
        return {
            "direction": "outlay",
            "sign": "negative",
            "label": "Participation outlay",
            "hint": "Listener spends fuel/gas — negative net MCCC-eq is expected",
        }
    if role == "creator":
        return {
            "direction": "yield",
            "sign": "positive",
            "label": "Production yield",
            "hint": "Creator receives value from plays and interactions",
        }
    return {
        "direction": "burn",
        "sign": "positive",
        "label": "Chain ecosystem burn",
        "hint": "Resources seared into MusicChain ledger infrastructure",
    }


def build_reward_insight(
    participation: float,
    production: float,
    ecosystem: float,
) -> Dict[str, Any]:
    """
    Who earns more from differential consumption — activist outlay vs creator yield vs chain burn.

    Includes triad equilibrium metrics (balance score, activist↔creator delta).
    """
    activist = _num(participation)
    creator = _num(production)
    chain = _num(ecosystem)
    total_flow = abs(activist) + abs(creator) + abs(chain) or 1e-12
    activist_share = round(abs(activist) / total_flow, 4)
    creator_share = round(abs(creator) / total_flow, 4)
    chain_share = round(abs(chain) / total_flow, 4)
    imbalance = reward_imbalance_index(activist, creator)

    activist_creator_delta_pct = round((activist_share - creator_share) * 100.0, 1)
    share_hi = max(activist_share, creator_share, 1e-12)
    share_lo = min(activist_share, creator_share)
    balance_score = round(100.0 * share_lo / share_hi, 1) if share_hi > 0 else 100.0

    equilibrium_state = _classify_equilibrium_state(
        activist_share, creator_share, chain_share, balance_score
    )

    nets = (("activist", activist), ("creator", creator), ("chain", chain))
    dominant_role = max(nets, key=lambda item: abs(item[1]))[0]

    if equilibrium_state == "EQUILIBRIUM":
        headline = (
            "Near-perfect triad exchange — participation ≈ creation "
            f"(Δ {abs(activist_creator_delta_pct):.1f} pp)"
        )
        story = (
            "This wasn't just a play event — it was a nearly perfect value exchange "
            "between listener, creator, and chain."
        )
    elif equilibrium_state == "NEAR_EQUILIBRIUM":
        headline = (
            f"Balanced activist–creator flow (balance {balance_score:.1f}%, "
            f"Δ {activist_creator_delta_pct:+.1f} pp)"
        )
        story = "Energy input and output stay closely coupled across the triad."
    elif chain_share >= max(activist_share, creator_share) and abs(chain) > 1e-9:
        headline = "Chaini3 burn absorbs the largest share — ecosystem benefits most"
        story = "Chain infrastructure takes the dominant slice of differential consumption."
    elif activist < 0 and creator > abs(activist):
        headline = "Creator production exceeds activist outlay (net listener spend)"
        story = "Listeners net-spend fuel; creators capture the offsetting yield."
    elif imbalance > 1e-9:
        headline = "Activist participation yield leads creator production"
        story = "Participation energy exceeds creator production in this window."
    elif imbalance < -1e-9:
        headline = "Creator production yield leads activist participation"
        story = "Creator yield exceeds listener participation in this window."
    else:
        headline = "Balanced activist–creator reward flow"
        story = "Triad legs remain in proportion without a strong skew."

    return {
        "headline": headline,
        "story": story,
        "field_layer_label": "Triad Balance · Field physics (theoretical flow)",
        "sign_legend": (
            "Listener (−) = participation outlay (fuel burn) · "
            "Creator & Chain (+) = yield received"
        ),
        "activist_yield": activist,
        "creator_yield": creator,
        "chain_ecosystem_yield": chain,
        "activist_flow": _leg_flow_meta(activist, "activist"),
        "creator_flow": _leg_flow_meta(creator, "creator"),
        "chain_flow": _leg_flow_meta(chain, "chain"),
        "imbalance_index": imbalance,
        "activist_share": activist_share,
        "creator_share": creator_share,
        "chain_share": chain_share,
        "activist_creator_delta_pct": activist_creator_delta_pct,
        "balance_score": balance_score,
        "equilibrium_state": equilibrium_state,
        "dominant_role": dominant_role,
        "activist_outlay": activist < 0,
    }


def _classify_equilibrium_state(
    activist_share: float,
    creator_share: float,
    chain_share: float,
    balance_score: float,
) -> str:
    """Triad equilibrium label for UI badge."""
    if chain_share >= max(activist_share, creator_share) and chain_share >= 0.4:
        return "CHAIN_HEAVY"
    if balance_score >= 98.0:
        return "EQUILIBRIUM"
    if balance_score >= 90.0:
        return "NEAR_EQUILIBRIUM"
    if activist_share > creator_share + 0.05:
        return "ACTIVIST_LEADS"
    if creator_share > activist_share + 0.05:
        return "CREATOR_LEADS"
    return "ASYNC"


def _flow_shares_from_roles(roles: Mapping[str, Mapping[str, float]]) -> Dict[str, float]:
    """Share + balance from role legs (uses abs flow magnitude)."""
    part = participation_yield_from_roles(roles)
    prod = production_yield_from_roles(roles)
    eco = ecosystem_yield_from_roles(roles)
    total = abs(part) + abs(prod) + abs(eco) or 1e-12
    activist_share = abs(part) / total
    creator_share = abs(prod) / total
    chain_share = abs(eco) / total
    share_hi = max(activist_share, creator_share, 1e-12)
    share_lo = min(activist_share, creator_share)
    balance_score = 100.0 * share_lo / share_hi if share_hi > 0 else 100.0
    return {
        "activist_share": round(activist_share, 4),
        "creator_share": round(creator_share, 4),
        "chain_share": round(chain_share, 4),
        "balance_score": round(balance_score, 1),
        "ccr": round(creator_share / max(activist_share, 1e-12), 4),
    }


def self_listen_ratio_from_events(
    events: Optional[Sequence[Mapping[str, Any]]],
) -> Optional[float]:
    """Share of listen seconds where listener_id == creator_id (self-listen)."""
    if not events:
        return None
    self_sec = 0.0
    total_sec = 0.0
    self_count = 0
    total_count = 0
    for ev in events:
        total_count += 1
        sec = max(_num(ev.get("seconds")), 0.0)
        total_sec += sec
        lid = int(ev.get("listener_id") or 0)
        cid = int(ev.get("creator_id") or 0)
        if lid and cid and lid == cid:
            self_count += 1
            self_sec += sec if sec > 0 else 1.0
    if total_sec > 0:
        return round(self_sec / total_sec, 4)
    if total_count > 0:
        return round(self_count / total_count, 4)
    return None


def _interaction_counts_from_frame(frame: Mapping[str, Any]) -> Dict[str, int]:
    return {
        "likes": _int(frame.get("likes")),
        "boosts": _int(frame.get("boosts")),
        "follows": _int(frame.get("follows")),
        "downloads": _int(frame.get("downloads")),
        "comments": _int(frame.get("comments")),
    }


def build_attention_conversion(
    frame: Mapping[str, Any],
    *,
    triad_events: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Attention → conversion — playtime-only vs interactions vs actual mix.

    Listening creates attention (activist-heavy); interactions lift creator share.
    """
    playtime = max(_num(frame.get("playtime")), 0.0)
    counts = _interaction_counts_from_frame(frame)
    interaction_total = sum(counts.values())

    playtime_roles = role_economy_from_activity(playtime_sec=playtime)
    interaction_roles = role_economy_from_activity(**counts)
    actual_roles = role_economy_from_activity(playtime_sec=playtime, **counts)

    playtime_only = _flow_shares_from_roles(playtime_roles)
    interactions_only = (
        _flow_shares_from_roles(interaction_roles) if interaction_total > 0 else None
    )
    actual = _flow_shares_from_roles(actual_roles)

    creator_lift_pp = round((actual["creator_share"] - playtime_only["creator_share"]) * 100.0, 1)
    balance_lift = round(actual["balance_score"] - playtime_only["balance_score"], 1)
    self_ratio = self_listen_ratio_from_events(triad_events)

    conversion_class = _classify_attention_conversion(
        playtime_only=playtime_only,
        actual=actual,
        interaction_total=interaction_total,
        self_listen_ratio=self_ratio,
    )

    headline = _attention_conversion_headline(
        conversion_class,
        creator_lift_pp=creator_lift_pp,
        balance_lift=balance_lift,
        self_listen_ratio=self_ratio,
        ccr_playtime=playtime_only["ccr"],
        ccr_actual=actual["ccr"],
    )

    return {
        "conversion_class": conversion_class,
        "headline": headline,
        "creator_lift_pp": creator_lift_pp,
        "balance_lift_pp": balance_lift,
        "ccr_playtime": playtime_only["ccr"],
        "ccr_actual": actual["ccr"],
        "playtime_only": playtime_only,
        "interactions_only": interactions_only,
        "actual": actual,
        "self_listen_ratio": self_ratio,
        "interaction_count": interaction_total,
        "attention_generated": round(abs(participation_yield_from_roles(actual_roles)), 10),
        "creator_converted": round(abs(production_yield_from_roles(actual_roles)), 10),
        "conversion_efficiency_pct": round(
            actual["balance_score"] if interaction_total > 0 else actual["ccr"] * 100.0,
            1,
        ),
        "tagline": "Listening creates attention · Interactions create creator value",
    }


def _shares_from_yields(
    activist: float,
    creator: float,
    chain: float,
) -> Dict[str, float]:
    total = abs(activist) + abs(creator) + abs(chain) or 1e-12
    activist_share = abs(activist) / total
    creator_share = abs(creator) / total
    chain_share = abs(chain) / total
    share_hi = max(activist_share, creator_share, 1e-12)
    share_lo = min(activist_share, creator_share)
    return {
        "activist_share": round(activist_share, 4),
        "creator_share": round(creator_share, 4),
        "chain_share": round(chain_share, 4),
        "balance_score": round(100.0 * share_lo / share_hi, 1) if share_hi > 0 else 100.0,
    }


def build_settlement_insight(
    frame: Mapping[str, Any],
    theoretical: Mapping[str, Any],
    *,
    triad_events: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Settlement physics — wallet credits after anti-farming rules.

    Activist + chain settle on all listens; creator playtime yield excluded on self-listens.
    Interactions are external-only (self-like/boost blocked at route).
    """
    playtime = max(_num(frame.get("playtime")), 0.0)
    counts = _interaction_counts_from_frame(frame)
    self_ratio = self_listen_ratio_from_events(triad_events) or 0.0
    self_ratio = max(0.0, min(1.0, self_ratio))

    gen_activist = _num(theoretical.get("activist_yield"))
    gen_creator = _num(theoretical.get("creator_yield"))
    gen_chain = _num(theoretical.get("chain_ecosystem_yield"))

    full_roles = role_economy_from_activity(playtime_sec=playtime, **counts)
    self_pt = playtime * self_ratio
    self_roles = role_economy_from_activity(playtime_sec=self_pt) if self_pt > 1e-9 else _empty_roles()

    settled_creator = production_yield_from_roles(full_roles) - production_yield_from_roles(
        self_roles
    )
    settled_activist = gen_activist
    settled_chain = gen_chain

    settled_shares = _shares_from_yields(settled_activist, settled_creator, settled_chain)
    payout_efficiency = (
        round(100.0 * abs(settled_creator) / abs(gen_creator), 1)
        if abs(gen_creator) > 1e-12
        else 100.0
    )

    note = (
        "Creator self-listen exclusion applied"
        if self_ratio > 0.05 and abs(settled_creator) < abs(gen_creator) * 0.95
        else "Full wallet settlement"
    )

    return {
        "layer": "settlement",
        "label": "Settlement Balance",
        "note": note,
        "activist_yield": settled_activist,
        "creator_yield": round(settled_creator, 10),
        "chain_ecosystem_yield": settled_chain,
        "generated_creator_yield": gen_creator,
        "settled_creator_yield": round(settled_creator, 10),
        "payout_efficiency_pct": payout_efficiency,
        "self_listen_ratio": self_ratio if triad_events else None,
        **settled_shares,
    }


def build_attention_source(
    self_listen_ratio: Optional[float],
) -> Dict[str, Any]:
    """Classify listen attention as organic vs creator self-driven."""
    if self_listen_ratio is None:
        return {
            "label": "Attention Source",
            "state": "UNKNOWN",
            "organic_listen_pct": None,
            "creator_listen_pct": None,
            "headline": "Triad history unavailable — organic vs self-listen split unknown",
        }

    ratio = max(0.0, min(1.0, self_listen_ratio))
    organic = round((1.0 - ratio) * 100.0, 1)
    creator_pct = round(ratio * 100.0, 1)

    if ratio < 0.10:
        state = "ORGANIC"
        headline = f"Mostly organic listens ({organic:.0f}% external)"
    elif ratio < 0.40:
        state = "CREATOR_SUPPORTED"
        headline = f"Creator-supported mix — {organic:.0f}% organic, {creator_pct:.0f}% self"
    elif ratio < 0.70:
        state = "CREATOR_DRIVEN"
        headline = f"Creator-driven attention — {creator_pct:.0f}% self-listen"
    else:
        state = "SELF_DRIVEN"
        headline = f"Self-driven playtime ({creator_pct:.0f}% creator listens)"

    return {
        "label": "Attention Source",
        "state": state,
        "organic_listen_pct": organic,
        "creator_listen_pct": creator_pct,
        "headline": headline,
    }


def _classify_attention_conversion(
    *,
    playtime_only: Mapping[str, float],
    actual: Mapping[str, float],
    interaction_total: int,
    self_listen_ratio: Optional[float],
) -> str:
    pt_creator = _num(playtime_only.get("creator_share"))
    act_creator = _num(actual.get("creator_share"))
    act_balance = _num(actual.get("balance_score"))

    if interaction_total > 0 and act_balance >= 90.0 and act_creator >= 0.35:
        return "INTERACTION_BALANCED"
    if self_listen_ratio is not None and self_listen_ratio >= 0.55 and pt_creator < 0.08:
        return "SELF_LISTEN_HEAVY"
    if pt_creator < 0.08 and act_creator < 0.12 and interaction_total == 0:
        return "PLAYTIME_HEAVY"
    if interaction_total > 0 and act_creator > pt_creator * 2.5:
        return "INTERACTION_LIFT"
    if interaction_total > 0:
        return "MIXED"
    return "PLAYTIME_HEAVY"


def _attention_conversion_headline(
    conversion_class: str,
    *,
    creator_lift_pp: float,
    balance_lift: float,
    self_listen_ratio: Optional[float],
    ccr_playtime: float,
    ccr_actual: float,
) -> str:
    if conversion_class == "INTERACTION_BALANCED":
        return (
            f"Interactions balanced the triad (+{creator_lift_pp:.1f} pp creator share, "
            f"CCR {ccr_playtime:.2f} → {ccr_actual:.2f})"
        )
    if conversion_class == "SELF_LISTEN_HEAVY":
        pct = (self_listen_ratio or 0) * 100.0
        return (
            f"Self-listen heavy ({pct:.0f}% of triad seconds) — playtime skews activist; "
            "creator wallet skips self-plays"
        )
    if conversion_class == "INTERACTION_LIFT":
        return (
            f"Interactions lifted creator share by {creator_lift_pp:.1f} pp "
            f"(balance +{balance_lift:.1f})"
        )
    if conversion_class == "PLAYTIME_HEAVY":
        return (
            f"Playtime-only economics (CCR ≈ {ccr_playtime:.2f}) — "
            "add likes/follows/downloads to convert attention into creator value"
        )
    return (
        f"Mixed flow — playtime CCR {ccr_playtime:.2f}, actual {ccr_actual:.2f} "
        f"after {creator_lift_pp:+.1f} pp creator lift"
    )


def build_network_reward_totals(
    *,
    playtime: float = 0.0,
    likes: int = 0,
    boosts: int = 0,
    follows: int = 0,
    downloads: int = 0,
    comments: int = 0,
    triad_events: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Network-wide reward economics totals for overall stats panels."""
    frame = {
        "playtime": max(_num(playtime), 0.0),
        "likes": _int(likes),
        "boosts": _int(boosts),
        "follows": _int(follows),
        "downloads": _int(downloads),
        "comments": _int(comments),
    }
    theoretical = build_reward_insight(
        participation_yield_from_roles(role_economy_from_interaction(frame)),
        production_yield_from_roles(role_economy_from_interaction(frame)),
        ecosystem_yield_from_roles(role_economy_from_interaction(frame)),
    )
    settlement = build_settlement_insight(frame, theoretical, triad_events=triad_events)
    conversion = build_attention_conversion(frame, triad_events=triad_events)
    source = build_attention_source(conversion.get("self_listen_ratio"))

    def pct(share: float) -> float:
        return round(_num(share) * 100.0, 1)

    return {
        "field_activist_pct": pct(theoretical["activist_share"]),
        "field_creator_pct": pct(theoretical["creator_share"]),
        "field_chain_pct": pct(theoretical["chain_share"]),
        "field_balance_score": theoretical["balance_score"],
        "field_state": theoretical["equilibrium_state"],
        "settlement_activist_pct": pct(settlement["activist_share"]),
        "settlement_creator_pct": pct(settlement["creator_share"]),
        "settlement_chain_pct": pct(settlement["chain_share"]),
        "payout_efficiency_pct": settlement["payout_efficiency_pct"],
        "settlement_note": settlement["note"],
        "conversion_class": conversion["conversion_class"],
        "conversion_efficiency_pct": conversion["conversion_efficiency_pct"],
        "ccr_playtime": conversion["ccr_playtime"],
        "ccr_field": conversion["ccr_actual"],
        "creator_lift_pp": conversion["creator_lift_pp"],
        "attention_state": source["state"],
        "organic_listen_pct": source.get("organic_listen_pct"),
        "creator_listen_pct": source.get("creator_listen_pct"),
        "attention_headline": source.get("headline"),
        "tagline": "Field = theoretical flow · Settlement = wallet credits",
    }


def empty_network_reward_totals() -> Dict[str, Any]:
    return build_network_reward_totals()
