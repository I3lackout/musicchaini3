"""Insights diary data builder — ported from app_monolith."""

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import Float, Integer, case, cast, func, literal, or_

from extensions import db
from datetime_utils import utc_now_naive, today_berlin, berlin_day_bounds_naive
from routes.constants.constants import LIVE_SESSION_WATCH_REASON
from hybrid_bridge_models import BridgeTransaction, IX3SwapLog, IX3TunnelExchange
from blockchain_models import (
    AdvertisingCampaign,
    AdvertisingView,
    Advertiser,
    LiveSession,
    MusicChainLog,
    PInteraction,
    StreamInteraction,
    TInteraction,
    Track,
    TransactionModel,
    User,
)

IX3_ITC_PURCHASE_REASONS = frozenset({
    "ix3_bridge_convert",
    "ix3_swap_mc_to_itc",
})

IX3_ITC_SALE_REASONS = frozenset({
    "ix3_bridge_return",
    "ix3_swap_itc_to_mc",
    "ix3_bridge_offramp",
})


def _float_amount(value) -> float:
    try:
        return float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _pia_count_expression():
    """Count sent/received PIAs: each row is at least one event; honour pinteraction_count when set."""
    effective = func.coalesce(PInteraction.pinteraction_count, 0)
    return func.coalesce(
        func.sum(
            case(
                (effective > 0, effective),
                else_=literal(1),
            )
        ),
        0,
    )


def _count_pia_sent(user_id: int, start: datetime, end: datetime) -> int:
    table_count = int(
        db.session.query(_pia_count_expression())
        .filter(
            PInteraction.user_id == user_id,
            PInteraction.timestamp >= start,
            PInteraction.timestamp < end,
        )
        .scalar()
        or 0
    )
    if table_count:
        return table_count
    return int(
        db.session.query(func.count(TransactionModel.id))
        .filter(
            TransactionModel.from_user == user_id,
            TransactionModel.tx_type.like("pinteraction_%"),
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        )
        .scalar()
        or 0
    )


def _count_pia_received(user_id: int, start: datetime, end: datetime) -> int:
    table_count = int(
        db.session.query(_pia_count_expression())
        .filter(
            PInteraction.target_user_id == user_id,
            PInteraction.timestamp >= start,
            PInteraction.timestamp < end,
        )
        .scalar()
        or 0
    )
    if table_count:
        return table_count
    return int(
        db.session.query(func.count(TransactionModel.id))
        .filter(
            TransactionModel.to_user == user_id,
            TransactionModel.tx_type.like("pinteraction_%"),
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        )
        .scalar()
        or 0
    )


def _log_matches_itc_event(log, itc_amount: float, event_ts: datetime, tolerance_sec: int = 120) -> bool:
    if not log or not event_ts:
        return False
    if abs(_float_amount(log.itc_delta) - itc_amount) > 1e-6:
        return False
    if not log.timestamp:
        return False
    return abs((log.timestamp - event_ts).total_seconds()) <= tolerance_sec


def _format_ix3_event(event_type: str, timestamp, itc_delta: float, mccc_delta: float = 0.0, label: str = "") -> dict:
    ts = timestamp.isoformat() if timestamp else None
    itc = _float_amount(itc_delta)
    mccc = _float_amount(mccc_delta)
    if not label:
        if event_type == "bridge_convert":
            label = f"IX3 bridge: {_float_amount(mccc):.7f} McCC → +{itc:.7f} ITC"
        elif event_type == "bridge_return":
            label = f"IX3 bridge: -{abs(itc):.7f} ITC → +{_float_amount(mccc):.7f} McCC"
        elif event_type == "tunnel_convert":
            label = f"IX3 exchange: {_float_amount(mccc):.7f} McCC → +{itc:.7f} ITC"
        elif event_type == "swap_mc_to_itc":
            label = f"IX3 swap: {_float_amount(mccc):.7f} MC → +{itc:.7f} ITC"
        elif event_type == "swap_itc_to_mc":
            label = f"IX3 swap: -{abs(itc):.7f} ITC → +{_float_amount(mccc):.7f} MC"
        else:
            label = f"IX3 ITC event ({event_type})"
    return {
        "type": event_type,
        "timestamp": ts,
        "itc": itc,
        "mccc": mccc,
        "label": label,
    }


