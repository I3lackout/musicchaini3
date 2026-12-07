"""
Economic Efficiency Dashboard — conversion metrics across Activist → Creator → Contributor → Chain.

Measures how effectively activist field energy becomes creator value, contributor bridge work,
and chain settlement — not isolated headcounts.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import func, or_

from musicchain.core.network_terminal import MEMORY_DAYS, _bar_width, _naive_utc

logger = logging.getLogger(__name__)

MCCC_PARITY = {"mccc": 1.0, "fuel": 12.0, "gas": 8.0}


def _mccc_equiv(mccc: float = 0.0, fuel: float = 0.0, gas: float = 0.0) -> float:
    return float(mccc or 0) + float(fuel or 0) / MCCC_PARITY["fuel"] + float(gas or 0) / MCCC_PARITY["gas"]


def _pct(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return round(float(numerator) / float(denominator) * 100.0, 2)


def _ratio_per_unit(numerator: float, denominator: float) -> float:
    if numerator <= 0:
        return 0.0
    return round(float(denominator) / float(numerator), 1)


def _flow_bar(value: float, max_value: float, *, width: int = 22) -> int:
    if max_value <= 0 or value <= 0:
        return 0
    return max(1, min(width, int(round(value / max_value * width))))


def _clamp_score(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return round(max(lo, min(hi, float(value))), 1)


def _distinct_rewarded_users(
    session,
    *,
    since_aware: datetime,
    end_aware: datetime,
    source_types: Optional[Tuple[str, ...]] = None,
) -> Set[int]:
    try:
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        q = session.query(EconomicLayerEventRow.user_id).filter(
            EconomicLayerEventRow.committed_at >= since_aware,
            EconomicLayerEventRow.committed_at < end_aware,
            EconomicLayerEventRow.user_id.isnot(None),
            or_(
                EconomicLayerEventRow.mccc_delta > 0,
                EconomicLayerEventRow.fuel_delta > 0,
                EconomicLayerEventRow.gas_delta > 0,
            ),
        )
        if source_types:
            q = q.filter(EconomicLayerEventRow.source_type.in_(source_types))
        rows = q.distinct().all()
        return {int(r[0]) for r in rows if r[0] is not None}
    except Exception as exc:
        logger.debug("rewarded users query skipped: %s", exc)
        return set()


def _sum_playtime_hours(session, *, since_naive: datetime) -> float:
    try:
        from routes.scoreboard.daily_aggregation import aggregate_daily_data

        daily = aggregate_daily_data(since_naive, datetime.utcnow(), silent=True)
        return round(float(daily.get("playtime") or 0) / 3600.0, 2)
    except Exception as exc:
        logger.debug("playtime hours fallback skipped: %s", exc)
        return 0.0


def _interaction_counts(session, *, since_naive: datetime) -> Dict[str, int]:
    out = {"tia": 0, "pia": 0, "likes": 0, "comments": 0, "total": 0}
    try:
        from blockchain_models import PInteraction, TInteraction
        from routes.scoreboard.daily_aggregation import count_tinteractions, count_pinteractions

        out["tia"] = int(count_tinteractions(since_naive, datetime.utcnow(), "like") or 0)
        out["comments"] = int(count_tinteractions(since_naive, datetime.utcnow(), "comment") or 0)
        out["pia"] = int(count_pinteractions(since_naive, datetime.utcnow()) or 0)
        out["total"] = out["tia"] + out["pia"] + out["comments"]
    except Exception as exc:
        logger.debug("interaction counts skipped: %s", exc)
    return out


def _creator_scatter_points(
    session,
    *,
    since_aware: datetime,
    end_aware: datetime,
    since_naive: datetime,
    limit: int = 40,
) -> List[Dict[str, Any]]:
    """Per-creator: activist field activity vs creator rewards (McCC-equiv)."""
    points: List[Dict[str, Any]] = []
    try:
        from blockchain_models import Track, User
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        reward_rows = (
            session.query(
                EconomicLayerEventRow.user_id,
                func.coalesce(func.sum(EconomicLayerEventRow.mccc_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.fuel_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.gas_delta), 0),
            )
            .filter(
                EconomicLayerEventRow.committed_at >= since_aware,
                EconomicLayerEventRow.committed_at < end_aware,
                EconomicLayerEventRow.source_type == "listen_creator",
                EconomicLayerEventRow.user_id.isnot(None),
            )
            .group_by(EconomicLayerEventRow.user_id)
            .all()
        )
        if not reward_rows:
            return points

        creator_ids = [int(r[0]) for r in reward_rows if r[0]]
        track_ids_q = (
            session.query(Track.id, Track.user_id)
            .filter(Track.user_id.in_(creator_ids))
            .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
        )
        owner_tracks: Dict[int, List[int]] = {}
        for tid, uid in track_ids_q.all():
            owner_tracks.setdefault(int(uid), []).append(int(tid))

        activity_by_track: Dict[int, int] = {}
        if owner_tracks:
            all_track_ids = [tid for tids in owner_tracks.values() for tid in tids]
            act_rows = (
                session.query(
                    EconomicLayerEventRow.track_id,
                    func.count(EconomicLayerEventRow.event_id),
                )
                .filter(
                    EconomicLayerEventRow.committed_at >= since_aware,
                    EconomicLayerEventRow.committed_at < end_aware,
                    EconomicLayerEventRow.source_type == "listen_listener",
                    EconomicLayerEventRow.track_id.in_(all_track_ids),
                )
                .group_by(EconomicLayerEventRow.track_id)
                .all()
            )
            activity_by_track = {int(tid): int(cnt) for tid, cnt in act_rows if tid}

        usernames = {
            int(u.id): u.username
            for u in session.query(User.id, User.username).filter(User.id.in_(creator_ids)).all()
        }

        for uid, sm, sf, sg in reward_rows:
            if not uid:
                continue
            creator_id = int(uid)
            activist_events = sum(activity_by_track.get(tid, 0) for tid in owner_tracks.get(creator_id, []))
            reward_equiv = _mccc_equiv(float(sm), float(sf), float(sg))
            if activist_events <= 0 and reward_equiv <= 0:
                continue
            points.append(
                {
                    "user_id": creator_id,
                    "username": usernames.get(creator_id) or f"user-{creator_id}",
                    "activist_activity": activist_events,
                    "creator_reward_mccc_equiv": round(reward_equiv, 8),
                    "tracks": len(owner_tracks.get(creator_id, [])),
                }
            )

        points.sort(key=lambda p: p["creator_reward_mccc_equiv"], reverse=True)
        return points[: int(limit)]
    except Exception as exc:
        logger.debug("creator scatter skipped: %s", exc)
        return []


def _classify_scatter_quadrant(activist_activity: float, reward: float, *, med_x: float, med_y: float) -> str:
    high_x = activist_activity >= med_x
    high_y = reward >= med_y
    if high_x and high_y:
        return "healthy"
    if not high_x and high_y:
        return "niche"
    if high_x and not high_y:
        return "under_rewarded"
    return "emerging"


def build_user_economic_fingerprint(
    session,
    user_id: int,
    *,
    window_days: int = MEMORY_DAYS,
) -> Dict[str, Any]:
    """
    Per-user economic identity: listening vs creating vs improving (contributor bridge).
    Percentages sum to ~100 when any activity exists.
    """
    from blockchain_models import Track, TInteraction, UserListening
    from musicchain.core.network_terminal import (
        _activist_behavior_ids,
        _creator_ids,
        _partition_triad_roles,
    )

    since = _naive_utc(datetime.utcnow() - timedelta(days=int(window_days)))
    uid = int(user_id)
    creators = _creator_ids(session, Track)
    behavior = _activist_behavior_ids(session, UserListening, TInteraction, since=since)
    _, contributors, activists = _partition_triad_roles(creators, behavior)

    listening_score = 0.0
    try:
        listen_rows = (
            session.query(
                func.coalesce(func.sum(UserListening.committed_playtime), 0),
                func.coalesce(func.sum(UserListening.listenings), 0),
            )
            .filter(UserListening.user_id == uid)
            .filter(
                or_(
                    UserListening.last_committed_at >= since,
                    UserListening.timestamp >= since,
                )
            )
            .one()
        )
        listening_score = float(listen_rows[0] or 0) + float(listen_rows[1] or 0) * 30.0
    except Exception:
        pass

    creating_score = 0.0
    if uid in creators:
        try:
            track_count = (
                session.query(func.count(Track.id))
                .filter(Track.user_id == uid)
                .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
                .filter(Track.uploaded_at >= since)
                .scalar()
                or 0
            )
            creating_score = float(track_count) * 3600.0
        except Exception:
            creating_score = 3600.0 if uid in creators else 0.0

    improving_score = 0.0
    if uid in contributors:
        try:
            tia = (
                session.query(func.count(TInteraction.id))
                .filter(TInteraction.user_id == uid, TInteraction.timestamp >= since)
                .scalar()
                or 0
            )
            improving_score = float(tia) * 120.0 + listening_score * 0.35
        except Exception:
            improving_score = listening_score * 0.35

    total = listening_score + creating_score + improving_score
    if total <= 0:
        shares = {"listening": 0.0, "creating": 0.0, "improving": 0.0}
        roles: List[str] = []
    else:
        shares = {
            "listening": round(listening_score / total * 100.0, 1),
            "creating": round(creating_score / total * 100.0, 1),
            "improving": round(improving_score / total * 100.0, 1),
        }
        roles = []
        if uid in contributors:
            roles.append("contributor")
        elif uid in activists:
            roles.append("activist")
        elif uid in creators:
            roles.append("creator")

    return {
        "window_days": int(window_days),
        "roles": roles,
        "shares": shares,
        "labels": {
            "listening": "Activist",
            "creating": "Creator",
            "improving": "Contributor",
        },
        "bars": {
            "listening": _bar_width(shares["listening"]),
            "creating": _bar_width(shares["creating"]),
            "improving": _bar_width(shares["improving"]),
        },
    }


def build_economic_efficiency_payload(
    session,
    *,
    window_days: int = MEMORY_DAYS,
    active_triad: Optional[Dict[str, Any]] = None,
    resources: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Aggregate CEI, flow layers, circular economy, health index, and scatter data."""
    since_naive = _naive_utc(datetime.utcnow() - timedelta(days=int(window_days)))
    since_aware = since_naive.replace(tzinfo=timezone.utc)
    end_aware = datetime.now(timezone.utc)

    activists = int((active_triad or {}).get("activists") or 0)
    contributors = int((active_triad or {}).get("contributors") or 0)
    creators = int((active_triad or {}).get("creators") or 0)

    res = dict(resources or {})
    creator_rewarded_ids = _distinct_rewarded_users(
        session,
        since_aware=since_aware,
        end_aware=end_aware,
        source_types=("listen_creator", "track_upload"),
    )
    contributor_rewarded_ids = _distinct_rewarded_users(
        session,
        since_aware=since_aware,
        end_aware=end_aware,
    )
    # Narrow contributor rewards to users who are bridge roles with TIA/listen field work
    try:
        from blockchain_models import Track, TInteraction, UserListening
        from musicchain.core.network_terminal import (
            _activist_behavior_ids,
            _creator_ids,
            _partition_triad_roles,
        )

        active_creators = _creator_ids(session, Track, since=since_naive)
        active_behavior = _activist_behavior_ids(session, UserListening, TInteraction, since=since_naive)
        _, contributor_set, _ = _partition_triad_roles(active_creators, active_behavior)
        contributor_rewarded_ids &= contributor_set
    except Exception:
        pass

    creators_rewarded = len(creator_rewarded_ids)
    contributors_rewarded = len(contributor_rewarded_ids)

    cei_pct = _pct(creators_rewarded, activists)
    contributor_efficiency_pct = _pct(contributors_rewarded, activists)
    activists_per_creator = _ratio_per_unit(creators_rewarded, activists)

    listening_hours = _sum_playtime_hours(session, since_naive=since_naive)
    activist_mccc = float(res.get("activist_mccc") or 0)
    creator_gas = float(res.get("creator_gas") or 0)
    creator_fuel = float(res.get("creator_fuel") or 0)
    contributor_fuel = float(res.get("contributor_fuel") or 0)
    chain_burn_gas = abs(float(res.get("chain_burn_gas") or 0))
    chain_burn_fuel = abs(float(res.get("chain_burn_fuel") or 0))
    chain_mccc = abs(float(res.get("chain_mccc") or 0))

    mccc_generated = activist_mccc + chain_mccc
    creator_rewards = _mccc_equiv(0, creator_fuel, creator_gas)
    contributor_rewards = _mccc_equiv(0, contributor_fuel, 0)
    chain_burn = _mccc_equiv(chain_mccc, chain_burn_fuel, chain_burn_gas)

    flow_values = {
        "listening_hours": listening_hours,
        "mccc_generated": round(mccc_generated, 8),
        "creator_rewards": round(creator_rewards, 8),
        "contributor_rewards": round(contributor_rewards, 8),
        "chain_burn": round(chain_burn, 8),
    }
    resource_max = max(
        flow_values["mccc_generated"],
        flow_values["creator_rewards"],
        flow_values["contributor_rewards"],
        flow_values["chain_burn"],
        0.000001,
    )
    flow_layers = [
        {
            "key": "listening_hours",
            "label": "Listening hours",
            "value": listening_hours,
            "unit": "h",
            "bar": _flow_bar(listening_hours, max(listening_hours, 1.0), width=22),
        },
        {
            "key": "mccc_generated",
            "label": "McCC generated",
            "value": flow_values["mccc_generated"],
            "unit": "McCC",
            "bar": _flow_bar(flow_values["mccc_generated"], resource_max),
        },
        {
            "key": "creator_rewards",
            "label": "Creators rewarded",
            "value": flow_values["creator_rewards"],
            "unit": "McCC eq.",
            "bar": _flow_bar(flow_values["creator_rewards"], resource_max),
        },
        {
            "key": "contributor_rewards",
            "label": "Contributor rewards",
            "value": flow_values["contributor_rewards"],
            "unit": "McCC eq.",
            "bar": _flow_bar(flow_values["contributor_rewards"], resource_max),
        },
        {
            "key": "chain_burn",
            "label": "Chain burn",
            "value": flow_values["chain_burn"],
            "unit": "McCC eq.",
            "bar": _flow_bar(flow_values["chain_burn"], resource_max),
        },
    ]

    interactions = _interaction_counts(session, since_naive=since_naive)
    circulation = activist_mccc + creator_rewards + contributor_rewards + chain_burn
    fuel_in = float(res.get("activist_fuel") or 0) + creator_fuel + contributor_fuel
    fuel_out = chain_burn_fuel + abs(float(res.get("upload_fuel") or 0))
    fuel_stability = 100.0 - min(100.0, abs(fuel_in - fuel_out) / max(fuel_in, 0.001) * 100.0)
    gas_net = creator_gas + chain_burn_gas

    activist_participation = _clamp_score(min(100.0, activists / max(creators, 1) * 25.0 + listening_hours))
    creator_efficiency_score = _clamp_score(cei_pct * 4.0)
    contributor_activity_score = _clamp_score(contributor_efficiency_pct * 5.0)
    social_score = _clamp_score(min(100.0, interactions["total"] / max(activists, 1) * 10.0))
    circulation_score = _clamp_score(min(100.0, circulation * 1000.0))
    fuel_score = _clamp_score(fuel_stability)
    gas_score = _clamp_score(50.0 + min(50.0, gas_net * 500.0))

    health_weights = {
        "activist_participation": 0.18,
        "creator_efficiency": 0.22,
        "contributor_activity": 0.14,
        "social_engagement": 0.12,
        "resource_circulation": 0.14,
        "fuel_stability": 0.10,
        "gas_balance": 0.10,
    }
    health_components = {
        "activist_participation": activist_participation,
        "creator_efficiency": creator_efficiency_score,
        "contributor_activity": contributor_activity_score,
        "social_engagement": social_score,
        "resource_circulation": circulation_score,
        "fuel_stability": fuel_score,
        "gas_balance": gas_score,
    }
    ehi = round(
        sum(health_components[k] * health_weights[k] for k in health_weights),
        1,
    )
    ehi_bar = _bar_width(ehi)

    circular = {
        "activists": activists,
        "creators": creators_rewarded,
        "contributors": contributors_rewarded,
        "chain": round(chain_burn, 6),
        "flows": [
            {
                "from": "activists",
                "to": "creators",
                "metric": "McCC + field",
                "strength": round(max(0.05, cei_pct / 100.0), 3),
            },
            {
                "from": "activists",
                "to": "chain",
                "metric": "settlement",
                "strength": round(max(0.05, chain_burn / max(mccc_generated, 0.0001)), 3),
            },
            {
                "from": "creators",
                "to": "contributors",
                "metric": "FUEL bridge",
                "strength": round(max(0.05, contributor_rewards / max(creator_rewards, 0.0001)), 3),
            },
            {
                "from": "contributors",
                "to": "activists",
                "metric": "TIA / listens",
                "strength": round(max(0.05, contributors / max(activists, 1)), 3),
            },
        ],
    }

    scatter_raw = _creator_scatter_points(
        session,
        since_aware=since_aware,
        end_aware=end_aware,
        since_naive=since_naive,
    )
    if scatter_raw:
        xs = [p["activist_activity"] for p in scatter_raw]
        ys = [p["creator_reward_mccc_equiv"] for p in scatter_raw]
        med_x = sorted(xs)[len(xs) // 2]
        med_y = sorted(ys)[len(ys) // 2]
        for p in scatter_raw:
            p["quadrant"] = _classify_scatter_quadrant(
                p["activist_activity"],
                p["creator_reward_mccc_equiv"],
                med_x=med_x,
                med_y=med_y,
            )
    else:
        med_x = med_y = 0.0

    return {
        "window_days": int(window_days),
        "as_of": datetime.utcnow().isoformat() + "Z",
        "activist_to_creator": {
            "activists": activists,
            "creators_rewarded": creators_rewarded,
            "contributors_rewarded": contributors_rewarded,
            "activists_per_rewarded_creator": activists_per_creator,
            "cei_pct": cei_pct,
            "contributor_efficiency_pct": contributor_efficiency_pct,
            "per_100_activists": {
                "creators_rewarded": round(creators_rewarded / max(activists, 1) * 100.0, 2),
                "contributors_rewarded": round(contributors_rewarded / max(activists, 1) * 100.0, 2),
            },
        },
        "flow": {
            "layers": flow_layers,
            "bar_width": 22,
        },
        "circular_economy": circular,
        "ecosystem_health": {
            "index_pct": ehi,
            "bar": ehi_bar,
            "components": health_components,
            "weights": health_weights,
        },
        "scatter": {
            "points": scatter_raw,
            "medians": {"activist_activity": med_x, "creator_reward_mccc_equiv": med_y},
        },
        "interactions": interactions,
    }


def empty_economic_efficiency_payload(*, window_days: int = MEMORY_DAYS) -> Dict[str, Any]:
    return {
        "window_days": window_days,
        "as_of": datetime.utcnow().isoformat() + "Z",
        "activist_to_creator": {
            "activists": 0,
            "creators_rewarded": 0,
            "contributors_rewarded": 0,
            "activists_per_rewarded_creator": 0.0,
            "cei_pct": 0.0,
            "contributor_efficiency_pct": 0.0,
            "per_100_activists": {"creators_rewarded": 0.0, "contributors_rewarded": 0.0},
        },
        "flow": {"layers": [], "bar_width": 22},
        "circular_economy": {"activists": 0, "creators": 0, "contributors": 0, "chain": 0.0, "flows": []},
        "ecosystem_health": {"index_pct": 0.0, "bar": 0, "components": {}, "weights": {}},
        "scatter": {"points": [], "medians": {}},
        "interactions": {"tia": 0, "pia": 0, "likes": 0, "comments": 0, "total": 0},
    }
