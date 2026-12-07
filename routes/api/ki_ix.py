"""
KI-IX API Routes
Handles KI-IX indexing endpoints for advertising, trading, blockchain, library, stream, live, and feed,
including Track Field Pressure State (TFPS) thermodynamics and zero-null/real-value enrichment.
"""

from datetime import datetime
from types import SimpleNamespace

from flask import Blueprint, jsonify, current_app, request
from flask_login import current_user
from sqlalchemy import and_, func, or_

from blockchain_models import (
    db,
    User,
    Track,
    AdvertisingCampaign,
    AdvertisingView,
    Advertiser,
    TradeOffer,
    Trade,
    I3Block,
    TrackBlock,
    UserListening,
    LiveSession,
    LiveSessionView,
    TInteraction,
    UserLike,
    UserBoost,
    Downloadings,
    Commentings,
    TrackFollower,
    UserFavourite,
)
from musicchain.core.live_resource_terminal import resolve_track_audio_duration
from musicchain.core.track_field_pressure import (
    field_state_fields,
    heat_state_from_pressure,
    momentum_display_fields,
    thermal_badge_fields,
)
from routes.helpers.library_tfps import tfps_for_library_tracks
from routes.tier.tier_functions import calculate_resource_gain, resolve_tier

ki_ix_bp = Blueprint("ki_ix", __name__, url_prefix="/api/ki-index")

_IRON_TIER_STUB = SimpleNamespace(
    id=0,
    badge="Iron",
    tier="Iron",
    playtime=0,
    created_at=None,
)


def _safe_float(val, default=0.0):
    try:
        if val is None:
            return default
        return float(val)
    except (TypeError, ValueError):
        return default


def _safe_int(val, default=0):
    try:
        if val is None:
            return default
        return int(val)
    except (TypeError, ValueError):
        return default


def _format_duration(seconds):
    total = max(0, int(_safe_float(seconds, 0.0)))
    mins = total // 60
    secs = total % 60
    return f"{mins}m {secs}s" if mins > 0 else f"{secs}s"


def _batch_users(user_ids):
    clean_ids = {int(uid) for uid in user_ids if uid}
    if not clean_ids:
        return {}
    users = User.query.filter(User.id.in_(clean_ids)).all()
    return {int(u.id): u for u in users}


def _batch_tier_map(users_by_id):
    tiers = {}
    for uid, user in users_by_id.items():
        try:
            tiers[uid] = resolve_tier(user) or "Iron"
        except Exception:
            tiers[uid] = "Iron"
    return tiers


def _default_thermodynamics():
    heat_state, heat_badge = heat_state_from_pressure(0.0)
    momentum = momentum_display_fields(0.0, 0.0)
    field_state = field_state_fields(0.0, 0.0)
    badge_fields = thermal_badge_fields("cold")
    return {
        **badge_fields,
        "heat_state": heat_state,
        "heat_badge": heat_badge,
        "pressure_current": 0.0,
        "pressure_resonance": 0.0,
        "pressure_final": 0.0,
        "activity_current": 0.0,
        "momentum_mode": momentum["momentum_mode"],
        "momentum_label": momentum["momentum_label"],
        "field_state": field_state["field_state"],
        "field_state_label": field_state["field_state_label"],
    }


def _build_track_thermodynamics_map(tracks):
    """Compute non-null TFPS + thermal state dicts keyed by track_id."""
    rows = []
    seen = set()
    for track in tracks:
        tid = getattr(track, "id", None) if not isinstance(track, dict) else track.get("id")
        if not tid or int(tid) in seen:
            continue
        seen.add(int(tid))
        uploaded_at = (
            getattr(track, "uploaded_at", None)
            if not isinstance(track, dict)
            else track.get("uploaded_at")
        )
        rows.append({"id": int(tid), "uploaded_at": uploaded_at})

    if not rows:
        return {}

    readings = tfps_for_library_tracks(db.session, rows) or {}
    row_by_id = {row["id"]: row for row in rows}
    result = {}
    for tid, row in row_by_id.items():
        merged = _default_thermodynamics()
        reading = readings.get(tid) or {}
        for key in (
            "heat_state",
            "heat_badge",
            "pressure_current",
            "pressure_resonance",
            "pressure_final",
            "activity_current",
            "momentum_mode",
            "momentum_label",
            "field_state",
            "field_state_label",
        ):
            if reading.get(key) is not None:
                merged[key] = reading[key]
        for key in (
            "thermal_state",
            "thermal_label",
            "thermal_badge",
            "thermal_pressure_name",
            "thermal_velocity_name",
            "thermal_direction",
        ):
            if row.get(key):
                merged[key] = row[key]
        result[tid] = merged
    return result


def _latest_track_blocks_by_track(track_ids):
    clean_ids = {int(tid) for tid in track_ids if tid}
    if not clean_ids:
        return {}
    rows = (
        TrackBlock.query.filter(TrackBlock.track_id.in_(clean_ids))
        .order_by(TrackBlock.timestamp.desc(), TrackBlock.id.desc())
        .all()
    )
    by_track = {}
    for row in rows:
        tid = int(row.track_id)
        if tid not in by_track:
            by_track[tid] = row
    return by_track


def _resolve_track_resources(track, fallback_block=None):
    mccc = _safe_float(
        getattr(track, "stored_mccc", None)
        or getattr(track, "mccc", None)
        or getattr(track, "total_mccc", None),
        0.0,
    )
    fuel = _safe_float(getattr(track, "fuel", None), 0.0)
    gas = _safe_float(getattr(track, "gas", None), 0.0)
    if fallback_block is not None and mccc == 0.0 and fuel == 0.0 and gas == 0.0:
        mccc = _safe_float(fallback_block.mccc or fallback_block.total_mccc, 0.0)
        fuel = _safe_float(fallback_block.fuel or fallback_block.total_fuel, 0.0)
        gas = _safe_float(fallback_block.gas or fallback_block.total_gas, 0.0)
    return mccc, fuel, gas