def _collect_ix3_itc_events(user_id: int, start_dt: datetime, end_dt: datetime):
    """Gather IX3 ITC purchase/sale events from bridge tables and MusicChainLog."""
    events_by_day = defaultdict(list)
    covered_keys = set()

    logs = (
        MusicChainLog.query
        .filter(MusicChainLog.user_id == user_id)
        .filter(MusicChainLog.timestamp >= start_dt, MusicChainLog.timestamp < end_dt)
        .filter(MusicChainLog.reason.in_(tuple(IX3_ITC_PURCHASE_REASONS | IX3_ITC_SALE_REASONS)))
        .order_by(MusicChainLog.timestamp.asc())
        .all()
    )
    for log in logs:
        day_key = log.timestamp.date().isoformat() if log.timestamp else None
        if not day_key:
            continue
        reason = log.reason or ""
        if reason in IX3_ITC_PURCHASE_REASONS:
            event_type = "bridge_convert" if reason == "ix3_bridge_convert" else "swap_mc_to_itc"
        else:
            event_type = "bridge_return" if reason == "ix3_bridge_return" else "swap_itc_to_mc"
        events_by_day[day_key].append(
            _format_ix3_event(
                event_type,
                log.timestamp,
                _float_amount(log.itc_delta),
                _float_amount(log.mccc_delta),
            )
        )
        covered_keys.add(("log", log.id))

    bridge_rows = (
        BridgeTransaction.query
        .filter(BridgeTransaction.user_id == user_id)
        .filter(BridgeTransaction.created_at >= start_dt, BridgeTransaction.created_at < end_dt)
        .filter(BridgeTransaction.itc_generated > 0)
        .order_by(BridgeTransaction.created_at.asc())
        .all()
    )
    for tx in bridge_rows:
        itc_amount = _float_amount(tx.itc_generated)
        if not itc_amount:
            continue
        if any(_log_matches_itc_event(log, itc_amount, tx.created_at) for log in logs):
            continue
        day_key = tx.created_at.date().isoformat() if tx.created_at else None
        if not day_key:
            continue
        direction = (tx.direction or "").lower()
        if direction == "ascend":
            event_type = "bridge_convert"
            itc_delta = itc_amount
            mccc_delta = -_float_amount(tx.mccc_used)
        elif direction == "return":
            event_type = "bridge_return"
            itc_delta = -itc_amount
            mccc_delta = _float_amount(tx.mccc_used)
        else:
            continue
        dedupe_key = ("bridge", tx.id)
        if dedupe_key in covered_keys:
            continue
        covered_keys.add(dedupe_key)
        events_by_day[day_key].append(
            _format_ix3_event(event_type, tx.created_at, itc_delta, mccc_delta)
        )

    tunnel_rows = (
        IX3TunnelExchange.query
        .filter(IX3TunnelExchange.user_id == user_id)
        .filter(IX3TunnelExchange.created_at >= start_dt, IX3TunnelExchange.created_at < end_dt)
        .filter(IX3TunnelExchange.direction == "convert")
        .filter(IX3TunnelExchange.amount_itc > 0)
        .order_by(IX3TunnelExchange.created_at.asc())
        .all()
    )
    for tx in tunnel_rows:
        itc_amount = _float_amount(tx.amount_itc)
        if any(_log_matches_itc_event(log, itc_amount, tx.created_at) for log in logs):
            continue
        day_key = tx.created_at.date().isoformat() if tx.created_at else None
        if not day_key:
            continue
        dedupe_key = ("tunnel", tx.id)
        if dedupe_key in covered_keys:
            continue
        covered_keys.add(dedupe_key)
        events_by_day[day_key].append(
            _format_ix3_event(
                "tunnel_convert",
                tx.created_at,
                itc_amount,
                -_float_amount(tx.amount_mccc),
            )
        )

    swap_rows = (
        IX3SwapLog.query
        .filter(IX3SwapLog.user_id == user_id)
        .filter(IX3SwapLog.created_at >= start_dt, IX3SwapLog.created_at < end_dt)
        .filter(IX3SwapLog.to_symbol == "ITC")
        .order_by(IX3SwapLog.created_at.asc())
        .all()
    )
    for swap in swap_rows:
        itc_amount = _float_amount(swap.amount_out)
        if any(_log_matches_itc_event(log, itc_amount, swap.created_at) for log in logs):
            continue
        day_key = swap.created_at.date().isoformat() if swap.created_at else None
        if not day_key:
            continue
        dedupe_key = ("swap", swap.id)
        if dedupe_key in covered_keys:
            continue
        covered_keys.add(dedupe_key)
        events_by_day[day_key].append(
            _format_ix3_event(
                "swap_mc_to_itc",
                swap.created_at,
                itc_amount,
                -_float_amount(swap.amount_in),
                label=f"IX3 swap: {_float_amount(swap.amount_in):.7f} {swap.from_symbol} → +{itc_amount:.7f} ITC",
            )
        )

    for day_events in events_by_day.values():
        day_events.sort(key=lambda item: item.get("timestamp") or "")
    return events_by_day


