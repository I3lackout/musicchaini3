"""SIA + AIA analytics aggregates for the user start/analytics page."""

from __future__ import annotations

from sqlalchemy import func, or_
from sqlalchemy.orm import aliased

from extensions import db


def _safe_float(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _empty_resource_bucket() -> dict:
    return {"count": 0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0}


def _sum_buckets(a: dict, b: dict) -> dict:
    return {
        "count": int(a.get("count", 0) or 0) + int(b.get("count", 0) or 0),
        "mccc": round(_safe_float(a.get("mccc")) + _safe_float(b.get("mccc")), 10),
        "fuel": round(_safe_float(a.get("fuel")) + _safe_float(b.get("fuel")), 10),
        "gas": round(_safe_float(a.get("gas")) + _safe_float(b.get("gas")), 10),
    }


def summarize_user_sia_stats(user_id: int) -> dict:
    """Live-session stream interactions — viewer vs host resource totals per action."""
    from blockchain_models import LiveSession, StreamInteraction, User
    from routes.constants.constants import STREAM_INTERACTION_TOKENS

    uid = int(user_id)
    Viewer = aliased(User)
    Host = aliased(User)

    rows = (
        db.session.query(
            StreamInteraction,
            Viewer.username.label("viewer_username"),
            Host.username.label("host_username"),
            Host.id.label("host_id"),
            LiveSession.title.label("session_title"),
        )
        .join(Viewer, Viewer.id == StreamInteraction.user_id)
        .join(LiveSession, LiveSession.id == StreamInteraction.session_id)
        .join(Host, Host.id == LiveSession.host_id)
        .filter(or_(StreamInteraction.user_id == uid, LiveSession.host_id == uid))
        .order_by(StreamInteraction.timestamp.desc())
        .all()
    )

    stats: dict[str, dict] = {}
    total_viewer = _empty_resource_bucket()
    total_host = _empty_resource_bucket()
    sia_count_viewer = 0
    sia_count_host = 0

    def _role_bucket(action: str, role: str) -> dict:
        action_stats = stats.setdefault(
            action,
            {"viewer": _empty_resource_bucket(), "host": _empty_resource_bucket()},
        )
        return action_stats[role]

    for row in rows:
        interaction = row.StreamInteraction
        meta = interaction.metadata_json or {}
        viewer_map = meta.get("viewer", {}) or {}
        host_map = meta.get("host", {}) or {
            token: getattr(interaction, f"{token}_delta", 0.0)
            for token in STREAM_INTERACTION_TOKENS
        }

        if int(interaction.user_id) == uid:
            mccc = round(_safe_float(viewer_map.get("mccc")), 10)
            fuel = round(_safe_float(viewer_map.get("fuel")), 10)
            gas = round(_safe_float(viewer_map.get("gas")), 10)
            bucket = _role_bucket(interaction.action, "viewer")
            bucket["count"] += 1
            bucket["mccc"] = round(bucket["mccc"] + mccc, 10)
            bucket["fuel"] = round(bucket["fuel"] + fuel, 10)
            bucket["gas"] = round(bucket["gas"] + gas, 10)
            total_viewer["count"] += 1
            total_viewer["mccc"] = round(total_viewer["mccc"] + mccc, 10)
            total_viewer["fuel"] = round(total_viewer["fuel"] + fuel, 10)
            total_viewer["gas"] = round(total_viewer["gas"] + gas, 10)
            sia_count_viewer += 1

        if int(row.host_id) == uid:
            mccc = round(_safe_float(host_map.get("mccc")), 10)
            fuel = round(_safe_float(host_map.get("fuel")), 10)
            gas = round(_safe_float(host_map.get("gas")), 10)
            bucket = _role_bucket(interaction.action, "host")
            bucket["count"] += 1
            bucket["mccc"] = round(bucket["mccc"] + mccc, 10)
            bucket["fuel"] = round(bucket["fuel"] + fuel, 10)
            bucket["gas"] = round(bucket["gas"] + gas, 10)
            total_host["count"] += 1
            total_host["mccc"] = round(total_host["mccc"] + mccc, 10)
            total_host["fuel"] = round(total_host["fuel"] + fuel, 10)
            total_host["gas"] = round(total_host["gas"] + gas, 10)
            sia_count_host += 1

    total_overall = _sum_buckets(total_viewer, total_host)

    return {
        "stats": stats,
        "total_viewer": total_viewer,
        "total_host": total_host,
        "total_overall": total_overall,
        "count_viewer": sia_count_viewer,
        "count_host": sia_count_host,
    }


def summarize_user_aia_stats(user_id: int, *, chart_limit: int = 8) -> dict:
    """Advertising interactions — creator spend vs viewer rewards (all time)."""
    from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView

    uid = int(user_id)

    advertiser = Advertiser.query.filter_by(user_id=uid).first()
    creator_campaigns = []
    creator_ids: list[int] = []
    if advertiser:
        creator_campaigns = (
            AdvertisingCampaign.query.filter_by(advertiser_id=advertiser.id)
            .order_by(AdvertisingCampaign.id.desc())
            .all()
        )
        creator_ids = [int(c.id) for c in creator_campaigns]

    creator_names = {int(c.id): (c.title or f"Campaign {c.id}") for c in creator_campaigns}

    creator_rows = []
    if creator_ids:
        creator_rows = (
            db.session.query(
                AdvertisingView.campaign_id.label("cid"),
                func.count(AdvertisingView.id).label("views"),
                func.sum(AdvertisingView.seconds_viewed).label("seconds"),
                func.sum(AdvertisingView.aia_points).label("aia"),
                func.sum(AdvertisingView.reward_mccc).label("mccc"),
                func.sum(AdvertisingView.reward_fuel).label("fuel"),
                func.sum(AdvertisingView.reward_gas).label("gas"),
            )
            .filter(AdvertisingView.campaign_id.in_(creator_ids))
            .group_by(AdvertisingView.campaign_id)
            .all()
        )

    viewer_rows = (
        db.session.query(
            AdvertisingView.campaign_id.label("cid"),
            func.count(AdvertisingView.id).label("views"),
            func.sum(AdvertisingView.seconds_viewed).label("seconds"),
            func.sum(AdvertisingView.aia_points).label("aia"),
            func.sum(AdvertisingView.reward_mccc).label("mccc"),
            func.sum(AdvertisingView.reward_fuel).label("fuel"),
            func.sum(AdvertisingView.reward_gas).label("gas"),
        )
        .filter(AdvertisingView.user_id == uid)
        .group_by(AdvertisingView.campaign_id)
        .all()
    )

    viewer_campaign_ids = [int(r.cid) for r in viewer_rows]
    if viewer_campaign_ids:
        for cid, title in (
            db.session.query(AdvertisingCampaign.id, AdvertisingCampaign.title)
            .filter(AdvertisingCampaign.id.in_(viewer_campaign_ids))
            .all()
        ):
            creator_names.setdefault(int(cid), title or f"Campaign {cid}")

    creator_table = []
    total_creator = {**_empty_resource_bucket(), "aia": 0.0, "seconds": 0.0, "views": 0}
    for row in creator_rows:
        entry = {
            "campaign_id": int(row.cid),
            "name": creator_names.get(int(row.cid), f"Campaign {row.cid}"),
            "views": int(row.views or 0),
            "seconds": round(_safe_float(row.seconds), 4),
            "aia": round(_safe_float(row.aia), 6),
            "mccc": round(_safe_float(row.mccc), 10),
            "fuel": round(_safe_float(row.fuel), 10),
            "gas": round(_safe_float(row.gas), 10),
        }
        creator_table.append(entry)
        total_creator["count"] += entry["views"]
        total_creator["views"] += entry["views"]
        total_creator["seconds"] += entry["seconds"]
        total_creator["aia"] = round(total_creator["aia"] + entry["aia"], 6)
        total_creator["mccc"] = round(total_creator["mccc"] + entry["mccc"], 10)
        total_creator["fuel"] = round(total_creator["fuel"] + entry["fuel"], 10)
        total_creator["gas"] = round(total_creator["gas"] + entry["gas"], 10)
    creator_table.sort(key=lambda x: (x["aia"], x["views"]), reverse=True)

    viewer_table = []
    total_viewer = {**_empty_resource_bucket(), "aia": 0.0, "seconds": 0.0, "views": 0}
    for row in viewer_rows:
        entry = {
            "campaign_id": int(row.cid),
            "name": creator_names.get(int(row.cid), f"Campaign {row.cid}"),
            "views": int(row.views or 0),
            "seconds": round(_safe_float(row.seconds), 4),
            "aia": round(_safe_float(row.aia), 6),
            "mccc": round(_safe_float(row.mccc), 10),
            "fuel": round(_safe_float(row.fuel), 10),
            "gas": round(_safe_float(row.gas), 10),
        }
        viewer_table.append(entry)
        total_viewer["count"] += entry["views"]
        total_viewer["views"] += entry["views"]
        total_viewer["seconds"] += entry["seconds"]
        total_viewer["aia"] = round(total_viewer["aia"] + entry["aia"], 6)
        total_viewer["mccc"] = round(total_viewer["mccc"] + entry["mccc"], 10)
        total_viewer["fuel"] = round(total_viewer["fuel"] + entry["fuel"], 10)
        total_viewer["gas"] = round(total_viewer["gas"] + entry["gas"], 10)
    viewer_table.sort(key=lambda x: (x["aia"], x["views"]), reverse=True)

    chart_stats: dict[str, dict] = {}
    for entry in creator_table:
        name = entry["name"]
        chart_stats.setdefault(name, {"creator": _empty_resource_bucket(), "viewer": _empty_resource_bucket()})
        chart_stats[name]["creator"] = {
            "count": entry["views"],
            "mccc": entry["mccc"],
            "fuel": entry["fuel"],
            "gas": entry["gas"],
            "aia": entry["aia"],
        }
    for entry in viewer_table:
        name = entry["name"]
        chart_stats.setdefault(name, {"creator": _empty_resource_bucket(), "viewer": _empty_resource_bucket()})
        chart_stats[name]["viewer"] = {
            "count": entry["views"],
            "mccc": entry["mccc"],
            "fuel": entry["fuel"],
            "gas": entry["gas"],
            "aia": entry["aia"],
        }

    ranked = sorted(
        chart_stats.items(),
        key=lambda item: (
            _safe_float(item[1]["creator"].get("aia"))
            + _safe_float(item[1]["viewer"].get("aia"))
            + _safe_float(item[1]["creator"].get("mccc"))
            + _safe_float(item[1]["viewer"].get("mccc")),
            item[0],
        ),
        reverse=True,
    )[: max(chart_limit, 0)]
    chart_stats = {name: data for name, data in ranked}

    total_overall = {
        "mccc": round(total_creator["mccc"] + total_viewer["mccc"], 10),
        "fuel": round(total_creator["fuel"] + total_viewer["fuel"], 10),
        "gas": round(total_creator["gas"] + total_viewer["gas"], 10),
        "aia": round(total_creator["aia"] + total_viewer["aia"], 6),
        "views": int(total_creator["views"] + total_viewer["views"]),
    }

    return {
        "creator_campaigns": creator_table,
        "viewer_campaigns": viewer_table,
        "chart_stats": chart_stats,
        "total_creator": total_creator,
        "total_viewer": total_viewer,
        "total_overall": total_overall,
    }