def _resolve_listening_playtime(listening):
    for field in (
        "user_given_playtime_specific_track",
        "user_total_given_playtime",
        "playtime",
        "committed_playtime",
        "user_total_given_playtime_l",
    ):
        val = _safe_float(getattr(listening, field, None), 0.0)
        if val > 0.0:
            return val
    return 0.0


@ki_ix_bp.route("/advertising", methods=["GET"])
def ki_index_advertising():
    """KI-IX advertising index endpoint (active campaigns + recent ad views)."""
    try:
        now = datetime.utcnow()
        campaigns = (
            AdvertisingCampaign.query.filter(
                and_(
                    AdvertisingCampaign.is_active.is_(True),
                    AdvertisingCampaign.start_date <= now,
                    or_(
                        AdvertisingCampaign.end_date.is_(None),
                        AdvertisingCampaign.end_date >= now,
                    ),
                )
            )
            .order_by(AdvertisingCampaign.created_at.desc())
            .limit(50)
            .all()
        )
        views = (
            AdvertisingView.query.order_by(AdvertisingView.timestamp.desc())
            .limit(50)
            .all()
        )

        adv_ids = {c.advertiser_id for c in campaigns if c.advertiser_id}
        campaign_ids = {v.campaign_id for v in views if v.campaign_id}
        extra_campaigns = (
            AdvertisingCampaign.query.filter(AdvertisingCampaign.id.in_(campaign_ids)).all()
            if campaign_ids
            else []
        )
        campaigns_by_id = {c.id: c for c in campaigns}
        for c in extra_campaigns:
            campaigns_by_id[c.id] = c
            if c.advertiser_id:
                adv_ids.add(c.advertiser_id)

        advertisers = (
            {a.id: a for a in Advertiser.query.filter(Advertiser.id.in_(adv_ids)).all()}
            if adv_ids
            else {}
        )
        user_ids = {a.user_id for a in advertisers.values() if a.user_id} | {
            v.user_id for v in views if v.user_id
        }
        users_by_id = _batch_users(user_ids)
        tiers_by_id = _batch_tier_map(users_by_id)

        items = []
        for campaign in campaigns:
            advertiser = advertisers.get(campaign.advertiser_id)
            brand = advertiser.brand_name if advertiser and advertiser.brand_name else "MusicChain Advertiser"
            adv_tier = tiers_by_id.get(advertiser.user_id, "Iron") if advertiser and advertiser.user_id else "Iron"
            total_views = _safe_int(campaign.total_views, 0)
            total_sec = _safe_float(campaign.total_seconds_viewed, 0.0)
            mccc_val = _safe_float(campaign.total_reward_mccc or campaign.reward_mccc, 0.0)
            fuel_val = _safe_float(campaign.total_reward_fuel or campaign.reward_fuel, 0.0)
            gas_val = _safe_float(campaign.total_reward_gas or campaign.reward_gas, 0.0)
            genre_val = campaign.ad_genre or campaign.genre_target or "Advertising"
            ts = format_timestamp(campaign.created_at) or 0
            desc = (campaign.description or "").strip() or (
                f"{(campaign.ad_type or 'video').title()} campaign • "
                f"{total_views} views • {_format_duration(total_sec)} viewed"
            )

            items.append(
                {
                    "uid": f"ad_{campaign.id}",
                    "title": campaign.title or campaign.campaign_name or f"Campaign #{campaign.id}",
                    "subtitle": f"{genre_val} • by {brand}",
                    "description": desc,
                    "source": "advertising",
                    "kind": "ad",
                    "route": f"/advertising-active/{campaign.id}",
                    "timestamp": ts,
                    "meta": {
                        "ad_type": campaign.ad_type or "video",
                        "genre": genre_val,
                        "tier": adv_tier,
                        "mccc": mccc_val,
                        "fuel": fuel_val,
                        "gas": gas_val,
                        "reward_mccc": _safe_float(campaign.reward_mccc, 0.0),
                        "total_views": total_views,
                        "views": total_views,
                        "playtime": total_sec,
                        "aia_points": _safe_float(campaign.total_aia_points, 0.0),
                        "is_active": bool(campaign.is_active),
                        "advertiser": brand,
                        "company_name": brand,
                        "timestamp": ts,
                    },
                }
            )

        for view in views:
            campaign = campaigns_by_id.get(view.campaign_id)
            advertiser = advertisers.get(campaign.advertiser_id) if campaign else None
            viewer = users_by_id.get(view.user_id)
            viewer_name = viewer.username if viewer and not viewer.is_deleted else "Viewer"
            brand = advertiser.brand_name if advertiser and advertiser.brand_name else "MusicChain Advertiser"
            viewer_tier = tiers_by_id.get(view.user_id, "Iron")
            secs = _safe_float(view.seconds_viewed, 0.0)
            mccc_val = _safe_float(view.reward_mccc, 0.0)
            fuel_val = _safe_float(view.reward_fuel, 0.0)
            gas_val = _safe_float(view.reward_gas, 0.0)
            genre_val = (campaign.ad_genre or campaign.genre_target) if campaign else "Advertising"
            ts = format_timestamp(view.timestamp) or 0

            items.append(
                {
                    "uid": f"ad_view_{view.id}",
                    "title": (
                        f"{campaign.title} — {brand}"
                        if campaign and campaign.title
                        else f"Ad View #{view.id} — {brand}"
                    ),
                    "subtitle": f"{genre_val or 'Advertising'} • viewed by {viewer_name}",
                    "description": f"{_format_duration(secs)} viewed • Mode: {view.reward_mode or 'mccc'}",
                    "source": "advertising",
                    "kind": "ad_view",
                    "route": f"/advertising-active/{view.campaign_id}" if view.campaign_id else "/advertising",
                    "timestamp": ts,
                    "meta": {
                        "ix_id": view.id,
                        "view_id": view.id,
                        "campaign_id": view.campaign_id or 0,
                        "viewer": viewer_name,
                        "advertiser": brand,
                        "genre": genre_val or "Advertising",
                        "tier": viewer_tier,
                        "mccc": mccc_val,
                        "fuel": fuel_val,
                        "gas": gas_val,
                        "playtime": secs,
                        "timestamp": ts,
                    },
                }
            )

        items.sort(key=lambda x: x.get("timestamp") or 0, reverse=True)
        return jsonify({"items": items, "cursor": len(items), "deleted": []})
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_advertising: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