def _apply_resource_delta(
    resource_day,
    day_activist,
    day_activist_gain,
    day_activist_loss,
    day_passivist,
    day_passivist_gain,
    day_passivist_loss,
    activist_resources,
    passivist_resources,
    resource_key: str,
    delta: float,
):
    resource_day[resource_key] += delta
    if delta >= 0:
        passivist_resources[resource_key] += delta
        day_passivist[resource_key] += delta
        day_passivist_gain[resource_key] += delta
    else:
        activist_resources[resource_key] += delta
        day_activist[resource_key] += delta
        day_activist_loss[resource_key] += delta


def _apply_supplemental_ix3_deltas(day_logs, day_events, resource_day, day_activist, day_activist_gain,
                                   day_activist_loss, day_passivist, day_passivist_gain, day_passivist_loss,
                                   activist_resources, passivist_resources):
    """Backfill resource totals from IX3 tables when MusicChainLog entries are missing."""
    for event in day_events:
        itc_delta = _float_amount(event.get("itc"))
        mccc_delta = _float_amount(event.get("mccc"))
        if itc_delta and not any(_log_matches_itc_event(log, itc_delta, _parse_event_ts(event)) for log in day_logs):
            _apply_resource_delta(
                resource_day, day_activist, day_activist_gain, day_activist_loss,
                day_passivist, day_passivist_gain, day_passivist_loss,
                activist_resources, passivist_resources, "itc", itc_delta,
            )
        if mccc_delta and not any(
            abs(_float_amount(log.mccc_delta) - mccc_delta) < 1e-6 for log in day_logs
        ):
            _apply_resource_delta(
                resource_day, day_activist, day_activist_gain, day_activist_loss,
                day_passivist, day_passivist_gain, day_passivist_loss,
                activist_resources, passivist_resources, "mccc", mccc_delta,
            )


def _parse_event_ts(event: dict):
    raw = event.get("timestamp")
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return None


def _sum_user_session_playtime(user_id: int, start: datetime, end: datetime) -> float:
    """Sum live-session watch seconds for a viewer from watchtime viewer txs."""
    nested_seconds = cast(
        func.json_extract(TransactionModel.data, "$.data.watch_time_seconds"),
        Float,
    )
    top_seconds = cast(
        func.json_extract(TransactionModel.data, "$.watch_time_seconds"),
        Float,
    )
    watch_seconds_expr = func.coalesce(nested_seconds, top_seconds, 0.0)
    nested_viewer = cast(func.json_extract(TransactionModel.data, "$.data.viewer_id"), Integer)
    viewer_id_expr = cast(func.json_extract(TransactionModel.data, "$.viewer_id"), Integer)
    return float(
        db.session.query(func.coalesce(func.sum(watch_seconds_expr), 0.0))
        .filter(
            TransactionModel.tx_type.like("live_session_watchtime_viewer%"),
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
            or_(
                TransactionModel.from_user == user_id,
                TransactionModel.user_id == user_id,
                viewer_id_expr == user_id,
                nested_viewer == user_id,
            ),
        )
        .scalar()
        or 0.0
    )

