"""Helpers for /dashboard/live and /live_metrics_global."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func

from extensions import db


def _safe_int(value, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _snapshot_minute_bucket(snapshot) -> dict[str, Any]:
    if not snapshot:
        return {
            "active_listeners": 0,
            "current_sessions": 0,
            "active_tracks": 0,
            "global_mccc_per_min": 0.0,
            "user_mccc_flow": 0.0,
            "user_fuel_flow": 0.0,
            "user_gas_flow": 0.0,
            "global_mccc_flow": 0.0,
            "global_fuel_flow": 0.0,
            "global_gas_flow": 0.0,
            "live_interactions_per_min": 0,
            "live_likes_per_min": 0,
            "live_boosts_per_min": 0,
            "live_follows_per_min": 0,
            "live_downloads_per_min": 0,
            "live_comments_per_min": 0,
            "api_calls_per_min": 0,
            "db_queries_per_min": 0,
            "blockchain_writes_per_min": 0,
            "resource_updates_per_min": 0,
            "ad_impressions_per_min": 0,
            "ad_clicks_per_min": 0,
            "ad_revenue_per_min": 0.0,
            "playlist_likes_per_min": 0,
            "playlist_follows_per_min": 0,
            "playlist_favourites_per_min": 0,
            "playlist_boosts_per_min": 0,
            "avg_listen_time": 0.0,
        }

    global_mccc = _safe_float(getattr(snapshot, "blockchain_mccc_per_min", None))
    if not global_mccc:
        global_mccc = _safe_float(snapshot.global_mccc_per_min)

    return {
        "active_listeners": _safe_int(snapshot.active_listeners),
        "current_sessions": _safe_int(snapshot.current_sessions),
        "active_tracks": _safe_int(snapshot.active_tracks),
        "global_mccc_per_min": _safe_float(snapshot.global_mccc_per_min),
        "user_mccc_flow": _safe_float(snapshot.user_mccc_flow),
        "user_fuel_flow": _safe_float(snapshot.user_fuel_flow),
        "user_gas_flow": _safe_float(snapshot.user_gas_flow),
        "global_mccc_flow": global_mccc,
        "global_fuel_flow": _safe_float(getattr(snapshot, "blockchain_fuel_per_min", 0)),
        "global_gas_flow": _safe_float(getattr(snapshot, "blockchain_gas_per_min", 0)),
        "live_interactions_per_min": _safe_int(snapshot.live_interactions_per_min),
        "live_likes_per_min": _safe_int(snapshot.live_likes_per_min),
        "live_boosts_per_min": _safe_int(snapshot.live_boosts_per_min),
        "live_follows_per_min": _safe_int(snapshot.live_follows_per_min),
        "live_downloads_per_min": _safe_int(snapshot.live_downloads_per_min),
        "live_comments_per_min": _safe_int(snapshot.live_comments_per_min),
        "api_calls_per_min": _safe_int(snapshot.api_calls_per_min),
        "db_queries_per_min": _safe_int(snapshot.db_queries_per_min),
        "blockchain_writes_per_min": _safe_int(snapshot.blockchain_writes_per_min),
        "resource_updates_per_min": _safe_int(snapshot.resource_updates_per_min),
        "ad_impressions_per_min": _safe_int(snapshot.ad_impressions_per_min),
        "ad_clicks_per_min": _safe_int(snapshot.ad_clicks_per_min),
        "ad_revenue_per_min": _safe_float(snapshot.ad_revenue_per_min),
        "playlist_likes_per_min": _safe_int(getattr(snapshot, "playlist_likes_per_min", 0)),
        "playlist_follows_per_min": _safe_int(getattr(snapshot, "playlist_follows_per_min", 0)),
        "playlist_favourites_per_min": _safe_int(getattr(snapshot, "playlist_favourites_per_min", 0)),
        "playlist_boosts_per_min": _safe_int(getattr(snapshot, "playlist_boosts_per_min", 0)),
        "avg_listen_time": 0.0,
    }


def _count_tias(TInteraction, start: datetime, end: datetime | None, interaction_type: str) -> int:
    query = db.session.query(TInteraction).filter(
        TInteraction.timestamp >= start,
        TInteraction.interaction_type == interaction_type,
    )
    if end is not None:
        query = query.filter(TInteraction.timestamp < end)
    return query.count()


def _count_since(model, time_column, start: datetime, end: datetime | None = None, *filters) -> int:
    if model is None:
        return 0
    query = db.session.query(model).filter(time_column >= start)
    for clause in filters:
        query = query.filter(clause)
    if end is not None:
        query = query.filter(time_column < end)
    return query.count()


def _ki_ix_module_metrics(*, total: int, recent_hour: int, recent_day: int, recent_minute: int, index_limit: int = 50) -> dict[str, int]:
    return {
        "total_indexed": _safe_int(total),
        "recent_hour": _safe_int(recent_hour),
        "recent_day": _safe_int(recent_day),
        "recent_minute": _safe_int(recent_minute),
        "index_cursor": _safe_int(min(total, index_limit)),
    }


def _empty_ki_ix_module_metrics() -> dict[str, int]:
    return _ki_ix_module_metrics(total=0, recent_hour=0, recent_day=0, recent_minute=0)


def build_ki_ix_metrics() -> dict[str, Any]:
    """Aggregate KI-IX index metrics from the same DB sources as /api/ki-index/*."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    one_minute_ago = now - timedelta(minutes=1)
    one_hour_ago = now - timedelta(hours=1)
    one_day_ago = now - timedelta(days=1)

    try:
        from blockchain_models import (
            Track,
            User,
            UserListening,
            LiveSession,
            AdvertisingCampaign,
            TradeOffer,
            Trade,
            TInteraction,
            TrackBlock,
        )
    except Exception:
        return empty_ki_ix_metrics()

    try:
        from i3_blockchain_pipeline import I3Block
    except Exception:
        I3Block = None

    listening_ts = getattr(UserListening, "timestamp", None) or UserListening.listened_at

    stream_total = db.session.query(UserListening).count()
    stream_hour = _count_since(UserListening, listening_ts, one_hour_ago)
    stream_day = _count_since(UserListening, listening_ts, one_day_ago)
    stream_minute = _count_since(UserListening, listening_ts, one_minute_ago)

    library_total = db.session.query(Track).filter(Track.is_deleted == False).count()
    library_hour = _count_since(Track, Track.uploaded_at, one_hour_ago, None, Track.is_deleted == False)
    library_day = _count_since(Track, Track.uploaded_at, one_day_ago, None, Track.is_deleted == False)
    library_minute = _count_since(Track, Track.uploaded_at, one_minute_ago, None, Track.is_deleted == False)

    live_total = db.session.query(LiveSession).count()
    live_active = db.session.query(LiveSession).filter(LiveSession.is_active == True).count()
    live_hour = _count_since(LiveSession, LiveSession.start_time, one_hour_ago)
    live_day = _count_since(LiveSession, LiveSession.start_time, one_day_ago)
    live_minute = _count_since(LiveSession, LiveSession.start_time, one_minute_ago)

    ad_total = db.session.query(AdvertisingCampaign).count()
    ad_active = db.session.query(AdvertisingCampaign).filter(AdvertisingCampaign.is_active == True).count()
    ad_hour = _count_since(AdvertisingCampaign, AdvertisingCampaign.created_at, one_hour_ago)
    ad_day = _count_since(AdvertisingCampaign, AdvertisingCampaign.created_at, one_day_ago)
    ad_minute = _count_since(AdvertisingCampaign, AdvertisingCampaign.created_at, one_minute_ago)

    trade_offer_total = db.session.query(TradeOffer).count()
    trade_offer_open = db.session.query(TradeOffer).filter(TradeOffer.status == "open").count()
    trade_total = db.session.query(Trade).count()
    trade_hour = _count_since(Trade, Trade.timestamp, one_hour_ago)
    trade_day = _count_since(Trade, Trade.timestamp, one_day_ago)
    trade_minute = _count_since(Trade, Trade.timestamp, one_minute_ago)

    i3_blocks = db.session.query(I3Block).count() if I3Block is not None else 0
    track_blocks = db.session.query(TrackBlock).count()
    blockchain_total = i3_blocks + track_blocks
    blockchain_hour = (
        _count_since(I3Block, I3Block.created_at, one_hour_ago) if I3Block is not None else 0
    ) + _count_since(TrackBlock, TrackBlock.timestamp, one_hour_ago)
    blockchain_day = (
        _count_since(I3Block, I3Block.created_at, one_day_ago) if I3Block is not None else 0
    ) + _count_since(TrackBlock, TrackBlock.timestamp, one_day_ago)
    blockchain_minute = (
        _count_since(I3Block, I3Block.created_at, one_minute_ago) if I3Block is not None else 0
    ) + _count_since(TrackBlock, TrackBlock.timestamp, one_minute_ago)

    feed_hour = library_hour + _count_since(TInteraction, TInteraction.timestamp, one_hour_ago)
    feed_day = library_day + _count_since(TInteraction, TInteraction.timestamp, one_day_ago)
    feed_minute = library_minute + _count_since(TInteraction, TInteraction.timestamp, one_minute_ago)
    feed_total = library_total + db.session.query(TInteraction).count()

    return {
        "overview": {
            "total_tracks": library_total,
            "total_users": db.session.query(User).filter(User.is_deleted == False).count(),
            "active_live_sessions": live_active,
            "total_listens": stream_total,
            "total_interactions": db.session.query(TInteraction).count(),
            "active_campaigns": ad_active,
            "open_trade_offers": trade_offer_open,
            "total_blocks": blockchain_total,
            "total_trade_offers": trade_offer_total,
            "executed_trades": trade_total,
        },
        "modules": {
            "stream": _ki_ix_module_metrics(
                total=stream_total,
                recent_hour=stream_hour,
                recent_day=stream_day,
                recent_minute=stream_minute,
            ),
            "library": _ki_ix_module_metrics(
                total=library_total,
                recent_hour=library_hour,
                recent_day=library_day,
                recent_minute=library_minute,
            ),
            "live": _ki_ix_module_metrics(
                total=live_total,
                recent_hour=live_hour,
                recent_day=live_day,
                recent_minute=live_minute,
            ),
            "advertising": _ki_ix_module_metrics(
                total=ad_total,
                recent_hour=ad_hour,
                recent_day=ad_day,
                recent_minute=ad_minute,
            ),
            "trading": _ki_ix_module_metrics(
                total=trade_offer_total + trade_total,
                recent_hour=trade_hour,
                recent_day=trade_day,
                recent_minute=trade_minute,
            ),
            "blockchain": _ki_ix_module_metrics(
                total=blockchain_total,
                recent_hour=blockchain_hour,
                recent_day=blockchain_day,
                recent_minute=blockchain_minute,
            ),
            "feed": _ki_ix_module_metrics(
                total=feed_total,
                recent_hour=feed_hour,
                recent_day=feed_day,
                recent_minute=feed_minute,
            ),
        },
        "timestamp": now.isoformat(),
    }


def empty_ki_ix_metrics() -> dict[str, Any]:
    empty_module = _empty_ki_ix_module_metrics()
    return {
        "overview": {
            "total_tracks": 0,
            "total_users": 0,
            "active_live_sessions": 0,
            "total_listens": 0,
            "total_interactions": 0,
            "active_campaigns": 0,
            "open_trade_offers": 0,
            "total_blocks": 0,
            "total_trade_offers": 0,
            "executed_trades": 0,
        },
        "modules": {
            "stream": empty_module.copy(),
            "library": empty_module.copy(),
            "live": empty_module.copy(),
            "advertising": empty_module.copy(),
            "trading": empty_module.copy(),
            "blockchain": empty_module.copy(),
            "feed": empty_module.copy(),
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _listening_window_metrics(UserListening, start: datetime, end: datetime | None) -> dict[str, float]:
    query = db.session.query(
        func.coalesce(func.sum(UserListening.playtime), 0.0),
        func.coalesce(func.sum(UserListening.listenings), 0),
        func.count(func.distinct(UserListening.user_id)),
    ).filter(UserListening.timestamp >= start)
    if end is not None:
        query = query.filter(UserListening.timestamp < end)

    total_playtime, total_listenings, unique_listeners = query.one()
    total_playtime = _safe_float(total_playtime)
    total_listenings = _safe_int(total_listenings)
    avg_listen_time = (total_playtime / total_listenings) if total_listenings else 0.0
    return {
        "total_listen_hours": total_playtime / 3600.0,
        "avg_listen_time": avg_listen_time,
        "unique_listeners": unique_listeners,
        "total_listenings": total_listenings,
    }


PIA_TYPES = (
    "stalk",
    "favourite",
    "hugg",
    "promote",
    "inspire",
    "mentor",
    "send_gift",
    "propose_trade",
    "collab_request",
    "remix_request",
    "peek",
    "mindblown",
)

SIA_INTERACTION_TYPES = ("love", "boost", "tip")


def _count_in_window(model, start: datetime, end: datetime | None, **filters) -> int:
    query = db.session.query(model).filter(model.timestamp >= start)
    if end is not None:
        query = query.filter(model.timestamp < end)
    for key, value in filters.items():
        column = getattr(model, key)
        if isinstance(value, (list, tuple, set)):
            query = query.filter(column.in_(value))
        else:
            query = query.filter(column == value)
    return query.count()


def _count_pias(PInteraction, start: datetime, end: datetime | None, interaction_type: str) -> int:
    if PInteraction is None:
        return 0
    return _count_in_window(
        PInteraction,
        start,
        end,
        interaction_type=interaction_type,
    )


def _pia_bucket(PInteraction, start: datetime, end: datetime | None) -> dict[str, Any]:
    bucket = {ptype: _count_pias(PInteraction, start, end, ptype) for ptype in PIA_TYPES}
    bucket["total"] = sum(bucket.values())
    return bucket


def _live_session_bucket(start: datetime, end: datetime | None) -> dict[str, Any]:
    empty = {
        "active_sessions": 0,
        "sessions_started": 0,
        "total_viewers": 0,
        "unique_viewers": 0,
        "watch_seconds": 0.0,
        "interactions_total": 0,
        "love": 0,
        "boost": 0,
        "tip": 0,
        "mccc_flow": 0.0,
        "fuel_flow": 0.0,
        "gas_flow": 0.0,
        "sia_points": 0.0,
    }
    try:
        from blockchain_models import LiveSession, LiveSessionView, LiveSessionTransaction
        from routes.helpers.musicchain_live_data import aggregate_live_session_metrics_window
    except Exception:
        return empty

    try:
        active_sessions = (
            db.session.query(LiveSession).filter(LiveSession.is_active.is_(True)).count()
        )
        started_q = db.session.query(LiveSession).filter(LiveSession.start_time >= start)
        if end is not None:
            started_q = started_q.filter(LiveSession.start_time < end)
        sessions_started = started_q.count()

        total_viewers = _safe_int(
            db.session.query(func.coalesce(func.sum(LiveSession.viewers_count), 0))
            .filter(LiveSession.is_active.is_(True))
            .scalar()
        )

        chain = aggregate_live_session_metrics_window(start, end)
        watch_seconds = _safe_float(chain.get("watch_seconds", 0))
        unique_viewers = _safe_int(chain.get("unique_viewers", 0))
        interactions_total = _safe_int(chain.get("interactions_total", 0))
        sia_counts = {
            "love": _safe_int(chain.get("love", 0)),
            "boost": _safe_int(chain.get("boost", 0)),
            "tip": _safe_int(chain.get("tip", 0)),
        }
        mccc_flow = _safe_float(chain.get("mccc_flow", 0))
        fuel_flow = _safe_float(chain.get("fuel_flow", 0))
        gas_flow = _safe_float(chain.get("gas_flow", 0))
        sia_points = _safe_float(chain.get("sia_points", 0))

        if watch_seconds <= 0 or unique_viewers <= 0:
            view_q = db.session.query(
                func.coalesce(func.sum(LiveSessionView.seconds_viewed), 0.0),
                func.count(func.distinct(LiveSessionView.user_id)),
            ).filter(LiveSessionView.last_watched_at >= start)
            if end is not None:
                view_q = view_q.filter(LiveSessionView.last_watched_at < end)
            sql_watch_seconds, sql_unique_viewers = view_q.one()
            if watch_seconds <= 0:
                watch_seconds = _safe_float(sql_watch_seconds)
            if unique_viewers <= 0:
                unique_viewers = _safe_int(sql_unique_viewers)

        if interactions_total <= 0:
            for itype in SIA_INTERACTION_TYPES:
                sia_counts[itype] = _count_in_window(
                    LiveSessionTransaction,
                    start,
                    end,
                    interaction_type=itype,
                )
            interactions_total = sum(sia_counts.values())
            if interactions_total > 0:
                tx_q = db.session.query(
                    func.coalesce(func.sum(LiveSessionTransaction.mccc_delta), 0.0),
                    func.coalesce(func.sum(LiveSessionTransaction.fuel_delta), 0.0),
                    func.coalesce(func.sum(LiveSessionTransaction.gas_delta), 0.0),
                ).filter(
                    LiveSessionTransaction.timestamp >= start,
                    LiveSessionTransaction.interaction_type.in_(SIA_INTERACTION_TYPES),
                )
                if end is not None:
                    tx_q = tx_q.filter(LiveSessionTransaction.timestamp < end)
                mccc_flow, fuel_flow, gas_flow = tx_q.one()
                try:
                    from live_session_economics import sia_points_for

                    sia_points = sum(
                        sia_points_for(itype, 1) * sia_counts[itype]
                        for itype in SIA_INTERACTION_TYPES
                    )
                except Exception:
                    sia_points = float(interactions_total)

        return {
            "active_sessions": _safe_int(active_sessions),
            "sessions_started": _safe_int(sessions_started),
            "total_viewers": total_viewers,
            "unique_viewers": unique_viewers,
            "watch_seconds": watch_seconds,
            "interactions_total": interactions_total,
            "love": sia_counts.get("love", 0),
            "boost": sia_counts.get("boost", 0),
            "tip": sia_counts.get("tip", 0),
            "mccc_flow": mccc_flow,
            "fuel_flow": fuel_flow,
            "gas_flow": gas_flow,
            "sia_points": sia_points,
        }
    except Exception:
        return empty


def _aias_bucket(start: datetime, end: datetime | None) -> dict[str, Any]:
    empty = {
        "impressions": 0,
        "clicks": 0,
        "aia_exchanges": 0,
        "aia_points": 0.0,
        "ad_revenue": 0.0,
        "active_campaigns": 0,
        "ctr": 0.0,
        "verified_views": 0,
    }
    try:
        from blockchain_models import AdvertisingView, AIAExchange, AdvertisingCampaign
    except Exception:
        return empty

    try:
        impressions = _count_in_window(AdvertisingView, start, end)
        verified_views = _count_in_window(AdvertisingView, start, end, verified=True)
        aia_exchanges = _count_in_window(AIAExchange, start, end)

        points_q = db.session.query(func.coalesce(func.sum(AdvertisingView.aia_points), 0.0)).filter(
            AdvertisingView.timestamp >= start
        )
        revenue_q = db.session.query(func.coalesce(func.sum(AIAExchange.mccc_gain), 0.0)).filter(
            AIAExchange.timestamp >= start
        )
        if end is not None:
            points_q = points_q.filter(AdvertisingView.timestamp < end)
            revenue_q = revenue_q.filter(AIAExchange.timestamp < end)
        aia_points = _safe_float(points_q.scalar())
        ad_revenue = _safe_float(revenue_q.scalar())

        active_campaigns = (
            db.session.query(AdvertisingCampaign)
            .filter(AdvertisingCampaign.is_active.is_(True))
            .count()
        )
        clicks = aia_exchanges or verified_views
        ctr = (clicks / impressions * 100.0) if impressions else 0.0

        return {
            "impressions": _safe_int(impressions),
            "clicks": _safe_int(clicks),
            "aia_exchanges": _safe_int(aia_exchanges),
            "aia_points": aia_points,
            "ad_revenue": ad_revenue,
            "active_campaigns": _safe_int(active_campaigns),
            "ctr": ctr,
            "verified_views": _safe_int(verified_views),
        }
    except Exception:
        return empty


def _site_ops_bucket(
    start: datetime,
    end: datetime | None,
    *,
    TInteraction=None,
    PInteraction=None,
    snapshot=None,
) -> dict[str, Any]:
    empty = {
        "page_hits": 0,
        "unique_visitors": 0,
        "api_hits": 0,
        "interaction_clicks": 0,
        "blockchain_txs": 0,
        "active_sessions": 0,
        "logins": 0,
        "db_activity": 0,
    }
    try:
        from blockchain_models import UserSession, TransactionModel, MusicChainLog
    except Exception:
        return empty

    try:
        page_q = db.session.query(func.count(UserSession.id)).filter(
            UserSession.last_active >= start
        )
        visitor_q = db.session.query(func.count(func.distinct(UserSession.user_id))).filter(
            UserSession.last_active >= start
        )
        login_q = db.session.query(func.count(UserSession.id)).filter(UserSession.last_login >= start)
        if end is not None:
            page_q = page_q.filter(UserSession.last_active < end)
            visitor_q = visitor_q.filter(UserSession.last_active < end)
            login_q = login_q.filter(UserSession.last_login < end)

        page_hits = _safe_int(page_q.scalar())
        unique_visitors = _safe_int(visitor_q.scalar())
        logins = _safe_int(login_q.scalar())
        active_sessions = (
            db.session.query(UserSession).filter(UserSession.active.is_(True)).count()
        )

        tx_q = db.session.query(func.count(TransactionModel.id)).filter(
            TransactionModel.timestamp >= start
        )
        if end is not None:
            tx_q = tx_q.filter(TransactionModel.timestamp < end)
        blockchain_txs = _safe_int(tx_q.scalar())

        log_q = db.session.query(func.count(MusicChainLog.id)).filter(
            MusicChainLog.timestamp >= start
        )
        if end is not None:
            log_q = log_q.filter(MusicChainLog.timestamp < end)
        db_activity = _safe_int(log_q.scalar())

        api_hits = _safe_int(getattr(snapshot, "api_calls_per_min", 0) if snapshot else 0)
        if api_hits == 0:
            api_q = db.session.query(func.count(MusicChainLog.id)).filter(
                MusicChainLog.timestamp >= start,
                MusicChainLog.reason == "api_call",
            )
            if end is not None:
                api_q = api_q.filter(MusicChainLog.timestamp < end)
            api_hits = _safe_int(api_q.scalar())
        if api_hits == 0:
            api_hits = blockchain_txs

        interaction_clicks = 0
        if TInteraction is not None:
            tia_q = db.session.query(TInteraction).filter(TInteraction.timestamp >= start)
            if end is not None:
                tia_q = tia_q.filter(TInteraction.timestamp < end)
            interaction_clicks += tia_q.count()
        if PInteraction is not None:
            pia_q = db.session.query(PInteraction).filter(PInteraction.timestamp >= start)
            if end is not None:
                pia_q = pia_q.filter(PInteraction.timestamp < end)
            interaction_clicks += pia_q.count()

        return {
            "page_hits": page_hits,
            "unique_visitors": unique_visitors,
            "api_hits": api_hits,
            "interaction_clicks": _safe_int(interaction_clicks),
            "blockchain_txs": blockchain_txs,
            "active_sessions": _safe_int(active_sessions),
            "logins": logins,
            "db_activity": db_activity,
        }
    except Exception:
        return empty


def _window_pair(builder, current_start, current_end, last_start, last_end):
    return {
        "current": builder(current_start, current_end),
        "last": builder(last_start, last_end),
    }


def _apply_resource_flows(bucket: dict[str, Any], resources: dict[str, Any]) -> None:
    if not resources:
        return
    bucket["user_mccc_flow"] = _safe_float(resources.get("mccc", bucket.get("user_mccc_flow", 0)))
    bucket["user_fuel_flow"] = _safe_float(resources.get("fuel", bucket.get("user_fuel_flow", 0)))
    bucket["user_gas_flow"] = _safe_float(resources.get("gas", bucket.get("user_gas_flow", 0)))


def build_live_metrics_payload(
    *,
    MetricSnapshotSecond,
    TInteraction,
    UserListening,
    PInteraction=None,
    get_global_blockchain_stats=None,
    get_blockchain_metrics_direct=None,
    get_global_model_stats=None,
) -> dict[str, Any]:
    """Build cached live dashboard payload from snapshots + live DB counts."""
    if MetricSnapshotSecond is None:
        raise ImportError("MetricSnapshotSecond model unavailable")

    now = datetime.now(timezone.utc)
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    current_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    last_minute_time = now - timedelta(minutes=1)
    last_hour_time = current_hour - timedelta(hours=1)
    last_day_time = current_day - timedelta(days=1)

    one_hour_ago = now - timedelta(hours=1)
    two_hours_ago = now - timedelta(hours=2)
    one_day_ago = now - timedelta(days=1)
    two_days_ago = now - timedelta(days=2)

    def _latest_global(query_filter=None):
        query = db.session.query(MetricSnapshotSecond)
        if query_filter is not None:
            query = query.filter(query_filter)
        return query.order_by(MetricSnapshotSecond.timestamp.desc()).first()

    current_minute_snapshot = _latest_global()
    last_minute_snapshot = _latest_global(
        (MetricSnapshotSecond.timestamp >= last_minute_time)
        & (MetricSnapshotSecond.timestamp < last_minute_time + timedelta(minutes=1))
    )
    current_hour_snapshot = _latest_global(MetricSnapshotSecond.timestamp >= current_hour)
    last_hour_snapshot = _latest_global(
        (MetricSnapshotSecond.timestamp >= last_hour_time)
        & (MetricSnapshotSecond.timestamp < last_hour_time + timedelta(hours=1))
    )
    current_day_snapshot = _latest_global(MetricSnapshotSecond.timestamp >= current_day)
    last_day_snapshot = _latest_global(
        (MetricSnapshotSecond.timestamp >= last_day_time)
        & (MetricSnapshotSecond.timestamp < last_day_time + timedelta(days=1))
    )

    minute_current = _snapshot_minute_bucket(current_minute_snapshot)
    minute_last = _snapshot_minute_bucket(last_minute_snapshot)

    listen_minute_current = _listening_window_metrics(UserListening, last_minute_time, now)
    listen_minute_last = _listening_window_metrics(
        UserListening,
        last_minute_time - timedelta(minutes=1),
        last_minute_time,
    )
    listen_hour_current = _listening_window_metrics(UserListening, one_hour_ago, None)
    listen_hour_last = _listening_window_metrics(UserListening, two_hours_ago, one_hour_ago)
    listen_day_current = _listening_window_metrics(UserListening, one_day_ago, None)
    listen_day_last = _listening_window_metrics(UserListening, two_days_ago, one_day_ago)

    minute_current["avg_listen_time"] = listen_minute_current["avg_listen_time"]
    minute_last["avg_listen_time"] = listen_minute_last["avg_listen_time"]
    minute_current["unique_listeners"] = listen_minute_current["unique_listeners"]
    minute_last["unique_listeners"] = listen_minute_last["unique_listeners"]
    minute_current["total_listenings"] = listen_minute_current["total_listenings"]
    minute_last["total_listenings"] = listen_minute_last["total_listenings"]

    tia_types = ("like", "boost", "follow", "download", "comment")
    hour_current_tias = {
        key: _count_tias(TInteraction, one_hour_ago, None, key) for key in tia_types
    }
    hour_last_tias = {
        key: _count_tias(TInteraction, two_hours_ago, one_hour_ago, key) for key in tia_types
    }
    day_current_tias = {
        key: _count_tias(TInteraction, one_day_ago, None, key) for key in tia_types
    }
    day_last_tias = {
        key: _count_tias(TInteraction, two_days_ago, one_day_ago, key) for key in tia_types
    }

    resource_current = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}
    resource_last_hour = resource_current.copy()
    resource_current_day = resource_current.copy()
    resource_last_day = resource_current.copy()
    resource_minute_current = resource_current.copy()
    resource_minute_last = resource_current.copy()
    try:
        from routes.scoreboard.daily_aggregation import aggregate_daily_data

        resource_minute_current = aggregate_daily_data(last_minute_time, now, silent=True)
        resource_minute_last = aggregate_daily_data(
            last_minute_time - timedelta(minutes=1),
            last_minute_time,
            silent=True,
        )
        resource_current = aggregate_daily_data(one_hour_ago, now, silent=True)
        resource_last_hour = aggregate_daily_data(two_hours_ago, one_hour_ago, silent=True)
        resource_current_day = aggregate_daily_data(one_day_ago, now, silent=True)
        resource_last_day = aggregate_daily_data(two_days_ago, one_day_ago, silent=True)
    except Exception:
        pass

    _apply_resource_flows(minute_current, resource_minute_current)
    _apply_resource_flows(minute_last, resource_minute_last)

    pia_hour_current = pia_hour_last = pia_day_current = pia_day_last = 0
    pias = {
        "minute": _window_pair(
            lambda s, e: _pia_bucket(PInteraction, s, e),
            last_minute_time,
            now,
            last_minute_time - timedelta(minutes=1),
            last_minute_time,
        ),
        "hour": _window_pair(
            lambda s, e: _pia_bucket(PInteraction, s, e),
            one_hour_ago,
            None,
            two_hours_ago,
            one_hour_ago,
        ),
        "day": _window_pair(
            lambda s, e: _pia_bucket(PInteraction, s, e),
            one_day_ago,
            None,
            two_days_ago,
            one_day_ago,
        ),
    }
    if PInteraction is not None:
        pia_hour_current = pias["hour"]["current"]["total"]
        pia_hour_last = pias["hour"]["last"]["total"]
        pia_day_current = pias["day"]["current"]["total"]
        pia_day_last = pias["day"]["last"]["total"]

    sias = {
        "minute": _window_pair(_live_session_bucket, last_minute_time, now, last_minute_time - timedelta(minutes=1), last_minute_time),
        "hour": _window_pair(_live_session_bucket, one_hour_ago, None, two_hours_ago, one_hour_ago),
        "day": _window_pair(_live_session_bucket, one_day_ago, None, two_days_ago, one_day_ago),
    }

    aias = {
        "minute": _window_pair(_aias_bucket, last_minute_time, now, last_minute_time - timedelta(minutes=1), last_minute_time),
        "hour": _window_pair(_aias_bucket, one_hour_ago, None, two_hours_ago, one_hour_ago),
        "day": _window_pair(_aias_bucket, one_day_ago, None, two_days_ago, one_day_ago),
    }

    site_ops = {
        "minute": _window_pair(
            lambda s, e: _site_ops_bucket(
                s,
                e,
                TInteraction=TInteraction,
                PInteraction=PInteraction,
                snapshot=current_minute_snapshot,
            ),
            last_minute_time,
            now,
            last_minute_time - timedelta(minutes=1),
            last_minute_time,
        ),
        "hour": _window_pair(
            lambda s, e: _site_ops_bucket(
                s,
                e,
                TInteraction=TInteraction,
                PInteraction=PInteraction,
                snapshot=current_hour_snapshot,
            ),
            one_hour_ago,
            None,
            two_hours_ago,
            one_hour_ago,
        ),
        "day": _window_pair(
            lambda s, e: _site_ops_bucket(
                s,
                e,
                TInteraction=TInteraction,
                PInteraction=PInteraction,
                snapshot=current_day_snapshot,
            ),
            one_day_ago,
            None,
            two_days_ago,
            one_day_ago,
        ),
    }

    stats_fn = get_global_blockchain_stats or (lambda: get_global_blockchain_stats_fallback())
    metrics_fn = get_blockchain_metrics_direct or (lambda: get_blockchain_metrics_direct_fallback())
    model_fn = get_global_model_stats or (lambda: get_global_model_stats_fallback())

    return {
        "per_minute": {"current": minute_current, "last": minute_last},
        "per_hour": {
            "current": {
                "active_listeners": listen_hour_current["unique_listeners"],
                "unique_listeners": listen_hour_current["unique_listeners"],
                "total_listenings": listen_hour_current["total_listenings"],
                "current_sessions": _safe_int(getattr(current_hour_snapshot, "current_sessions", 0)),
                "active_tracks": _safe_int(getattr(current_hour_snapshot, "active_tracks", 0)),
                "global_mccc_per_hour": _safe_float(getattr(current_hour_snapshot, "global_mccc_per_min", 0)),
                "user_mccc_flow": _safe_float(resource_current.get("mccc", 0)),
                "user_fuel_flow": _safe_float(resource_current.get("fuel", 0)),
                "user_gas_flow": _safe_float(resource_current.get("gas", 0)),
                "global_mccc_flow": _safe_float(getattr(current_hour_snapshot, "blockchain_mccc_per_min", 0)),
                "global_fuel_flow": _safe_float(getattr(current_hour_snapshot, "blockchain_fuel_per_min", 0)),
                "global_gas_flow": _safe_float(getattr(current_hour_snapshot, "blockchain_gas_per_min", 0)),
                "live_likes_per_hour": hour_current_tias["like"],
                "live_boosts_per_hour": hour_current_tias["boost"],
                "live_follows_per_hour": hour_current_tias["follow"],
                "live_downloads_per_hour": hour_current_tias["download"],
                "live_comments_per_hour": hour_current_tias["comment"],
                "live_interactions_per_hour": sum(hour_current_tias.values()),
                "pia_interactions_per_hour": pia_hour_current,
                "total_listen_hours": listen_hour_current["total_listen_hours"],
                "avg_listen_time": listen_hour_current["avg_listen_time"],
                "api_calls_per_hour": _safe_int(getattr(current_hour_snapshot, "api_calls_per_min", 0)),
                "db_queries_per_hour": _safe_int(getattr(current_hour_snapshot, "db_queries_per_min", 0)),
                "blockchain_writes_per_hour": _safe_int(getattr(current_hour_snapshot, "blockchain_writes_per_min", 0)),
                "resource_updates_per_hour": _safe_int(getattr(current_hour_snapshot, "resource_updates_per_min", 0)),
            },
            "last": {
                "active_listeners": listen_hour_last["unique_listeners"],
                "unique_listeners": listen_hour_last["unique_listeners"],
                "total_listenings": listen_hour_last["total_listenings"],
                "current_sessions": _safe_int(getattr(last_hour_snapshot, "current_sessions", 0)),
                "active_tracks": _safe_int(getattr(last_hour_snapshot, "active_tracks", 0)),
                "global_mccc_per_hour": _safe_float(getattr(last_hour_snapshot, "global_mccc_per_min", 0)),
                "user_mccc_flow": _safe_float(resource_last_hour.get("mccc", 0)),
                "user_fuel_flow": _safe_float(resource_last_hour.get("fuel", 0)),
                "user_gas_flow": _safe_float(resource_last_hour.get("gas", 0)),
                "global_mccc_flow": _safe_float(getattr(last_hour_snapshot, "blockchain_mccc_per_min", 0)),
                "global_fuel_flow": _safe_float(getattr(last_hour_snapshot, "blockchain_fuel_per_min", 0)),
                "global_gas_flow": _safe_float(getattr(last_hour_snapshot, "blockchain_gas_per_min", 0)),
                "live_likes_per_hour": hour_last_tias["like"],
                "live_boosts_per_hour": hour_last_tias["boost"],
                "live_follows_per_hour": hour_last_tias["follow"],
                "live_downloads_per_hour": hour_last_tias["download"],
                "live_comments_per_hour": hour_last_tias["comment"],
                "live_interactions_per_hour": sum(hour_last_tias.values()),
                "pia_interactions_per_hour": pia_hour_last,
                "total_listen_hours": listen_hour_last["total_listen_hours"],
                "avg_listen_time": listen_hour_last["avg_listen_time"],
                "api_calls_per_hour": _safe_int(getattr(last_hour_snapshot, "api_calls_per_min", 0)),
                "db_queries_per_hour": _safe_int(getattr(last_hour_snapshot, "db_queries_per_min", 0)),
                "blockchain_writes_per_hour": _safe_int(getattr(last_hour_snapshot, "blockchain_writes_per_min", 0)),
                "resource_updates_per_hour": _safe_int(getattr(last_hour_snapshot, "resource_updates_per_min", 0)),
            },
        },
        "per_day": {
            "current": {
                "active_listeners": listen_day_current["unique_listeners"],
                "unique_listeners": listen_day_current["unique_listeners"],
                "total_listenings": listen_day_current["total_listenings"],
                "current_sessions": _safe_int(getattr(current_day_snapshot, "current_sessions", 0)),
                "active_tracks": _safe_int(getattr(current_day_snapshot, "active_tracks", 0)),
                "global_mccc_per_day": _safe_float(getattr(current_day_snapshot, "global_mccc_per_min", 0)),
                "user_mccc_flow": _safe_float(resource_current_day.get("mccc", 0)),
                "user_fuel_flow": _safe_float(resource_current_day.get("fuel", 0)),
                "user_gas_flow": _safe_float(resource_current_day.get("gas", 0)),
                "global_mccc_flow": _safe_float(getattr(current_day_snapshot, "blockchain_mccc_per_min", 0)),
                "global_fuel_flow": _safe_float(getattr(current_day_snapshot, "blockchain_fuel_per_min", 0)),
                "global_gas_flow": _safe_float(getattr(current_day_snapshot, "blockchain_gas_per_min", 0)),
                "live_likes_per_day": day_current_tias["like"],
                "live_boosts_per_day": day_current_tias["boost"],
                "live_follows_per_day": day_current_tias["follow"],
                "live_downloads_per_day": day_current_tias["download"],
                "live_comments_per_day": day_current_tias["comment"],
                "live_interactions_per_day": sum(day_current_tias.values()),
                "pia_interactions_per_day": pia_day_current,
                "total_listen_hours": listen_day_current["total_listen_hours"],
                "avg_listen_time": listen_day_current["avg_listen_time"],
                "live_interactions_per_min": _safe_int(getattr(current_day_snapshot, "live_interactions_per_min", 0)),
                "api_calls_per_day": _safe_int(getattr(current_day_snapshot, "api_calls_per_min", 0)),
                "db_queries_per_day": _safe_int(getattr(current_day_snapshot, "db_queries_per_min", 0)),
                "blockchain_writes_per_day": _safe_int(getattr(current_day_snapshot, "blockchain_writes_per_min", 0)),
                "resource_updates_per_day": _safe_int(getattr(current_day_snapshot, "resource_updates_per_min", 0)),
            },
            "last": {
                "active_listeners": listen_day_last["unique_listeners"],
                "unique_listeners": listen_day_last["unique_listeners"],
                "total_listenings": listen_day_last["total_listenings"],
                "current_sessions": _safe_int(getattr(last_day_snapshot, "current_sessions", 0)),
                "active_tracks": _safe_int(getattr(last_day_snapshot, "active_tracks", 0)),
                "global_mccc_per_day": _safe_float(getattr(last_day_snapshot, "global_mccc_per_min", 0)),
                "user_mccc_flow": _safe_float(resource_last_day.get("mccc", 0)),
                "user_fuel_flow": _safe_float(resource_last_day.get("fuel", 0)),
                "user_gas_flow": _safe_float(resource_last_day.get("gas", 0)),
                "global_mccc_flow": _safe_float(getattr(last_day_snapshot, "blockchain_mccc_per_min", 0)),
                "global_fuel_flow": _safe_float(getattr(last_day_snapshot, "blockchain_fuel_per_min", 0)),
                "global_gas_flow": _safe_float(getattr(last_day_snapshot, "blockchain_gas_per_min", 0)),
                "live_likes_per_day": day_last_tias["like"],
                "live_boosts_per_day": day_last_tias["boost"],
                "live_follows_per_day": day_last_tias["follow"],
                "live_downloads_per_day": day_last_tias["download"],
                "live_comments_per_day": day_last_tias["comment"],
                "live_interactions_per_day": sum(day_last_tias.values()),
                "pia_interactions_per_day": pia_day_last,
                "total_listen_hours": listen_day_last["total_listen_hours"],
                "avg_listen_time": listen_day_last["avg_listen_time"],
                "live_interactions_per_min": _safe_int(getattr(last_day_snapshot, "live_interactions_per_min", 0)),
                "api_calls_per_day": _safe_int(getattr(last_day_snapshot, "api_calls_per_min", 0)),
                "db_queries_per_day": _safe_int(getattr(last_day_snapshot, "db_queries_per_min", 0)),
                "blockchain_writes_per_day": _safe_int(getattr(last_day_snapshot, "blockchain_writes_per_min", 0)),
                "resource_updates_per_day": _safe_int(getattr(last_day_snapshot, "resource_updates_per_min", 0)),
            },
        },
        "listenings": {
            "minute": {"current": listen_minute_current, "last": listen_minute_last},
            "hour": {"current": listen_hour_current, "last": listen_hour_last},
            "day": {"current": listen_day_current, "last": listen_day_last},
        },
        "pias": pias,
        "sias": sias,
        "aias": aias,
        "site_ops": site_ops,
        "global_blockchain_stats": stats_fn(),
        "blockchain_metrics": metrics_fn(),
        "global_model_stats": model_fn(),
        "ki_ix": build_ki_ix_metrics(),
        "timestamps": {
            "current_time": now.isoformat(),
            "current_hour_start": current_hour.isoformat(),
            "last_hour_start": last_hour_time.isoformat(),
            "current_day_start": current_day.isoformat(),
            "last_day_start": last_day_time.isoformat(),
        },
    }


def get_global_blockchain_stats_fallback():
    try:
        from routes.helpers.helpers_complete import get_global_blockchain_stats

        return get_global_blockchain_stats()
    except Exception:
        return {
            "total_transactions": 0,
            "listen_transactions": 0,
            "interaction_transactions": 0,
            "resource_transactions": 0,
            "mccc_generated": 0,
            "fuel_generated": 0,
            "gas_generated": 0,
            "itc_generated": 0,
            "blocks_mined": 0,
            "last_transaction": None,
            "transaction_rate_per_hour": 0,
            "total_users": 0,
            "active_users_today": 0,
            "total_tracks": 0,
            "total_playlists": 0,
        }


def get_blockchain_metrics_direct_fallback():
    try:
        from routes.helpers.helpers_complete import get_blockchain_metrics_direct

        return get_blockchain_metrics_direct()
    except Exception:
        return {
            "block_height": 0,
            "pending_transactions": 0,
            "network_hashrate": 0,
            "difficulty": 0,
        }


def get_global_model_stats_fallback():
    try:
        from routes.helpers.helpers_complete import get_global_model_stats

        return get_global_model_stats()
    except Exception:
        return {
            "engagement_stats": {
                "followers": 0,
                "following": 0,
                "track_followers": 0,
                "profile_views": 0,
            },
            "tier_stats": {
                "current_tier": "None",
                "tier_multiplier": 1.0,
                "next_tier_progress": 0,
            },
        }


# Backward-compatible aliases used by imports
get_global_blockchain_stats = get_global_blockchain_stats_fallback
get_blockchain_metrics_direct = get_blockchain_metrics_direct_fallback
get_global_model_stats = get_global_model_stats_fallback


def empty_dashboard_cached_data():
    minute_bucket = _snapshot_minute_bucket(None)
    hour_bucket = {
        "live_likes_per_hour": 0,
        "live_boosts_per_hour": 0,
        "live_follows_per_hour": 0,
        "live_downloads_per_hour": 0,
        "live_comments_per_hour": 0,
        "active_listeners": 0,
        "current_sessions": 0,
        "active_tracks": 0,
        "total_listen_hours": 0.0,
        "avg_listen_time": 0.0,
        "global_mccc_flow": 0.0,
        "global_fuel_flow": 0.0,
        "global_gas_flow": 0.0,
        "user_mccc_flow": 0.0,
        "user_fuel_flow": 0.0,
        "user_gas_flow": 0.0,
    }
    day_bucket = {
        "live_likes_per_day": 0,
        "live_boosts_per_day": 0,
        "live_follows_per_day": 0,
        "live_downloads_per_day": 0,
        "live_comments_per_day": 0,
        "active_listeners": 0,
        "current_sessions": 0,
        "active_tracks": 0,
        "total_listen_hours": 0.0,
        "avg_listen_time": 0.0,
        "live_interactions_per_min": 0,
        "global_mccc_flow": 0.0,
        "global_fuel_flow": 0.0,
        "global_gas_flow": 0.0,
        "user_mccc_flow": 0.0,
        "user_fuel_flow": 0.0,
        "user_gas_flow": 0.0,
    }
    empty_pia = {ptype: 0 for ptype in PIA_TYPES}
    empty_pia["total"] = 0
    empty_sia = _live_session_bucket(datetime.now(timezone.utc), None)
    empty_aia = _aias_bucket(datetime.now(timezone.utc), None)
    empty_ops = _site_ops_bucket(datetime.now(timezone.utc), None)
    window_stub = {"current": empty_pia, "last": empty_pia.copy()}
    sia_stub = {"current": empty_sia, "last": empty_sia.copy()}
    aia_stub = {"current": empty_aia, "last": empty_aia.copy()}
    ops_stub = {"current": empty_ops, "last": empty_ops.copy()}
    now = datetime.now(timezone.utc)
    return {
        "per_minute": {"current": minute_bucket.copy(), "last": minute_bucket.copy()},
        "per_hour": {"current": hour_bucket.copy(), "last": hour_bucket.copy()},
        "per_day": {"current": day_bucket.copy(), "last": day_bucket.copy()},
        "listenings": {
            "minute": {"current": {}, "last": {}},
            "hour": {"current": {}, "last": {}},
            "day": {"current": {}, "last": {}},
        },
        "pias": {"minute": window_stub, "hour": window_stub, "day": window_stub},
        "sias": {"minute": sia_stub, "hour": sia_stub, "day": sia_stub},
        "aias": {"minute": aia_stub, "hour": aia_stub, "day": aia_stub},
        "site_ops": {"minute": ops_stub, "hour": ops_stub, "day": ops_stub},
        "global_blockchain_stats": get_global_blockchain_stats_fallback(),
        "blockchain_metrics": get_blockchain_metrics_direct_fallback(),
        "global_model_stats": get_global_model_stats_fallback(),
        "ki_ix": empty_ki_ix_metrics(),
        "timestamps": {"current_time": now.isoformat()},
    }