@ki_ix_bp.route("/trading", methods=["GET"])
def ki_index_trading():
    """KI-IX trading market index endpoint."""
    try:
        all_offers = TradeOffer.query.order_by(TradeOffer.created_at.desc()).limit(100).all()
        recent_trades = Trade.query.order_by(Trade.timestamp.desc()).limit(50).all()

        user_ids = (
            {o.user_from_id for o in all_offers if o.user_from_id}
            | {t.from_user_id for t in recent_trades if t.from_user_id}
            | {t.to_user_id for t in recent_trades if t.to_user_id}
        )
        users_by_id = _batch_users(user_ids)
        tiers_by_id = _batch_tier_map(users_by_id)

        items = []
        for offer in all_offers:
            user_from = users_by_id.get(offer.user_from_id)
            if not user_from or user_from.is_deleted:
                continue
            res_from = (offer.resource_from or "").lower()
            res_to = (offer.resource_to or "").lower()
            amt_from = _safe_float(offer.amount_from, 0.0)
            amt_to = _safe_float(offer.amount_to, 0.0)
            status = (offer.status or "open").upper()
            ts = format_timestamp(offer.created_at) or 0

            meta = {
                "resource_from": res_from,
                "resource_to": res_to,
                "amount_from": amt_from,
                "amount_to": amt_to,
                "status": offer.status or "open",
                "username": user_from.username,
                "user_id": user_from.id,
                "tier": tiers_by_id.get(user_from.id, "Iron"),
                "timestamp": ts,
            }
            if res_from in ("mccc", "fuel", "gas"):
                meta[res_from] = amt_from
            if res_to in ("mccc", "fuel", "gas") and res_to not in meta:
                meta[res_to] = amt_to

            items.append(
                {
                    "uid": f"trade_offer_{offer.id}",
                    "title": f"Trade {amt_from:g} {res_from.upper()} for {amt_to:g} {res_to.upper()}",
                    "subtitle": f"by {user_from.username} • {status}",
                    "description": f"P2P Trade Offer #{offer.id} • Status: {status}",
                    "source": "trading",
                    "kind": "trade_offer",
                    "route": "/trading/trading-market",
                    "timestamp": ts,
                    "meta": meta,
                }
            )

        for trade in recent_trades:
            from_user = users_by_id.get(trade.from_user_id)
            to_user = users_by_id.get(trade.to_user_id)
            trade_type = (trade.trade_type or "resource").lower()
            amt = _safe_float(trade.amount, 0.0)
            from_name = from_user.username if from_user and not from_user.is_deleted else "Unknown"
            to_name = to_user.username if to_user and not to_user.is_deleted else "Unknown"
            ts = format_timestamp(trade.timestamp) or 0

            meta = {
                "trade_type": trade_type,
                "amount": amt,
                "from_user_id": trade.from_user_id or 0,
                "to_user_id": trade.to_user_id or 0,
                "mined": bool(trade.mined),
                "tier": tiers_by_id.get(trade.from_user_id, "Iron"),
                "timestamp": ts,
            }
            if trade_type in ("mccc", "fuel", "gas"):
                meta[trade_type] = amt

            items.append(
                {
                    "uid": f"trade_executed_{trade.id}",
                    "title": f"Completed Trade: {amt:g} {trade_type.upper()}",
                    "subtitle": f"From {from_name} to {to_name}",
                    "description": f"Blockchain Trade Execution #{trade.id} • {'Mined' if trade.mined else 'Pending'}",
                    "source": "trading",
                    "kind": "trade_executed",
                    "route": "/I3lockchain",
                    "timestamp": ts,
                    "meta": meta,
                }
            )

        return jsonify({"items": items, "cursor": len(items), "deleted": []})
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_trading: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