def build_insights_diary(user, days: int = 31):
    """Compile per-day metrics, resources, playtime and counterparties for a user."""
    try:
        days = max(1, min(int(days or 1), 90))
        today = today_berlin()
        start_day = today - timedelta(days=days - 1)
        start_dt, _ = berlin_day_bounds_naive(start_day)
        _, end_dt = berlin_day_bounds_naive(today)

        diary_rows = []

        outbound_map = defaultdict(lambda: {
            "pia": 0.0,
            "tia": 0.0,
            "playtime_tracks": 0.0,
            "playtime_ads": 0.0,
            "playtime_live": 0.0,
            "sia_points": 0.0,
            "aia_points": 0.0,
        })
        inbound_map = defaultdict(lambda: {
            "pia": 0.0,
            "tia": 0.0,
            "playtime_tracks": 0.0,
            "playtime_ads": 0.0,
            "playtime_live": 0.0,
            "sia_points": 0.0,
            "aia_points": 0.0,
        })

        activist_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
        passivist_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}

        ix3_events_by_day = _collect_ix3_itc_events(user.id, start_dt, end_dt)

        for offset in range(days):
            day = start_day + timedelta(days=offset)
            day_start, day_end = berlin_day_bounds_naive(day)

            logs = (
                MusicChainLog.query
                .filter(MusicChainLog.user_id == user.id)
                .filter(MusicChainLog.timestamp >= day_start, MusicChainLog.timestamp < day_end)
                .all()
            )

            resource_day = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
            day_activist = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
            day_activist_gain = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
            day_activist_loss = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
            day_passivist = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
            day_passivist_gain = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
            day_passivist_loss = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
            live_playtime_out = 0.0

            for log in logs:
                mccc_delta = float(log.mccc_delta or 0.0)
                fuel_delta = float(log.fuel_delta or 0.0)
                gas_delta = float(log.gas_delta or 0.0)
                itc_delta = float(log.itc_delta or 0.0)

                resource_day["mccc"] += mccc_delta
                resource_day["fuel"] += fuel_delta
                resource_day["gas"] += gas_delta
                resource_day["itc"] += itc_delta

                if mccc_delta >= 0:
                    passivist_resources["mccc"] += mccc_delta
                    day_passivist["mccc"] += mccc_delta
                    day_passivist_gain["mccc"] += mccc_delta
                else:
                    activist_resources["mccc"] += mccc_delta
                    day_activist["mccc"] += mccc_delta
                    day_activist_loss["mccc"] += mccc_delta

                if fuel_delta >= 0:
                    passivist_resources["fuel"] += fuel_delta
                    day_passivist["fuel"] += fuel_delta
                    day_passivist_gain["fuel"] += fuel_delta
                else:
                    activist_resources["fuel"] += fuel_delta
                    day_activist["fuel"] += fuel_delta
                    day_activist_loss["fuel"] += fuel_delta

                if gas_delta >= 0:
                    passivist_resources["gas"] += gas_delta
                    day_passivist["gas"] += gas_delta
                    day_passivist_gain["gas"] += gas_delta
                else:
                    activist_resources["gas"] += gas_delta
                    day_activist["gas"] += gas_delta
                    day_activist_loss["gas"] += gas_delta

                if itc_delta >= 0:
                    passivist_resources["itc"] += itc_delta
                    day_passivist["itc"] += itc_delta
                    day_passivist_gain["itc"] += itc_delta
                else:
                    activist_resources["itc"] += itc_delta
                    day_activist["itc"] += itc_delta
                    day_activist_loss["itc"] += itc_delta

                if not log.reason:
                    continue
                
                # Skip data parsing since data column doesn't exist
                if log.reason == LIVE_SESSION_WATCH_REASON:
                    # Count live session watches without parsing data
                    if log.user_id and log.user_id != user.id:
                        outbound_map[log.user_id]["playtime_live"] += 60  # Default 60 seconds per session
                        live_playtime_out += 60

            day_key = day.strftime("%Y-%m-%d")
            day_ix3_events = ix3_events_by_day.get(day_key, [])
            _apply_supplemental_ix3_deltas(
                logs,
                day_ix3_events,
                resource_day,
                day_activist,
                day_activist_gain,
                day_activist_loss,
                day_passivist,
                day_passivist_gain,
                day_passivist_loss,
                activist_resources,
                passivist_resources,
            )

            track_playtime = db.session.query(
                func.coalesce(
                    func.sum(
                        cast(func.json_extract(TransactionModel.data, '$.delta_playtime'), Float)
                    ),
                    0.0
                )
            ).filter(
                TransactionModel.tx_type == "listen_summary",
                TransactionModel.timestamp >= day_start,
                TransactionModel.timestamp < day_end,
                cast(func.json_extract(TransactionModel.data, '$.listener_id'), Integer) == user.id
            ).scalar() or 0.0

            ads_playtime = db.session.query(
                func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0)
            ).filter(
                AdvertisingView.user_id == user.id,
                AdvertisingView.timestamp >= day_start,
                AdvertisingView.timestamp < day_end
            ).scalar() or 0.0

            session_playtime = _sum_user_session_playtime(user.id, day_start, day_end)

            pia_sent = _count_pia_sent(user.id, day_start, day_end)
            pia_received = _count_pia_received(user.id, day_start, day_end)

            tia_sent = db.session.query(func.count(TInteraction.id)).filter(
                TInteraction.user_id == user.id,
                TInteraction.timestamp >= day_start,
                TInteraction.timestamp < day_end
            ).scalar() or 0

            tia_received = db.session.query(func.count(TInteraction.id)).filter(
                TInteraction.track_owner_id == user.id,
                TInteraction.timestamp >= day_start,
                TInteraction.timestamp < day_end
            ).scalar() or 0

            sia_points_viewer = db.session.query(
                func.coalesce(func.sum(StreamInteraction.points), 0.0)
            ).filter(
                StreamInteraction.user_id == user.id,
                StreamInteraction.timestamp >= day_start,
                StreamInteraction.timestamp < day_end
            ).scalar() or 0.0

            aia_points_viewer = db.session.query(
                func.coalesce(func.sum(AdvertisingView.aia_points), 0.0)
            ).filter(
                AdvertisingView.user_id == user.id,
                AdvertisingView.timestamp >= day_start,
                AdvertisingView.timestamp < day_end
            ).scalar() or 0.0

            diary_rows.append({
                "date": day.strftime('%Y-%m-%d'),
                "resources": {k: float(v) for k, v in resource_day.items()},
                "activist": {k: float(day_activist[k]) for k in ("mccc", "fuel", "gas", "itc")},
                "activist_gains": {k: float(day_activist_gain[k]) for k in ("mccc", "fuel", "gas", "itc")},
                "activist_losses": {k: float(day_activist_loss[k]) for k in ("mccc", "fuel", "gas", "itc")},
                "passivist": {k: float(day_passivist[k]) for k in ("mccc", "fuel", "gas", "itc")},
                "passivist_gains": {k: float(day_passivist_gain[k]) for k in ("mccc", "fuel", "gas", "itc")},
                "passivist_losses": {k: float(day_passivist_loss[k]) for k in ("mccc", "fuel", "gas", "itc")},
                "ix3_events": day_ix3_events,

                "playtime": {
                    "tracks": float(track_playtime or 0.0),
                    "ads": float(ads_playtime or 0.0),
                    "live": float(live_playtime_out or 0.0),
                    "sessions": float(session_playtime or 0.0),
                },
                "interactions": {
                    "pia_sent": int(pia_sent or 0),
                    "pia_received": int(pia_received or 0),
                    "tia_sent": int(tia_sent or 0),
                    "tia_received": int(tia_received or 0),
                    "sia_points": float(sia_points_viewer or 0.0),
                    "aia_points": float(aia_points_viewer or 0.0),
                }
            })

        def add_metric(container, counterpart_id, key, amount):
            if not counterpart_id or counterpart_id == user.id:
                return
            container[int(counterpart_id)][key] += float(amount or 0.0)

        # Outbound counterpart data
        for cp, value in db.session.query(
            PInteraction.target_user_id,
            _pia_count_expression(),
        ).filter(
            PInteraction.user_id == user.id,
            PInteraction.timestamp >= start_dt,
            PInteraction.timestamp < end_dt
        ).group_by(PInteraction.target_user_id):
            add_metric(outbound_map, cp, "pia", value)

        for cp, value in db.session.query(
            PInteraction.user_id,
            _pia_count_expression(),
        ).filter(
            PInteraction.target_user_id == user.id,
            PInteraction.timestamp >= start_dt,
            PInteraction.timestamp < end_dt
        ).group_by(PInteraction.user_id):
            add_metric(inbound_map, cp, "pia", value)

        for cp, value in db.session.query(
            TInteraction.track_owner_id,
            func.count(TInteraction.id)
        ).filter(
            TInteraction.user_id == user.id,
            TInteraction.timestamp >= start_dt,
            TInteraction.timestamp < end_dt
        ).group_by(TInteraction.track_owner_id):
            add_metric(outbound_map, cp, "tia", value)

        for cp, value in db.session.query(
            TInteraction.user_id,
            func.count(TInteraction.id)
        ).filter(
            TInteraction.track_owner_id == user.id,
            TInteraction.timestamp >= start_dt,
            TInteraction.timestamp < end_dt
        ).group_by(TInteraction.user_id):
            add_metric(inbound_map, cp, "tia", value)

        listener_id_expr = cast(func.json_extract(TransactionModel.data, '$.listener_id'), Integer)
        creator_id_expr = cast(func.json_extract(TransactionModel.data, '$.creator_id'), Integer)
        delta_playtime_expr = cast(func.json_extract(TransactionModel.data, '$.delta_playtime'), Float)

        outbound_playtime_rows = db.session.query(
            creator_id_expr,
            func.coalesce(func.sum(delta_playtime_expr), 0.0)
        ).filter(
            TransactionModel.tx_type == "listen_summary",
            TransactionModel.timestamp >= start_dt,
            TransactionModel.timestamp < end_dt,
            listener_id_expr == user.id
        ).group_by(creator_id_expr).all()

        for cp, value in outbound_playtime_rows:
            add_metric(outbound_map, cp, "playtime_tracks", value)

        inbound_playtime_rows = db.session.query(
            listener_id_expr,
            func.coalesce(func.sum(delta_playtime_expr), 0.0)
        ).filter(
            TransactionModel.tx_type == "listen_summary",
            TransactionModel.timestamp >= start_dt,
            TransactionModel.timestamp < end_dt,
            creator_id_expr == user.id
        ).group_by(listener_id_expr).all()

        for cp, value in inbound_playtime_rows:
            add_metric(inbound_map, cp, "playtime_tracks", value)

        ad_view_base = db.session.query(
            AdvertisingView,
            AdvertisingCampaign,
            Advertiser
        ).join(AdvertisingCampaign, AdvertisingCampaign.id == AdvertisingView.campaign_id)

        for cp, seconds, points in ad_view_base.join(Advertiser, Advertiser.id == AdvertisingCampaign.advertiser_id).with_entities(
            Advertiser.user_id,
            func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0),
            func.coalesce(func.sum(AdvertisingView.aia_points), 0.0)
        ).filter(
            AdvertisingView.user_id == user.id,
            AdvertisingView.timestamp >= start_dt,
            AdvertisingView.timestamp < end_dt
        ).group_by(Advertiser.user_id):
            add_metric(outbound_map, cp, "playtime_ads", seconds)
            add_metric(outbound_map, cp, "aia_points", points)

        for cp, seconds, points in ad_view_base.join(Advertiser, Advertiser.id == AdvertisingCampaign.advertiser_id).with_entities(
            AdvertisingView.user_id,
            func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0),
            func.coalesce(func.sum(AdvertisingView.aia_points), 0.0)
        ).filter(
            Advertiser.user_id == user.id,
            AdvertisingView.timestamp >= start_dt,
            AdvertisingView.timestamp < end_dt
        ).group_by(AdvertisingView.user_id):
            add_metric(inbound_map, cp, "playtime_ads", seconds)
            add_metric(inbound_map, cp, "aia_points", points)

        for cp, points in db.session.query(
            LiveSession.host_id,
            func.coalesce(func.sum(StreamInteraction.points), 0.0)
        ).join(LiveSession, LiveSession.id == StreamInteraction.session_id).filter(
            StreamInteraction.user_id == user.id,
            StreamInteraction.timestamp >= start_dt,
            StreamInteraction.timestamp < end_dt
        ).group_by(LiveSession.host_id):
            add_metric(outbound_map, cp, "sia_points", points)

        for cp, points in db.session.query(
            StreamInteraction.user_id,
            func.coalesce(func.sum(StreamInteraction.points), 0.0)
        ).join(LiveSession, LiveSession.id == StreamInteraction.session_id).filter(
            LiveSession.host_id == user.id,
            StreamInteraction.timestamp >= start_dt,
            StreamInteraction.timestamp < end_dt
        ).group_by(StreamInteraction.user_id):
            add_metric(inbound_map, cp, "sia_points", points)

        all_counterparty_ids = set(outbound_map.keys()) | set(inbound_map.keys())
        counterparty_map = {}
        if all_counterparty_ids:
            counterparty_map = {
                int(uid): uname
                for uid, uname in db.session.query(User.id, User.username)
                .filter(User.id.in_(all_counterparty_ids))
                .all()
            }

        def convert_counterparts(container):
            entries = []
            for uid, metrics in container.items():
                if uid == user.id:
                    continue
                entry = dict(metrics)
                entry["user_id"] = uid
                entry["username"] = counterparty_map.get(uid, f"User #{uid}")
                entry["score"] = (
                    float(entry.get("pia") or 0.0)
                    + float(entry.get("tia") or 0.0)
                    + (float(entry.get("playtime_tracks") or 0.0) / 60.0)
                    + (float(entry.get("playtime_ads") or 0.0) / 60.0)
                    + (float(entry.get("playtime_live") or 0.0) / 60.0)
                    + float(entry.get("sia_points") or 0.0)
                    + (float(entry.get("aia_points") or 0.0) / 10.0)
                )
                entries.append(entry)
            entries.sort(key=lambda item: item.get("score", 0.0), reverse=True)
            return entries[:13]

        leaderboards = {
            "outbound": convert_counterparts(outbound_map),
            "inbound": convert_counterparts(inbound_map),
            "resources": {
                "activist": activist_resources,
                "passivist": passivist_resources,
            },
        }

        playtime_totals = diary_rows[-1]["playtime"] if diary_rows else {
            "tracks": 0.0, "ads": 0.0, "live": 0.0, "sessions": 0.0,
        }

        return {
            "rows": diary_rows,
            "leaderboards": leaderboards,
            "playtime_totals": playtime_totals,
        }
    except Exception as e:
        print(f"[⚠️ build_insights_diary error] {e}")
        empty_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
        return {
            "rows": [],
            "leaderboards": {
                "outbound": [],
                "inbound": [],
                "resources": {"activist": dict(empty_resources), "passivist": dict(empty_resources)},
            },
            "playtime_totals": {"tracks": 0.0, "ads": 0.0, "live": 0.0, "sessions": 0.0},
        }


