"""
Per-track progression history — time-series for analytics charts.

Builds daily labels + aligned arrays from DB events (not stored JSON).
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Mapping, Optional, Sequence

from musicchain.core.track_field_pressure import (
    MEMORY_DAYS,
    compute_track_field_pressure_state,
)
from musicchain.core.track_field_pressure_loader import (
    fetch_track_day_events,
    resolve_as_of_date,
)
from musicchain.presentation.energy_bundle import FUEL_PER_MCCC, GAS_PER_MCCC
from musicchain.analytics.role_economics import (
    ecosystem_yield_from_roles,
    participation_yield_from_roles,
    production_yield_from_roles,
    reward_imbalance_index,
    role_economy_from_activity,
)

DEFAULT_HISTORY_DAYS = 39


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _day_labels(as_of: date, num_days: int) -> List[str]:
    days = [as_of - timedelta(days=i) for i in range(num_days)]
    days.reverse()
    return [d.isoformat() for d in days]


def _playtime_by_day(session, track_id: int, labels: Sequence[str]) -> Dict[str, float]:
    from sqlalchemy import cast, func
    from sqlalchemy.types import Date

    from blockchain_models import UserListening

    if not labels:
        return {}
    return {
        str(row.d): float(row.s or 0)
        for row in session.query(
            cast(UserListening.timestamp, Date).label("d"),
            func.sum(UserListening.user_given_playtime_specific_track).label("s"),
        )
        .filter(UserListening.track_id == int(track_id))
        .filter(cast(UserListening.timestamp, Date).in_(list(labels)))
        .group_by("d")
        .all()
    }


def _daily_economy_from_events(event, playtime_sec: float) -> Dict[str, float]:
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

    def _sum_rates(mapping) -> float:
        return sum(float(v) for v in mapping.values())

    pt = _num(playtime_sec)
    mccc = (
        pt * _sum_rates(MCCC_PER_SEC)
        + event.likes * _sum_rates(MCCC_PER_LIKE)
        + event.boosts * _sum_rates(MCCC_PER_BOOST)
        + event.follows * _sum_rates(MCCC_PER_TRACK_FOLLOW)
        + event.downloads * _sum_rates(MCCC_PER_DOWNLOAD)
        + event.comments * _sum_rates(MCCC_PER_COMMENT)
    )
    fuel = (
        pt * _sum_rates(FUEL_PER_SEC)
        + event.likes * _sum_rates(FUEL_PER_LIKE)
        + event.boosts * _sum_rates(FUEL_PER_BOOST)
        + event.follows * _sum_rates(FUEL_PER_TRACK_FOLLOW)
        + event.downloads * _sum_rates(FUEL_PER_DOWNLOAD)
        + event.comments * _sum_rates(FUEL_PER_COMMENT)
    )
    gas = (
        pt * _sum_rates(GAS_PER_SEC)
        + event.likes * _sum_rates(GAS_PER_LIKE)
        + event.boosts * _sum_rates(GAS_PER_BOOST)
        + event.follows * _sum_rates(GAS_PER_TRACK_FOLLOW)
        + event.downloads * _sum_rates(GAS_PER_DOWNLOAD)
        + event.comments * _sum_rates(GAS_PER_COMMENT)
    )
    f_eq = abs(fuel) / FUEL_PER_MCCC
    g_eq = abs(gas) / GAS_PER_MCCC
    return {
        "mccc": mccc,
        "fuel": fuel,
        "gas": gas,
        "fuel_equiv": f_eq,
        "gas_equiv": g_eq,
        "net_equivalent_mccc": mccc + f_eq + g_eq,
    }


def _tfps_walk(events) -> Dict[str, List[float]]:
    pressure_final: List[float] = []
    pressure_resonance: List[float] = []
    pressure_current: List[float] = []
    stability: List[float] = []
    for i in range(len(events)):
        window = events[: i + 1]
        state = compute_track_field_pressure_state(
            track_id=0,
            day_events=window,
            day_index=i,
        )
        pressure_final.append(round(state.pressure_final, 6))
        pressure_resonance.append(round(state.pressure_resonance, 6))
        pressure_current.append(round(state.pressure_current, 6))
        stab = max(0.0, min(1.0, state.pressure_final * (1.0 - abs(state.pressure_current - state.pressure_resonance))))
        stability.append(round(stab, 6))
    return {
        "pressure_final": pressure_final,
        "pressure_resonance": pressure_resonance,
        "pressure_current": pressure_current,
        "stability": stability,
    }


def _block_snapshot_history(session, track_id: int, limit: int = 60) -> Optional[Dict[str, Any]]:
    """Optional chain-block snapshots when TrackBlock rows exist for the track."""
    try:
        from blockchain_models import TrackBlock
    except ImportError:
        return None

    rows = (
        session.query(TrackBlock)
        .filter(TrackBlock.track_id == int(track_id))
        .order_by(TrackBlock.timestamp.asc())
        .limit(limit)
        .all()
    )
    if len(rows) < 2:
        return None

    labels: List[str] = []
    mccc: List[float] = []
    fuel_equiv: List[float] = []
    gas_equiv: List[float] = []
    pressure_final: List[float] = []

    for row in rows:
        ts = row.timestamp
        labels.append(ts.date().isoformat() if ts else "")
        prog = row.progression_json if isinstance(row.progression_json, dict) else {}
        fp = prog.get("field_pressure") if isinstance(prog.get("field_pressure"), dict) else {}
        m = _num(prog.get("mccc", row.mccc or row.total_mccc))
        f = abs(_num(prog.get("fuel", row.fuel or row.total_fuel)))
        g = abs(_num(prog.get("gas", row.gas or row.total_gas)))
        mccc.append(round(m, 8))
        fuel_equiv.append(round(f / FUEL_PER_MCCC, 8))
        gas_equiv.append(round(g / GAS_PER_MCCC, 8))
        pressure_final.append(round(_num(fp.get("pressure_final")), 6))

    return {
        "schema": "track_progression_history_v1",
        "source": "trackblock",
        "track_id": int(track_id),
        "labels": labels,
        "mccc": mccc,
        "fuel_equiv": fuel_equiv,
        "gas_equiv": gas_equiv,
        "pressure_final": pressure_final,
    }


def fetch_track_progression_history(
    session,
    track_id: int,
    *,
    num_days: int = DEFAULT_HISTORY_DAYS,
    as_of: Optional[date] = None,
    prefer_blocks: bool = True,
) -> Dict[str, Any]:
    """
    Time-series aligned to ``labels`` (oldest → newest).

    Used by ``build_chart_series(frame, history=...)``.
    """
    if prefer_blocks:
        block_hist = _block_snapshot_history(session, track_id)
        if block_hist and len(block_hist.get("labels") or []) >= 2:
            block_hist["point_count"] = len(block_hist["labels"])
            return block_hist

    eval_day = resolve_as_of_date(as_of)
    labels = _day_labels(eval_day, max(num_days, MEMORY_DAYS))
    events = fetch_track_day_events(session, int(track_id), labels)
    playtime_by = _playtime_by_day(session, int(track_id), labels)

    listenings: List[int] = []
    likes: List[int] = []
    boosts: List[int] = []
    triad_commits: List[int] = []
    avg_stabilizer: List[float] = []
    repeat_ratio: List[float] = []

    daily_mccc: List[float] = []
    daily_fuel_eq: List[float] = []
    daily_gas_eq: List[float] = []

    cum_mccc: List[float] = []
    cum_fuel_eq: List[float] = []
    cum_gas_eq: List[float] = []

    cum_listener_mccc: List[float] = []
    cum_creator_mccc: List[float] = []
    cum_chain_mccc: List[float] = []
    cum_listener_fuel: List[float] = []
    cum_creator_fuel: List[float] = []
    cum_chain_fuel: List[float] = []
    cum_listener_gas: List[float] = []
    cum_creator_gas: List[float] = []
    cum_chain_gas: List[float] = []

    participation_yield_daily: List[float] = []
    production_yield_daily: List[float] = []
    chain_ecosystem_yield_daily: List[float] = []
    participation_yield_cum: List[float] = []
    production_yield_cum: List[float] = []
    chain_ecosystem_yield_cum: List[float] = []
    reward_imbalance_index_series: List[float] = []
    reward_imbalance_daily: List[float] = []

    run_m = run_f = run_g = 0.0
    run_lm = run_cm = run_chm = 0.0
    run_lf = run_cf = run_chf = 0.0
    run_lg = run_cg = run_chg = 0.0
    run_participation = run_production = run_ecosystem = 0.0

    for ev in events:
        listenings.append(int(ev.plays))
        likes.append(int(ev.likes))
        boosts.append(int(ev.boosts))
        triad_commits.append(int(ev.triad_commits))
        commits = max(int(ev.triad_commits), 0)
        stab = (float(ev.triad_stabilizer_sum) / commits) if commits else 0.0
        avg_stabilizer.append(round(stab, 4))
        repeat_ratio.append(round(min(1.0, commits / max(int(ev.plays), 1)), 4))

        econ = _daily_economy_from_events(ev, playtime_by.get(ev.day_label, 0.0))
        daily_mccc.append(round(econ["mccc"], 8))
        daily_fuel_eq.append(round(econ["fuel_equiv"], 8))
        daily_gas_eq.append(round(econ["gas_equiv"], 8))
        run_m += econ["mccc"]
        run_f += econ["fuel_equiv"]
        run_g += econ["gas_equiv"]
        cum_mccc.append(round(run_m, 8))
        cum_fuel_eq.append(round(run_f, 8))
        cum_gas_eq.append(round(run_g, 8))

        roles = role_economy_from_activity(
            playtime_sec=playtime_by.get(ev.day_label, 0.0),
            likes=int(ev.likes),
            boosts=int(ev.boosts),
            follows=int(ev.follows),
            downloads=int(ev.downloads),
            comments=int(ev.comments),
        )
        run_lm += roles["listener"]["mccc"]
        run_cm += roles["creator"]["mccc"]
        run_chm += roles["chain"]["mccc"]
        run_lf += roles["listener"]["fuel"]
        run_cf += roles["creator"]["fuel"]
        run_chf += roles["chain"]["fuel"]
        run_lg += roles["listener"]["gas"]
        run_cg += roles["creator"]["gas"]
        run_chg += roles["chain"]["gas"]
        cum_listener_mccc.append(round(run_lm, 10))
        cum_creator_mccc.append(round(run_cm, 10))
        cum_chain_mccc.append(round(run_chm, 10))
        cum_listener_fuel.append(round(run_lf, 10))
        cum_creator_fuel.append(round(run_cf, 10))
        cum_chain_fuel.append(round(run_chf, 10))
        cum_listener_gas.append(round(run_lg, 10))
        cum_creator_gas.append(round(run_cg, 10))
        cum_chain_gas.append(round(run_chg, 10))

        part = participation_yield_from_roles(roles)
        prod = production_yield_from_roles(roles)
        eco = ecosystem_yield_from_roles(roles)
        participation_yield_daily.append(part)
        production_yield_daily.append(prod)
        chain_ecosystem_yield_daily.append(eco)
        reward_imbalance_daily.append(reward_imbalance_index(part, prod))
        run_participation += part
        run_production += prod
        run_ecosystem += eco
        participation_yield_cum.append(round(run_participation, 10))
        production_yield_cum.append(round(run_production, 10))
        chain_ecosystem_yield_cum.append(round(run_ecosystem, 10))
        reward_imbalance_index_series.append(
            reward_imbalance_index(run_participation, run_production)
        )

    tfps = _tfps_walk(events)

    return {
        "schema": "track_progression_history_v1",
        "source": "daily_events",
        "track_id": int(track_id),
        "as_of": eval_day.isoformat(),
        "labels": labels,
        "point_count": len(labels),
        # cumulative economy (energy flow timeline)
        "mccc": cum_mccc,
        "fuel_equiv": cum_fuel_eq,
        "gas_equiv": cum_gas_eq,
        "listener_mccc": cum_listener_mccc,
        "creator_mccc": cum_creator_mccc,
        "chain_mccc": cum_chain_mccc,
        "listener_fuel": cum_listener_fuel,
        "creator_fuel": cum_creator_fuel,
        "chain_fuel": cum_chain_fuel,
        "listener_gas": cum_listener_gas,
        "creator_gas": cum_creator_gas,
        "chain_gas": cum_chain_gas,
        "participation_yield": participation_yield_cum,
        "production_yield": production_yield_cum,
        "chain_ecosystem_yield": chain_ecosystem_yield_cum,
        "participation_yield_daily": participation_yield_daily,
        "production_yield_daily": production_yield_daily,
        "chain_ecosystem_yield_daily": chain_ecosystem_yield_daily,
        "reward_imbalance_index": reward_imbalance_index_series,
        "reward_imbalance_daily": reward_imbalance_daily,
        # daily deltas (optional consumers)
        "mccc_daily": daily_mccc,
        "fuel_equiv_daily": daily_fuel_eq,
        "gas_equiv_daily": daily_gas_eq,
        # TFPS walk
        "pressure_final": tfps["pressure_final"],
        "pressure_resonance": tfps["pressure_resonance"],
        "pressure_current": tfps["pressure_current"],
        "stability": tfps["stability"],
        # interaction
        "listenings": listenings,
        "likes": likes,
        "boosts": boosts,
        "playtime_daily": [round(playtime_by.get(lbl, 0.0), 4) for lbl in labels],
        "triad_commits": triad_commits,
        # soul / triad evolution
        "avg_stabilizer": avg_stabilizer,
        "repeat_ratio": repeat_ratio,
        "triad_density": [
            round(min(1.0, c / max(p, 1)), 4) for c, p in zip(triad_commits, listenings)
        ],
    }


def align_history_series(
    labels: Sequence[str],
    values: Any,
    fill: Any = 0.0,
    *,
    as_int: bool = False,
) -> List[float]:
    """Return ``len(labels)`` numeric points; coerce nulls and pad/truncate."""
    n = len(labels)
    if n == 0:
        return []
    conv = _int if as_int else _num
    default = conv(fill)
    if not isinstance(values, list) or not values:
        return [default] * n
    if len(values) >= n:
        sliced = values[-n:]
    else:
        first = conv(values[0], default)
        sliced = [first] * (n - len(values)) + list(values)
    return [conv(raw, default) for raw in sliced]


def merge_history_with_frame(
    history: Mapping[str, Any],
    frame: Mapping[str, Any],
) -> Dict[str, Any]:
    """Append current snapshot as final point if history labels omit as_of."""
    out = dict(history)
    labels = list(out.get("labels") or [])
    as_of = str(frame.get("as_of") or "")
    if as_of and (not labels or labels[-1] != as_of):
        old_len = len(labels)
        labels = labels + [as_of]
        out["labels"] = labels
        int_keys = frozenset({"listenings", "likes", "triad_commits", "boosts"})
        for key, val in (
            ("mccc", frame.get("mccc")),
            ("fuel_equiv", frame.get("fuel_equiv")),
            ("gas_equiv", frame.get("gas_equiv")),
            ("pressure_final", frame.get("tfps_pressure")),
            ("pressure_resonance", frame.get("tfps_resonance")),
            ("stability", frame.get("stability")),
            ("listenings", frame.get("listenings")),
            ("likes", frame.get("likes")),
            ("triad_commits", frame.get("triad_commits")),
            ("avg_stabilizer", frame.get("avg_stabilizer")),
            ("repeat_ratio", frame.get("repeat_ratio")),
            ("triad_density", frame.get("triad_density")),
            ("listener_mccc", frame.get("listener_mccc")),
            ("creator_mccc", frame.get("creator_mccc")),
            ("chain_mccc", frame.get("chain_mccc")),
            ("listener_fuel", frame.get("listener_fuel")),
            ("creator_fuel", frame.get("creator_fuel")),
            ("chain_fuel", frame.get("chain_fuel")),
            ("listener_gas", frame.get("listener_gas")),
            ("creator_gas", frame.get("creator_gas")),
            ("chain_gas", frame.get("chain_gas")),
            ("participation_yield", frame.get("participation_yield")),
            ("production_yield", frame.get("production_yield")),
            ("chain_ecosystem_yield", frame.get("chain_ecosystem_yield")),
            ("reward_imbalance_index", frame.get("reward_imbalance_index")),
        ):
            arr = list(out.get(key) or [])
            point = _int(val) if key in int_keys else _num(val)
            if len(arr) < old_len:
                pad = _int(arr[-1]) if arr and key in int_keys else (_num(arr[-1]) if arr else point)
                arr.extend([pad] * (old_len - len(arr)))
            arr.append(point)
            out[key] = arr
        out["point_count"] = len(labels)
    return out


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default