@ki_ix_bp.route("/blockchain", methods=["GET"])
def ki_index_blockchain():
    """KI-IX blockchain index endpoint (I3Blocks + TrackBlocks with TFPS thermodynamics)."""
    try:
        blocks = []

        if I3Block is not None:
            i3_blocks = I3Block.query.order_by(I3Block.created_at.desc()).limit(25).all()
            for block in i3_blocks:
                uid = f"i3block_{block.id}"
                ts = format_timestamp(block.created_at) or 0
                mc_used = _safe_float(getattr(block, "mc_used", None), 0.0)
                fuel_used = _safe_float(getattr(block, "fuel_used", None), 0.0)
                gas_used = _safe_float(getattr(block, "gas_used", None), 0.0)
                minted_itc = _safe_float(getattr(block, "minted_itc", None), 0.0)
                subblocks = len(block.subblock_ids) if isinstance(block.subblock_ids, list) else 0
                txs = len(block.transactions_json) if isinstance(block.transactions_json, list) else 0
                raw_hash = getattr(block, "hash", None) or getattr(block, "block_hash", None) or ""
                short_hash = raw_hash[:16] if raw_hash else f"i3-{block.id}"

                blocks.append(
                    {
                        "id": uid,
                        "uid": uid,
                        "title": f"I3 Block #{getattr(block, 'block_index', block.id)}",
                        "subtitle": (
                            f"Hash {short_hash} • "
                            f"{block.created_at.strftime('%Y-%m-%d %H:%M') if block.created_at else 'Unknown'}"
                        ),
                        "description": (
                            f"{subblocks} subblocks • {txs} transactions • {minted_itc:.4f} ITC minted"
                        ),
                        "type": "blockchain",
                        "kind": "blockchain",
                        "source": "blockchain",
                        "route": "/I3lockchain",
                        "timestamp": ts,
                        "meta": {
                            "block_type": "i3",
                            "block_index": _safe_int(getattr(block, "block_index", block.id), block.id),
                            "block_hash": short_hash,
                            "subblocks": subblocks,
                            "tx_count": txs,
                            "mccc": mc_used,
                            "fuel": fuel_used,
                            "gas": gas_used,
                            "minted_itc": minted_itc,
                            "timestamp": ts,
                        },
                    }
                )

        track_blocks = TrackBlock.query.order_by(TrackBlock.timestamp.desc()).limit(25).all()
        tb_track_ids = {tb.track_id for tb in track_blocks if tb.track_id}
        tb_tracks = (
            Track.query.filter(Track.id.in_(tb_track_ids)).all()
            if tb_track_ids
            else []
        )
        tb_tracks_by_id = {t.id: t for t in tb_tracks}
        tb_users = _batch_users({t.user_id for t in tb_tracks if t.user_id})
        tb_tiers = _batch_tier_map(tb_users)
        thermo_map = _build_track_thermodynamics_map(tb_tracks)

        for block in track_blocks:
            uid = f"trackblock_{block.id}"
            ts = format_timestamp(block.timestamp) or 0
            track_obj = tb_tracks_by_id.get(block.track_id)
            genre_val = block.genre or (track_obj.genre if track_obj else None) or "MusicChain"
            artist_val = block.artistname or (track_obj.artistname if track_obj else None) or "Unknown Artist"
            title_val = block.title or (track_obj.trackname if track_obj else None) or f"Track #{block.track_id or block.id}"
            listens_val = _safe_int(block.listenings, 0)
            play_val = _safe_float(block.playtime, 0.0)
            mccc_val = _safe_float(block.mccc if block.mccc is not None else block.total_mccc, 0.0)
            fuel_val = _safe_float(block.fuel if block.fuel is not None else block.total_fuel, 0.0)
            gas_val = _safe_float(block.gas if block.gas is not None else block.total_gas, 0.0)
            roi_val = _safe_float(block.roi, 0.0)
            attraction_val = _safe_float(block.attraction_score, 0.0)
            likes_val = _safe_int(block.likes or block.like_count, 0)
            boosts_val = _safe_int(block.boosts or block.boost_count, 0)
            short_hash = (block.block_hash or "")[:16] or f"tb-{block.id}"
            tier_val = tb_tiers.get(track_obj.user_id, "Iron") if track_obj and track_obj.user_id else "Iron"
            thermo = thermo_map.get(int(block.track_id), _default_thermodynamics()) if block.track_id else _default_thermodynamics()

            blocks.append(
                {
                    "id": uid,
                    "uid": uid,
                    "title": f"Track Block #{block.id} — {title_val}",
                    "subtitle": f"{genre_val} • by {artist_val}",
                    "description": (
                        f"{listens_val} listens • {_format_duration(play_val)} playtime • "
                        f"💖 {likes_val} • 🔋 {boosts_val} • Attraction {attraction_val:.6f} • "
                        f"{thermo['heat_badge']}"
                    ),
                    "type": "blockchain",
                    "kind": "track_block",
                    "source": "blockchain",
                    "route": "/track_blockchain" if block.track_id else "/I3lockchain",
                    "timestamp": ts,
                    "meta": {
                        "block_type": "track",
                        "track_id": block.track_id or 0,
                        "artist": artist_val,
                        "genre": genre_val,
                        "tier": tier_val,
                        "listenings": listens_val,
                        "playtime": play_val,
                        "mccc": mccc_val,
                        "fuel": fuel_val,
                        "gas": gas_val,
                        "roi": roi_val,
                        "attraction_score": attraction_val,
                        "like_count": likes_val,
                        "boost_count": boosts_val,
                        "block_hash": short_hash,
                        "timestamp": ts,
                        **thermo,
                    },
                }
            )

        blocks.sort(key=lambda x: x.get("timestamp") or 0, reverse=True)
        blocks = blocks[:50]

        return jsonify({"items": blocks, "cursor": len(blocks), "deleted": []})
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_blockchain: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


def _ki_track_media_meta(track) -> dict[str, Any]:
    from routes.helpers.playback_thermodynamics import resolve_track_playback_mode
    from routes.helpers.track_enrichment import resolve_track_video_url

    video_url = resolve_track_video_url(
        track,
        static_folder=current_app.static_folder,
        upload_folder=current_app.config.get("UPLOAD_FOLDER", "static/uploads"),
        instance_path=current_app.instance_path,
        check_upload_exists=True,
        allow_reel_fallback=False,
    )
    return {
        "playback_mode": resolve_track_playback_mode(track),
        "has_video": bool(track.video_filename or video_url),
        "video_url": video_url,
    }


@ki_ix_bp.route("/library", methods=["GET"])
def ki_index_library():
    """KI-IX library index endpoint with TFPS thermodynamics."""
    try:
        tracks_q = Track.query.filter(Track.is_deleted.is_(False))
        try:
            from routes.helpers.track_publish_schema import filter_published_only

            tracks_q = filter_published_only(tracks_q)
        except Exception:
            pass
        tracks = tracks_q.order_by(Track.uploaded_at.desc()).limit(100).all()

        liked_ids = boosted_ids = followed_ids = downloaded_ids = commented_ids = favourited_ids = set()
        if getattr(current_user, "is_authenticated", False):
            uid = current_user.id
            liked_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=uid).all()}
            boosted_ids = {tid for (tid,) in db.session.query(UserBoost.track_id).filter_by(user_id=uid).all()}
            followed_ids = {
                tid for (tid,) in db.session.query(TrackFollower.track_id).filter_by(follower_id=uid).all()
            }
            downloaded_ids = {
                tid for (tid,) in db.session.query(Downloadings.track_id).filter_by(user_id=uid).all()
            }
            commented_ids = {
                tid for (tid,) in db.session.query(Commentings.track_id).filter_by(user_id=uid).all()
            }
            favourited_ids = {
                tid for (tid,) in db.session.query(UserFavourite.track_id).filter_by(user_id=uid).all()
            }

        users_by_id = _batch_users({t.user_id for t in tracks if t.user_id})
        tiers_by_id = _batch_tier_map(users_by_id)
        latest_blocks = _latest_track_blocks_by_track([t.id for t in tracks])
        thermo_map = _build_track_thermodynamics_map(tracks)

        from routes.user.listening_stats import track_listening_stats_map

        track_stats = track_listening_stats_map(
            [int(t.id) for t in tracks],
            {int(t.id): _safe_int(t.listenings, 0) for t in tracks},
        )

        items = []
        for track in tracks:
            actions = []
            if track.id in liked_ids:
                actions.append("liked")
            if track.id in boosted_ids:
                actions.append("boosted")
            if track.id in followed_ids:
                actions.append("followed")
            if track.id in downloaded_ids:
                actions.append("downloaded")
            if track.id in commented_ids:
                actions.append("commented")

            dur_sec = _safe_float(resolve_track_audio_duration(track), 0.0)
            playtime_val = _safe_float(
                track.playtime or track.total_given_playtime or dur_sec,
                0.0,
            )
            t_stat = track_stats.get(int(track.id), {})
            listenings_val = int(t_stat.get("total_listenings", _safe_int(track.listenings, 0)) or 0)
            unique_listeners_val = int(t_stat.get("unique_listeners", 0) or 0)
            genre_val = track.genre or "Unknown Genre"
            fallback_block = latest_blocks.get(track.id)
            mccc_val, fuel_val, gas_val = _resolve_track_resources(track, fallback_block)
            tier_val = tiers_by_id.get(track.user_id, "Iron")
            thermo = thermo_map.get(int(track.id), _default_thermodynamics())

            dur_str = _format_duration(dur_sec or playtime_val)
            play_str = _format_duration(playtime_val)
            subtitle_str = f"{genre_val} • by {track.artistname}"
            desc_str = (
                f"{listenings_val} listens • {play_str} playtime • "
                f"{thermo['thermal_badge']} • P_final {thermo['pressure_final']:.3f}"
            )
            if track.description and track.description.strip():
                desc_str = f"{desc_str} — {track.description.strip()}"

            ts = format_timestamp(track.uploaded_at) or 0
            items.append(
                {
                    "uid": f"track_{track.id}",
                    "title": track.title or track.trackname or f"Track #{track.id}",
                    "subtitle": subtitle_str,
                    "description": desc_str,
                    "source": "library",
                    "kind": "track",
                    "route": f"/track/{track.id}",
                    "timestamp": ts,
                    "meta": {
                        "track_id": track.id,
                        "genre": genre_val,
                        "artist": track.artistname or "Unknown Artist",
                        "username": (
                            users_by_id[track.user_id].username
                            if track.user_id and users_by_id.get(track.user_id)
                            else track.artistname
                        ),
                        "user_id": track.user_id,
                        "listenings": listenings_val,
                        "unique_listeners": unique_listeners_val,
                        "playtime": playtime_val,
                        "mccc": mccc_val,
                        "fuel": fuel_val,
                        "gas": gas_val,
                        "attraction_score": _safe_float(
                            track.attraction_score
                            or (fallback_block.attraction_score if fallback_block else 0.0),
                            0.0,
                        ),
                        "roi": _safe_float(
                            track.roi
                            if track.roi is not None
                            else (fallback_block.roi if fallback_block else 0.0),
                            0.0,
                        ),
                        "tier": tier_val,
                        "like_count": _safe_int(track.like_count, 0),
                        "boost_count": _safe_int(track.boost_count, 0),
                        "comment_count": _safe_int(track.comment_count, 0),
                        "downloads_count": _safe_int(track.downloads_count, 0),
                        "track_followers_count": _safe_int(track.track_followers_count, 0),
                        "video_resolution": getattr(track, "video_resolution", None) or "",
                        **_ki_track_media_meta(track),
                        "has_audio": bool(track.audio_filename),
                        "audio_filename": track.audio_filename or "",
                        "video_filename": track.video_filename or "",
                        "track_image_filename": track.track_image_filename or "",
                        "background_image_filename": getattr(track, "background_image_filename", None) or "",
                        "waveform_image_filename": track.waveform_image_filename or "",
                        "duration": dur_sec,
                        "duration_formatted": dur_str,
                        "actions": actions,
                        "is_favourited": track.id in favourited_ids,
                        "timestamp": ts,
                        **thermo,
                    },
                }
            )

        return jsonify({"items": items, "cursor": len(items), "deleted": []})
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_library: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


@ki_ix_bp.route("/stream", methods=["GET"])
def ki_index_stream():
    """KI-IX stream index endpoint — playable tracks and IX events with real playtime & TFPS."""
    try:
        listenings = (
            UserListening.query.order_by(UserListening.listened_at.desc())
            .limit(150)
            .all()
        )
        track_ids = {l.track_id for l in listenings if l.track_id}
        tracks_list = (
            Track.query.filter(Track.id.in_(track_ids), Track.is_deleted.is_(False)).all()
            if track_ids
            else []
        )
        tracks_by_id = {t.id: t for t in tracks_list}

        user_ids = {l.user_id for l in listenings if l.user_id} | {
            t.user_id for t in tracks_list if t.user_id
        }
        users_by_id = _batch_users(user_ids)
        tiers_by_id = _batch_tier_map(users_by_id)
        thermo_map = _build_track_thermodynamics_map(tracks_list)

        items = []
        for listening in listenings:
            track = tracks_by_id.get(listening.track_id)
            if not track:
                continue
            user = users_by_id.get(listening.user_id)
            creator_user = users_by_id.get(track.user_id) if track.user_id else None
            listener_name = user.username if user and not user.is_deleted else "listener"
            tier_val = tiers_by_id.get(listening.user_id, "Iron")
            playtime_val = _resolve_listening_playtime(listening)
            listenings_val = _safe_int(track.listenings, 0)
            genre_val = track.genre or "Unknown Genre"

            mccc_val = 0.0
            fuel_val = 0.0
            gas_val = 0.0
            try:
                if playtime_val > 0 and user:
                    rewards = calculate_resource_gain("SEC", playtime_val, user, creator_user)
                    if rewards and "listener" in rewards:
                        mccc_val = _safe_float(rewards["listener"].get("mccc"), 0.0)
                        fuel_val = _safe_float(rewards["listener"].get("fuel"), 0.0)
                        gas_val = _safe_float(rewards["listener"].get("gas"), 0.0)
            except Exception:
                pass

            if mccc_val == 0.0 and fuel_val == 0.0 and gas_val == 0.0:
                mccc_val, fuel_val, gas_val = _resolve_track_resources(track)

            dur_sec = _safe_float(resolve_track_audio_duration(track), 0.0)
            dur_str = _format_duration(playtime_val or dur_sec)
            thermo = thermo_map.get(int(track.id), _default_thermodynamics())
            ts = format_timestamp(listening.listened_at or listening.timestamp) or 0

            items.append(
                {
                    "uid": f"stream_ix_{listening.id}",
                    "title": f"{(track.title or track.trackname)} — {track.artistname}",
                    "subtitle": f"{genre_val} • listened by {listener_name}",
                    "description": (
                        f"{playtime_val:.1f}s playtime • {listenings_val} listens • "
                        f"{thermo['heat_badge']}"
                    ),
                    "source": "stream",
                    "kind": "ix_event",
                    "route": f"/musicchain?listen_id={listening.id}",
                    "timestamp": ts,
                    "meta": {
                        "ix1": len(items) + 1,
                        "ix2": listening.id,
                        "ix_id": listening.id,
                        "ix5": f"IX5::L::track_listen::{listening.id}",
                        "track_id": track.id,
                        "user_id": listening.user_id,
                        "listener": listener_name,
                        "artist": track.artistname or "Unknown Artist",
                        "genre": genre_val,
                        "listenings": listenings_val,
                        "playtime": playtime_val,
                        "duration": dur_sec,
                        "duration_formatted": dur_str,
                        "tier": tier_val,
                        "mccc": mccc_val,
                        "fuel": fuel_val,
                        "gas": gas_val,
                        "video_resolution": getattr(track, "video_resolution", None) or "",
                        **_ki_track_media_meta(track),
                        "has_audio": bool(track.audio_filename),
                        "audio_filename": track.audio_filename or "",
                        "video_filename": track.video_filename or "",
                        "track_image_filename": track.track_image_filename or "",
                        "background_image_filename": getattr(track, "background_image_filename", None) or "",
                        "waveform_image_filename": track.waveform_image_filename or "",
                        "timestamp": ts,
                        **thermo,
                    },
                }
            )
            if len(items) >= 100:
                break

        return jsonify({"items": items, "cursor": len(items), "deleted": []})
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_stream: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


@ki_ix_bp.route("/live", methods=["GET"])
def ki_index_live():
    """KI-IX live sessions index endpoint."""
    try:
        sessions = (
            LiveSession.query.filter(LiveSession.is_active.is_(True))
            .order_by(LiveSession.start_time.desc())
            .limit(50)
            .all()
        )
        if not sessions:
            sessions = LiveSession.query.order_by(LiveSession.start_time.desc()).limit(25).all()

        session_ids = [s.id for s in sessions]
        watch_totals = {}
        if session_ids:
            watch_rows = (
                db.session.query(
                    LiveSessionView.session_id,
                    func.coalesce(func.sum(LiveSessionView.seconds_viewed), 0.0),
                    func.max(LiveSessionView.last_watched_at),
                )
                .filter(LiveSessionView.session_id.in_(session_ids))
                .group_by(LiveSessionView.session_id)
                .all()
            )
            for sid, total_sec, last_watch in watch_rows:
                watch_totals[int(sid)] = (_safe_float(total_sec, 0.0), last_watch)

        users_by_id = _batch_users({s.host_id for s in sessions if s.host_id})
        tiers_by_id = _batch_tier_map(users_by_id)

        items = []
        for session in sessions:
            host = users_by_id.get(session.host_id)
            if not host or host.is_deleted:
                continue
            viewers = _safe_int(session.viewers_count, 0)
            total_sec, last_watch = watch_totals.get(int(session.id), (0.0, None))
            host_tier = tiers_by_id.get(session.host_id, "Iron")

            mccc_val = 0.0
            fuel_val = 0.0
            gas_val = 0.0
            if total_sec > 0.0:
                try:
                    rewards = calculate_resource_gain("SEC", total_sec, _IRON_TIER_STUB, host)
                    if rewards and "creator" in rewards:
                        mccc_val = _safe_float(rewards["creator"].get("mccc"), 0.0)
                        fuel_val = _safe_float(rewards["creator"].get("fuel"), 0.0)
                        gas_val = _safe_float(rewards["creator"].get("gas"), 0.0)
                except Exception:
                    pass

            ts = format_timestamp(last_watch or session.ended_at or session.start_time) or 0
            desc = (session.description or "").strip() or (
                f"{session.session_type or 'public'} • {viewers} viewers • {_format_duration(total_sec)} watchtime"
            )

            items.append(
                {
                    "uid": f"live_{session.id}",
                    "title": session.title or f"Live Session by {host.username}",
                    "subtitle": f"hosted by {host.username} • {'LIVE' if session.is_live or session.is_active else 'Ended'}",
                    "description": desc,
                    "source": "live",
                    "kind": "live_session",
                    "route": f"/live_session/{session.id}/view",
                    "timestamp": ts,
                    "meta": {
                        "session_id": session.id,
                        "host_id": session.host_id,
                        "host_username": host.username,
                        "artist": host.username,
                        "tier": host_tier,
                        "viewers_count": viewers,
                        "playtime": total_sec,
                        "mccc": mccc_val,
                        "fuel": fuel_val,
                        "gas": gas_val,
                        "session_type": session.session_type or "public",
                        "media_kind": session.media_kind or "video",
                        "is_active": bool(session.is_active),
                        "is_live": bool(session.is_live),
                        "timestamp": ts,
                    },
                }
            )

        return jsonify({"items": items, "cursor": len(items), "deleted": []})
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_live: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


@ki_ix_bp.route("/feed", methods=["GET"])
def ki_index_feed():
    """KI-IX general feed endpoint."""
    try:
        items = []

        tracks_q = Track.query.filter(Track.is_deleted.is_(False))
        try:
            from routes.helpers.track_publish_schema import filter_published_only

            tracks_q = filter_published_only(tracks_q)
        except Exception:
            pass
        tracks = tracks_q.order_by(Track.uploaded_at.desc()).limit(15).all()
        thermo_map = _build_track_thermodynamics_map(tracks)
        feed_owners = _batch_users({t.user_id for t in tracks if t.user_id})
        for track in tracks:
            ts = format_timestamp(track.uploaded_at) or 0
            thermo = thermo_map.get(int(track.id), _default_thermodynamics())
            items.append(
                {
                    "uid": f"feed_track_{track.id}",
                    "id": f"track_{track.id}",
                    "title": track.title or track.trackname,
                    "subtitle": f"New upload by {track.artistname}",
                    "description": f"{track.genre or 'MusicChain'} • {thermo['thermal_badge']}",
                    "source": "library",
                    "kind": "track",
                    "type": "library",
                    "route": f"/track/{track.id}",
                    "timestamp": ts,
                    "meta": {
                        "track_id": track.id,
                        "genre": track.genre or "Unknown Genre",
                        "artist": track.artistname or "Unknown Artist",
                        "username": (
                            feed_owners[track.user_id].username
                            if track.user_id and feed_owners.get(track.user_id)
                            else track.artistname
                        ),
                        "user_id": track.user_id,
                        "listenings": _safe_int(track.listenings, 0),
                        "playtime": _safe_float(track.playtime, 0.0),
                        "mccc": _safe_float(track.stored_mccc or track.mccc, 0.0),
                        "fuel": _safe_float(track.fuel, 0.0),
                        "gas": _safe_float(track.gas, 0.0),
                        "timestamp": ts,
                        **thermo,
                    },
                }
            )

        interactions = TInteraction.query.order_by(TInteraction.timestamp.desc()).limit(15).all()
        int_tracks = {t.id: t for t in Track.query.filter(Track.id.in_({i.track_id for i in interactions if i.track_id})).all()}
        int_users = _batch_users({i.user_id for i in interactions if i.user_id})
        for interaction in interactions:
            track = int_tracks.get(interaction.track_id)
            user = int_users.get(interaction.user_id)
            if track and user and not user.is_deleted:
                ts = format_timestamp(interaction.timestamp) or 0
                items.append(
                    {
                        "uid": f"interaction_{interaction.id}",
                        "id": f"interaction_{interaction.id}",
                        "title": f"{user.username} {interaction.interaction_type}d {track.title or track.trackname}",
                        "subtitle": f"{interaction.interaction_type} interaction",
                        "description": f"{track.genre or 'Track'} • by {track.artistname}",
                        "source": "feed",
                        "kind": "interaction",
                        "type": "interaction",
                        "route": f"/track/{track.id}",
                        "timestamp": ts,
                        "meta": {
                            "track_id": track.id,
                            "timestamp": ts,
                        },
                    }
                )

        items.sort(key=lambda x: x.get("timestamp") or 0, reverse=True)
        items = items[:50]

        return jsonify({"items": items, "cursor": len(items), "deleted": []})
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_feed: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


@ki_ix_bp.route("/search", methods=["GET"])
def ki_index_search():
    """KI-IX unified search endpoint."""
    try:
        query = request.args.get("q", "").strip()
        source = request.args.get("source", "all")
        limit = min(_safe_int(request.args.get("limit", 20), 20), 50)

        if not query:
            return jsonify({"items": [], "cursor": 0, "deleted": []})

        items = []

        if source in ["all", "library"]:
            tracks = (
                Track.query.filter(
                    and_(
                        Track.is_deleted.is_(False),
                        or_(
                            Track.title.ilike(f"%{query}%"),
                            Track.trackname.ilike(f"%{query}%"),
                            Track.artistname.ilike(f"%{query}%"),
                            Track.genre.ilike(f"%{query}%"),
                        ),
                    )
                )
                .order_by(Track.uploaded_at.desc())
                .limit(limit)
                .all()
            )
            users_by_id = _batch_users({t.user_id for t in tracks if t.user_id})
            tiers_by_id = _batch_tier_map(users_by_id)
            thermo_map = _build_track_thermodynamics_map(tracks)

            for track in tracks:
                thermo = thermo_map.get(int(track.id), _default_thermodynamics())
                mccc_val, fuel_val, gas_val = _resolve_track_resources(track)
                playtime_val = _safe_float(track.playtime or track.total_given_playtime, 0.0)
                ts = format_timestamp(track.uploaded_at) or 0
                items.append(
                    {
                        "uid": f"track_{track.id}",
                        "title": track.title or track.trackname,
                        "subtitle": f"{track.genre or 'Unknown Genre'} • by {track.artistname}",
                        "description": track.description or (
                            f"{_safe_int(track.listenings, 0)} listens • "
                            f"{_format_duration(playtime_val)} playtime • {thermo['thermal_badge']}"
                        ),
                        "source": "library",
                        "kind": "track",
                        "route": f"/track/{track.id}",
                        "timestamp": ts,
                        "meta": {
                            "track_id": track.id,
                            "genre": track.genre or "Unknown Genre",
                            "artist": track.artistname or "Unknown Artist",
                            "username": (
                                users_by_id[track.user_id].username
                                if track.user_id and users_by_id.get(track.user_id)
                                else track.artistname
                            ),
                            "user_id": track.user_id,
                            "listenings": _safe_int(track.listenings, 0),
                            "playtime": playtime_val,
                            "mccc": mccc_val,
                            "fuel": fuel_val,
                            "gas": gas_val,
                            "tier": tiers_by_id.get(track.user_id, "Iron"),
                            "like_count": _safe_int(track.like_count, 0),
                            "timestamp": ts,
                            **thermo,
                        },
                    }
                )

        if source in ["all", "users"]:
            users = (
                User.query.filter(
                    and_(
                        User.is_deleted.is_(False),
                        or_(
                            User.username.ilike(f"%{query}%"),
                            User.display_name.ilike(f"%{query}%"),
                        ),
                    )
                )
                .order_by(User.created_at.desc())
                .limit(limit)
                .all()
            )
            tiers_by_id = _batch_tier_map({int(u.id): u for u in users})

            for user in users:
                ts = format_timestamp(user.created_at) or 0
                tier_val = tiers_by_id.get(int(user.id), "Iron")
                items.append(
                    {
                        "uid": f"user_{user.id}",
                        "title": user.username,
                        "subtitle": user.display_name or user.username,
                        "description": user.bio or f"{tier_val} Member",
                        "source": "users",
                        "kind": "user",
                        "route": f"/user/{user.username}",
                        "timestamp": ts,
                        "meta": {
                            "user_id": user.id,
                            "badge": user.badge or tier_val,
                            "tier": tier_val,
                            "role": user.role or "member",
                            "timestamp": ts,
                        },
                    }
                )

        items.sort(key=lambda x: x.get("timestamp") or 0, reverse=True)

        return jsonify(
            {
                "items": items,
                "cursor": len(items),
                "deleted": [],
                "query": query,
                "source": source,
            }
        )
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_search: {str(e)}")
        return jsonify({"items": [], "cursor": 0, "deleted": []})


@ki_ix_bp.route("/stats", methods=["GET"])
def ki_index_stats():
    """KI-IX platform statistics endpoint."""
    try:
        stats = {
            "total_tracks": Track.query.filter(Track.is_deleted.is_(False)).count(),
            "total_users": User.query.filter(User.is_deleted.is_(False)).count(),
            "active_live_sessions": LiveSession.query.filter(LiveSession.is_active.is_(True)).count(),
            "total_listens": UserListening.query.count(),
            "total_interactions": TInteraction.query.count(),
            "active_campaigns": AdvertisingCampaign.query.filter(
                AdvertisingCampaign.is_active.is_(True)
            ).count(),
            "open_trade_offers": TradeOffer.query.filter(TradeOffer.status == "open").count(),
        }

        return jsonify(
            {
                "success": True,
                "stats": stats,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
    except Exception as e:
        current_app.logger.error(f"Error in ki_index_stats: {str(e)}")
        return jsonify({"success": False, "error": str(e)})


def get_user_safely(user_id):
    """Get user safely with deletion check."""
    try:
        return User.query.get(user_id)
    except Exception:
        return None


def get_track_safely(track_id):
    """Get track safely with deletion check."""
    try:
        return Track.query.get(track_id)
    except Exception:
        return None


def format_timestamp(timestamp):
    """Format timestamp safely."""
    try:
        return int(timestamp.timestamp()) if timestamp else None
    except Exception:
        return None


def create_response_item(uid, title, subtitle, description, source, kind, route, timestamp, meta):
    """Create standardized response item."""
    return {
        "uid": uid,
        "title": title,
        "subtitle": subtitle,
        "description": description,
        "source": source,
        "kind": kind,
        "route": route,
        "timestamp": format_timestamp(timestamp) or 0,
        "meta": meta,
    }
