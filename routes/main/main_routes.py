"""
Main routes module
Handles main pages, index, welcome, and core navigation
"""

import json
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_cors import cross_origin
from flask_login import current_user, login_required
from sqlalchemy import Numeric, or_, text
from sqlalchemy.sql import func
from urllib.parse import quote_plus

from extensions import db
from routes.helpers.settings_track_helpers import get_user_settings_track
from blockchain_models import (
    Advertiser,
    AdvertisingCampaign,
    AdvertisingView,
    AIAExchange,
    Commentings,
    Downloadings,
    MusicChain,
    MusicChainLog,
    PInteraction,
    TInteraction,
    Track,
    TrackFollower,
    TrackLikenings,
    User,
    UserBoost,
    UserLike,
    UserListening,
)
from routes.helpers.helpers import SafeBalance, safe_decimal
from routes.helpers.helpers_complete import (
    build_stream_action_catalog,
    ensure_musicchain_user,
    format_signed,
    get_stream_interaction_spec,
)
from routes.helpers.interaction_data import build_interaction_data
from routes.helpers.live_dashboard_helpers import (
    build_live_metrics_payload,
    empty_dashboard_cached_data,
    get_blockchain_metrics_direct,
    get_global_blockchain_stats,
    get_global_model_stats,
)
from routes.tier.tier_functions import apply_mult, calculate_resource_gain, resolve_tier, split_mults
from routes.helpers.advertising_helpers import (
    build_musicchain_ads_state,
    build_stream_ads_page_context,
)
from routes.helpers.musicchain_live_data import (
    apply_treasury_burns_to_chain_totals,
    apply_treasury_burns_to_listening_totals,
    build_musicchain_live_sia_state,
    build_musicchain_live_watch_state,
    build_stream_sia_state,
    stream_burned_resources as _stream_burned_resources,
)
from routes.user.listening_stats import (
    count_platform_unique_listeners,
    sum_platform_listening_events,
    top_tracks_listening_breakdown,
    track_listening_stats_map,
)
try:
    from routes.helpers.presence_helpers import get_online_users_count, presence_snapshot
except ImportError:
    def get_online_users_count(minutes=15):
        return 0

    def presence_snapshot(minutes=15):
        return {"online_users": 0, "window_minutes": minutes}

try:
    from routes.constants.constants import IRON_TIER_STUB
except ImportError:
    from constants import IRON_TIER_STUB

try:
    from routes.models.models import MetricSnapshotSecond
except ImportError:
    MetricSnapshotSecond = None

try:
    from musicchain.core.network_terminal import (
        build_network_terminal_payload,
        empty_network_terminal_payload,
    )
except ImportError:
    build_network_terminal_payload = None

    def empty_network_terminal_payload():
        return {
            "window_days": 13,
            "as_of": "",
            "role_definitions": {},
            "lifetime": {
                "creators": 0,
                "contributors": 0,
                "activists": 0,
                "creator_only": 0,
                "total_users": 0,
                "shares": {
                    "creator": 0.0,
                    "contributor": 0.0,
                    "activist": 0.0,
                    "creator_only": 0.0,
                },
                "bars": {"creator": 0, "contributor": 0, "activist": 0},
            },
            "active": {
                "creators": 0,
                "contributors": 0,
                "activists": 0,
                "creator_only": 0,
                "total_users": 0,
                "shares": {
                    "creator": 0.0,
                    "contributor": 0.0,
                    "activist": 0.0,
                    "creator_only": 0.0,
                },
                "bars": {"creator": 0, "contributor": 0, "activist": 0},
                "fsi": 0.0,
                "health": {
                    "state": "stable",
                    "label": "STABLE",
                    "badge": "🟢",
                    "color": "stable",
                },
            },
            "resources_13d": {
                "creator_gas": 0.0,
                "contributor_fuel": 0.0,
                "activist_mccc": 0.0,
                "chain_burn_gas": 0.0,
                "source": "unavailable",
            },
            "economic_efficiency": {
                "activist_to_creator": {
                    "activists": 0,
                    "creators_rewarded": 0,
                    "cei_pct": 0.0,
                },
                "ecosystem_health": {"index_pct": 0.0, "bar": 0},
            },
            "top_creators_13d": [],
            "triads_formed_13d": {
                "formed": 0,
                "tracks_with_activity": 0,
                "density_pct": 0.0,
                "resonance": {
                    "state": "low",
                    "label": "LOW",
                    "badge": "🌑",
                    "color": "low",
                },
                "definition": "",
            },
            "recent_triad_activity": [],
            "multi_role_note": "",
            "identity_chain": {
                "creators": 0,
                "verified": 0,
                "emerging": 0,
                "unverified": 0,
                "disputed": 0,
                "authenticity_pct": 0.0,
                "identity_pressure_pct": 0.0,
                "trust_density_pct": 0.0,
                "proof_counts": {
                    "website": 0,
                    "social": 0,
                    "community": 0,
                    "signature": 0,
                    "claims": 0,
                },
                "top_verified_creators": [],
            },
        }


def resolve_network_terminal_payload(session=None, *, use_cache: bool = True):
    """Dashboard triad payload; never raises (missing module or DB errors)."""
    from musicchain.core.dashboard_cache import get_cached, network_terminal_ttl, set_cached

    if use_cache:
        cached = get_cached("network_terminal")
        if cached is not None:
            return cached

    target = session or db.session
    if build_network_terminal_payload is None:
        return empty_network_terminal_payload()
    try:
        payload = build_network_terminal_payload(target)
    except Exception as exc:
        current_app.logger.warning("Network terminal payload skipped: %s", exc)
        payload = empty_network_terminal_payload()

    if use_cache:
        set_cached("network_terminal", payload, ttl=network_terminal_ttl())
    return payload


def _aggregate_dashboard_mccc():
    """McCC generation totals via SQL aggregates (avoids Track.query.all())."""
    mccc_per_sec_listener = Decimal("0.0000003521316")
    mccc_per_sec_creator = Decimal("0.00000000361")
    mccc_per_sec_chain = Decimal("0.00000000301")
    active_tracks = or_(Track.is_deleted == False, Track.is_deleted.is_(None))  # noqa: E712

    totals = (
        db.session.query(
            func.coalesce(func.sum(Track.playtime), 0),
            func.coalesce(func.sum(Track.track_followers_count), 0),
            func.coalesce(func.sum(Track.downloads_count), 0),
        )
        .filter(active_tracks)
        .one()
    )
    playtime_sum = Decimal(str(totals[0] or 0))
    followers_sum = int(totals[1] or 0)
    downloads_sum = int(totals[2] or 0)

    listener_mccc_total = float(round(playtime_sum * mccc_per_sec_listener, 10))
    creator_mccc_total = float(round(playtime_sum * mccc_per_sec_creator, 10))
    chain_mccc_total = float(round(playtime_sum * mccc_per_sec_chain, 10))
    followers_mccc_total = float(round(Decimal(followers_sum) * Decimal("0.025"), 10))
    downloads_mccc_total = float(round(Decimal(downloads_sum) * Decimal("0.333"), 10))
    total_mccc_generated = round(
        listener_mccc_total
        + creator_mccc_total
        + chain_mccc_total
        + followers_mccc_total
        + downloads_mccc_total,
        10,
    )
    return listener_mccc_total, creator_mccc_total, chain_mccc_total, total_mccc_generated


def _dashboard_listening_stats():
    """Platform listening breakdown; falls back when ledger columns are missing."""
    try:
        return (
            sum_platform_listening_events(),
            count_platform_unique_listeners(),
            top_tracks_listening_breakdown(limit=10),
        )
    except Exception as exc:
        current_app.logger.warning("Dashboard listening stats skipped: %s", exc)
        fallback_listenings = int(
            db.session.query(func.coalesce(func.sum(Track.listenings), 0)).scalar() or 0
        )
        return fallback_listenings, 0, []


def _render_network_terminal_panel(network_terminal):
    """Pre-render network terminal partial; never breaks the dashboard page."""
    try:
        return render_template(
            "partials/network_terminal_panel.html",
            network_terminal=network_terminal,
        )
    except Exception as exc:
        current_app.logger.warning("Network terminal panel render skipped: %s", exc)
        return (
            '<section id="network-terminal" class="dashboard-section network-terminal-section" '
            'aria-label="Network Terminal"><p class="section-subtitle">'
            "Network terminal stats are temporarily unavailable.</p></section>"
        )


def _dashboard_default_context(title: str, *, light: bool = False) -> dict:
    """Safe defaults for every variable used by dashboard_new.html."""
    if light:
        network_terminal = empty_network_terminal_payload()
        network_terminal_html = (
            '<section id="network-terminal" class="dashboard-section network-terminal-section" '
            'data-lazy="1" aria-label="Network Terminal">'
            '<p class="section-subtitle">Network terminal loading…</p></section>'
        )
    else:
        network_terminal = resolve_network_terminal_payload(db.session)
        network_terminal_html = _render_network_terminal_panel(network_terminal)

    return {
        "title": title,
        "dashboard_error": None,
        "network_terminal_lazy": light,
        "iron_users": 0,
        "bronze_users": 0,
        "silver_users": 0,
        "gold_users": 0,
        "platinum_users": 0,
        "emerald_users": 0,
        "diamond_users": 0,
        "saphir_users": 0,
        "pearl_users": 0,
        "total_users": 0,
        "logged_in_users": 0,
        "currently_logged_in_users": 0,
        "total_mccc_balance": 0,
        "total_mccc_done": 0,
        "total_claimed_free_mccc": 0,
        "activated_mccc_sum": 0,
        "total_itc_balance": 0,
        "total_pinteraction_balance": 0,
        "total_tinteraction_balance": 0,
        "total_pias": 0,
        "total_tias": 0,
        "total_pinteractions_done": 0,
        "total_tinteractions_done": 0,
        "total_interactions_done": 0,
        "total_interactions_sum": 0,
        "total_available_interaction_balance": 0,
        "total_fuel_balance": 0,
        "total_gas_balance": 0,
        "total_activated_fuels": 0,
        "total_activated_gass": 0,
        "musicchain_balance_mccc": 0.0,
        "musicchain_balance_fuel": 0.0,
        "musicchain_balance_gas": 0.0,
        "musicchain_balance_itc": 0.0,
        "onchain_treasury_mccc": 0.0,
        "onchain_treasury_fuel": 0.0,
        "onchain_treasury_gas": 0.0,
        "onchain_treasury_itc": 0.0,
        "burned_mccc": 0.0,
        "burned_fuel": 0.0,
        "burned_gas": 0.0,
        "burned_total": 0.0,
        "total_tracks": 0,
        "total_tracks_playtime": 0,
        "total_tracks_listenings": 0,
        "platform_unique_listeners": 0,
        "track_listening_highlights": [],
        "total_tracks_likes": 0,
        "total_tracks_boosts": 0,
        "total_tracks_track_follows": 0,
        "total_tracks_downloads": 0,
        "total_tracks_comments": 0,
        "listener_mccc_total": 0,
        "creator_mccc_total": 0,
        "chain_mccc_total": 0,
        "total_mccc_generated": 0,
        "network_terminal": network_terminal,
        "network_terminal_html": network_terminal_html,
        "seed_node": {
            "pending": 0,
            "validated": 0,
            "rooted": 0,
            "total_invitations": 0,
            "rewards": {"itc": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0, "events": 0},
            "by_reason": {},
        },
        "trust_ledger": None,
        "discovery_north_star": {
            "today": 0,
            "window_days": 14,
            "window_total": 0,
            "series": [],
        },
    }


def _user_badge_counts() -> dict:
    """Single GROUP BY for all badge tiers excluding deleted users."""
    rows = (
        db.session.query(User.badge, func.count(User.id))
        .filter(or_(User.is_deleted == False, User.is_deleted.is_(None)))
        .group_by(User.badge)
        .all()
    )
    counts = {}
    for badge, count in rows:
        key = str(badge or "").strip().casefold()
        counts[key] = counts.get(key, 0) + int(count or 0)
    return {
        "iron_users": counts.get("iron", 0),
        "bronze_users": counts.get("bronze", 0),
        "silver_users": counts.get("silver", 0),
        "gold_users": counts.get("gold", 0),
        "platinum_users": counts.get("platinum", 0),
        "emerald_users": counts.get("emerald", 0),
        "diamond_users": counts.get("diamond", 0),
        "saphir_users": counts.get("saphir", 0),
        "pearl_users": counts.get("pearl", 0),
        "total_users": sum(counts.values()),
    }


def _track_aggregate_row():
    """One query for track totals used by dashboard sections."""
    active_tracks = or_(Track.is_deleted == False, Track.is_deleted.is_(None))  # noqa: E712
    return (
        db.session.query(
            func.count(Track.id),
            func.coalesce(func.sum(Track.playtime), 0),
            func.coalesce(func.sum(Track.listenings), 0),
            func.coalesce(func.sum(Track.like_count), 0),
            func.coalesce(func.sum(Track.boost_count), 0),
            func.coalesce(func.sum(Track.track_followers_count), 0),
            func.coalesce(func.sum(Track.downloads_count), 0),
            func.coalesce(func.sum(Track.comment_count), 0),
            func.coalesce(
                func.sum(
                    Track.like_count * Decimal("0.00850")
                    + Track.boost_count * Decimal("0.00350")
                    + Track.track_followers_count * Decimal("0.00350")
                    + Track.downloads_count * Decimal("0.00350")
                    + Track.comment_count * Decimal("0.00600")
                    + Track.playtime * Decimal("0.0000007")
                ),
                0,
            ),
            func.coalesce(
                func.sum(
                    Track.like_count * Decimal("0.00400")
                    + Track.boost_count * Decimal("0.00160")
                    + Track.track_followers_count * Decimal("0.00160")
                    + Track.downloads_count * Decimal("0.00160")
                    + Track.comment_count * Decimal("0.00160")
                    + Track.playtime * Decimal("0.0000000131")
                ),
                0,
            ),
        )
        .filter(active_tracks)
        .one()
    )


def _resolve_musicchain_treasury_balances() -> dict:
    """Return off-chain MusicChain, burned-into-chain, and on-chain treasury balances."""
    mc = MusicChain.query.order_by(MusicChain.id.asc()).first()
    res = {
        "musicchain_balance_mccc": float(getattr(mc, "musicchain_balance_mccc", 0.0) or 0.0) if mc else 0.0,
        "musicchain_balance_fuel": float(getattr(mc, "musicchain_balance_fuel", 0.0) or 0.0) if mc else 0.0,
        "musicchain_balance_gas": float(getattr(mc, "musicchain_balance_gas", 0.0) or 0.0) if mc else 0.0,
        "musicchain_balance_itc": float(getattr(mc, "musicchain_balance_itc", 0.0) or 0.0) if mc else 0.0,
        "burned_mccc": float(getattr(mc, "burned_mccc", 0.0) or 0.0) if mc else 0.0,
        "burned_fuel": float(getattr(mc, "burned_fuel", 0.0) or 0.0) if mc else 0.0,
        "burned_gas": float(getattr(mc, "burned_gas", 0.0) or 0.0) if mc else 0.0,
        "burned_total": float(getattr(mc, "burned_total", 0.0) or 0.0) if mc else 0.0,
        "onchain_treasury_mccc": 0.0,
        "onchain_treasury_fuel": 0.0,
        "onchain_treasury_gas": 0.0,
        "onchain_treasury_itc": 0.0,
    }
    try:
        from hybrid_bridge import sync_musicchain_treasury_balances

        synced = sync_musicchain_treasury_balances(musicchain=mc, persist=False)
        if synced:
            res["musicchain_balance_mccc"] = float(synced.get("mccc", res["musicchain_balance_mccc"]) or 0.0)
            res["musicchain_balance_fuel"] = float(synced.get("fuel", res["musicchain_balance_fuel"]) or 0.0)
            res["musicchain_balance_gas"] = float(synced.get("gas", res["musicchain_balance_gas"]) or 0.0)
            res["musicchain_balance_itc"] = float(synced.get("itc", res["musicchain_balance_itc"]) or 0.0)
    except Exception:
        pass
    try:
        from blockchain_models import MusicChainOnchainTreasury

        onchain = MusicChainOnchainTreasury.query.order_by(MusicChainOnchainTreasury.id.asc()).first()
        if onchain:
            res["onchain_treasury_mccc"] = float(getattr(onchain, "balance_mccc", 0.0) or 0.0)
            res["onchain_treasury_fuel"] = float(getattr(onchain, "balance_fuel", 0.0) or 0.0)
            res["onchain_treasury_gas"] = float(getattr(onchain, "balance_gas", 0.0) or 0.0)
            res["onchain_treasury_itc"] = float(getattr(onchain, "balance_itc", 0.0) or 0.0)
    except Exception:
        pass
    return res


def _gather_dashboard_stats(title: str) -> dict:
    """Collect dashboard metrics; individual sections fail soft."""
    from musicchain.core.dashboard_cache import dashboard_stats_ttl, get_cached, set_cached

    cached = get_cached("dashboard_stats")
    if cached is not None:
        ctx = dict(cached)
        ctx["title"] = title
        ctx.update(_resolve_musicchain_treasury_balances())
        ctx["network_terminal_lazy"] = False
        ctx["network_terminal"] = resolve_network_terminal_payload(db.session)
        ctx["network_terminal_html"] = _render_network_terminal_panel(ctx["network_terminal"])
        return ctx

    ctx = _dashboard_default_context(title, light=True)
    active_user_filter = or_(User.is_deleted == False, User.is_deleted.is_(None))

    def _step(name, fn):
        try:
            fn()
        except Exception as exc:
            current_app.logger.warning("Dashboard stat %s skipped: %s", name, exc)

    _step(
        "users",
        lambda: ctx.update(
            {
                **_user_badge_counts(),
                "currently_logged_in_users": get_online_users_count(minutes=15),
            }
        ),
    )
    ctx["logged_in_users"] = ctx["currently_logged_in_users"]

    def _balances():
        total_users = ctx["total_users"] or db.session.query(User.id).filter(active_user_filter).count()
        total_mccc_balance = (
            db.session.query(db.func.sum(User.mccc_balance)).filter(active_user_filter).scalar() or 0
        )
        activated_mccc_sum = (
            db.session.query(db.func.sum(User.activated_mccc)).filter(active_user_filter).scalar()
            or 0.0
        )
        treasury_balances = _resolve_musicchain_treasury_balances()
        ctx.update(
            {
                "total_mccc_balance": total_mccc_balance,
                "total_claimed_free_mccc": total_users * 3.1333,
                "activated_mccc_sum": activated_mccc_sum,
                "total_mccc_done": (
                    float(total_mccc_balance or 0.0)
                    + float(activated_mccc_sum or 0.0)
                    + float(treasury_balances.get("burned_mccc", 0.0) or 0.0)
                    + float(treasury_balances.get("onchain_treasury_mccc", 0.0) or 0.0)
                ),
                "total_itc_balance": (
                    db.session.query(db.func.sum(User.itc_balance)).filter(active_user_filter).scalar()
                    or 0
                ),
                "total_pinteraction_balance": (
                    db.session.query(db.func.sum(User.pinteraction_balance)).filter(active_user_filter).scalar()
                    or 0
                ),
                "total_tinteraction_balance": (
                    db.session.query(db.func.sum(User.tinteraction_balance)).filter(active_user_filter).scalar()
                    or 0
                ),
            }
        )
        ctx["total_available_interaction_balance"] = (
            ctx["total_pinteraction_balance"] + ctx["total_tinteraction_balance"]
        )
        ctx.update(treasury_balances)

    _step("balances", _balances)

    def _interactions():
        total_pinteractions_done = PInteraction.query.count()
        total_tinteractions_done = TInteraction.query.count()
        ctx.update(
            {
                "total_pinteractions_done": total_pinteractions_done,
                "total_tinteractions_done": total_tinteractions_done,
                "total_interactions_done": total_pinteractions_done + total_tinteractions_done,
                "total_pias": ctx["total_pinteraction_balance"] + total_pinteractions_done,
                "total_tias": ctx["total_tinteraction_balance"] + total_tinteractions_done,
            }
        )
        ctx["total_interactions_sum"] = ctx["total_pias"] + ctx["total_tias"]

    _step("interactions", _interactions)

    def _tracks_and_fuel():
        track_row = _track_aggregate_row()
        given_playtime = float(track_row[1] or 0)
        listened_fuel = round(given_playtime * -0.0000007, 10)
        listening_gas = round(given_playtime * -0.0000000131, 10)
        track_fuels = float(track_row[8] or 0)
        track_gass = float(track_row[9] or 0)
        pinteraction_fuels = (
            db.session.query(
                db.func.sum(PInteraction.pinteraction_count * Decimal("0.00350"))
            ).scalar()
            or 0
        )
        pinteraction_gass = (
            db.session.query(
                db.func.sum(PInteraction.pinteraction_count * Decimal("0.00160"))
            ).scalar()
            or 0
        )
        ctx.update(
            {
                "total_tracks": int(track_row[0] or 0),
                "total_tracks_playtime": given_playtime,
                "total_tracks_listenings": int(track_row[2] or 0),
                "total_tracks_likes": int(track_row[3] or 0),
                "total_tracks_boosts": int(track_row[4] or 0),
                "total_tracks_track_follows": int(track_row[5] or 0),
                "total_tracks_downloads": int(track_row[6] or 0),
                "total_tracks_comments": int(track_row[7] or 0),
                "total_fuel_balance": (
                    db.session.query(
                        db.func.sum(
                            User.fuel_balance
                            + User.free_fuel
                            + User.generated_fuel
                            + User.aactions_fuel
                        )
                    )
                    .filter(active_user_filter)
                    .scalar()
                    or 0
                ),
                "total_gas_balance": (
                    db.session.query(
                        db.func.sum(
                            User.gas_balance
                            + User.free_gas
                            + User.generated_gas
                            + User.pactions_gas
                        )
                    )
                    .filter(active_user_filter)
                    .scalar()
                    or 0
                ),
                "total_activated_fuels": track_fuels + float(pinteraction_fuels) + listened_fuel,
                "total_activated_gass": track_gass + float(pinteraction_gass) + listening_gas,
            }
        )
        listenings, unique_listeners, highlights = _dashboard_listening_stats()
        ctx.update(
            {
                "total_tracks_listenings": listenings,
                "platform_unique_listeners": unique_listeners,
                "track_listening_highlights": highlights,
            }
        )

    _step("tracks_and_fuel", _tracks_and_fuel)

    def _mccc():
        listener_mccc_total, creator_mccc_total, chain_mccc_total, total_mccc_generated = (
            _aggregate_dashboard_mccc()
        )
        ctx.update(
            {
                "listener_mccc_total": listener_mccc_total,
                "creator_mccc_total": creator_mccc_total,
                "chain_mccc_total": chain_mccc_total,
                "total_mccc_generated": total_mccc_generated,
            }
        )

    _step("mccc", _mccc)

    def _seed_node():
        from musicchain.network.community_reward_pipeline import dashboard_seed_node_stats

        ctx["seed_node"] = dashboard_seed_node_stats(db.session)

    _step("seed_node", _seed_node)

    def _discovery_north_star():
        from musicchain.core.discovery_events import load_discovery_daily_rollup

        ctx["discovery_north_star"] = load_discovery_daily_rollup(db.session, days=14)

    _step("discovery_north_star", _discovery_north_star)

    # Inline network terminal — tab must render even when lazy HTML API is absent on deploy.
    ctx["network_terminal_lazy"] = False
    ctx["network_terminal"] = resolve_network_terminal_payload(db.session)
    ctx["network_terminal_html"] = _render_network_terminal_panel(ctx["network_terminal"])
    to_cache = dict(ctx)
    to_cache.pop("title", None)
    to_cache.pop("network_terminal_html", None)
    to_cache.pop("network_terminal", None)
    set_cached("dashboard_stats", to_cache, ttl=dashboard_stats_ttl())
    return ctx


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False


def _apply_treasury_burns_to_chain_totals(
    total_rewards,
    total_rewards_base,
    total_rewards_diff,
    burned_resources,
    tokens,
):
    apply_treasury_burns_to_chain_totals(
        total_rewards,
        total_rewards_base,
        total_rewards_diff,
        burned_resources,
        tokens,
    )


def _chain_reward_keys(record):
    """Normalize chain-role reward keys (chain_* vs musicchain_*)."""
    if "chain_rewards" in record:
        tier = record["chain_rewards"]
    else:
        tier = record.get("musicchain_rewards", {})
    if "chain_rewards_base" in record:
        base = record["chain_rewards_base"]
    else:
        base = record.get("musicchain_rewards_base", tier)
    return tier, base


# Create blueprint
main_bp = Blueprint('main', __name__)


@main_bp.app_template_filter("format_time")
def _format_time_filter(seconds):
    """Dashboard-safe playtime formatter (also registered on app in app_clean)."""
    if seconds is None:
        return "0s"
    try:
        total_seconds = int(float(seconds))
    except (TypeError, ValueError):
        return "0s"
    years, remainder = divmod(total_seconds, 31536000)
    days, remainder = divmod(remainder, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if years:
        parts.append(f"{years}y")
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)



@main_bp.route('/')
def home():
    """Root route - show welcome panel"""
    title = "Welcome to MusicChain"
    return render_template('welcome_panel.html', title=title)

@main_bp.route('/welcome')
def welcome():
    """Welcome route - show welcome panel"""
    return render_template('welcome_panel.html')

@main_bp.route('/welcome-panel')
def welcome_panel():
    """Welcome panel route"""
    return render_template('welcome_panel.html')


@main_bp.route('/welcome_panel_clean_new')
@main_bp.route('/welcome_panel_clean_new/')
def welcome_panel_clean_new():
    """Clean welcome panel for mobile web + app embed."""
    title = "Welcome"
    return render_template('welcome_panel_clean_new.html', title=title)

@main_bp.route('/index_new', methods=['GET'])
def index_new():
    title = "MusicChain - Query Index"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status', 'guest')

    query = request.args.get('query', '').strip()
    table_type = request.args.get('table_type', '').strip()
    results = []

    if query:
        # Search users (prefixed with @)
        if query.startswith('@'):
            search_term = query[1:]
            user_results = User.query.filter(
                or_(
                    User.username.ilike(f"%{search_term}%"),
                    User.artistname.ilike(f"%{search_term}%")
                )
            ).limit(20).all()
            
            for user_obj in user_results:
                results.append({
                    'type': 'user',
                    'id': user_obj.id,
                    'username': user_obj.username,
                    'artistname': user_obj.artistname,
                    'genre': user_obj.genre,
                    'followers': user_obj.followers_count if hasattr(user_obj, 'followers_count') else 0
                })
        
        # Search tags (prefixed with #)
        elif query.startswith('#'):
            search_term = query[1:]
            # This would search tags - implement as needed
            pass
        
        # General search
        else:
            # Search users
            user_results = User.query.filter(
                or_(
                    User.username.ilike(f"%{query}%"),
                    User.artistname.ilike(f"%{query}%"),
                    User.genre.ilike(f"%{query}%")
                )
            ).limit(10).all()
            
            for user_obj in user_results:
                results.append({
                    'type': 'user',
                    'id': user_obj.id,
                    'username': user_obj.username,
                    'artistname': user_obj.artistname,
                    'genre': user_obj.genre,
                    'followers': user_obj.followers_count if hasattr(user_obj, 'followers_count') else 0
                })
            
            # Search tracks
            track_results = Track.query.filter(
                or_(
                    Track.title.ilike(f"%{query}%"),
                    Track.artistname.ilike(f"%{query}%"),
                    Track.genre.ilike(f"%{query}%")
                )
            ).limit(10).all()
            
            for track_obj in track_results:
                results.append({
                    'type': 'track',
                    'id': track_obj.id,
                    'title': track_obj.trackname if hasattr(track_obj, 'trackname') else track_obj.title,
                    'artist': track_obj.artistname,
                    'genre': track_obj.genre,
                    'play_count': track_obj.listenings or 0,
                    'duration': track_obj.playtime or 0
                })
    
    # Handle table switching
    if table_type and not query:
        table_urls = {
            'tracks': url_for('tracks'),
            'listenings': url_for('musicchain'),
            'users': url_for('creators'),
            'artists': url_for('creators'),
            'creators': url_for('creators'),
            'live_sessions': url_for('musicchain') + '#live',
            'ads': url_for('musicchain') + '#ads',
            'library': url_for('library'),
            'stream': url_for('stream'),
            'marketplace': url_for('marketplace'),
            'trading': url_for('trading_market')
        }
        
        target_url = table_urls.get(table_type, url_for('main.index_new'))
        if target_url:
            return redirect(target_url)
    
    return render_template('index_new.html', title=title, user=user, query=query, table_type=table_type, results=results)

@main_bp.route('/index')
def index():
    title = "MusicChain - Quick"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status', 'guest')

    search_query = request.args.get('search_query', '').strip()

    # Base query joining Track and User
    query = db.session.query(Track, User.username).join(User, Track.user_id == User.id)
    filter_by = request.args.get('filter_by', 'created_at')
    
    try:
        if filter_by == 'username':
            query = query.filter(User.username.ilike(f"%{search_query}%"))
        elif filter_by == 'artistname':
            query = query.filter(Track.artistname.ilike(f"%{search_query}%"))
        elif filter_by == 'genre':
            query = query.filter(Track.genre.ilike(f"%{search_query}%"))
        elif filter_by == 'created_at' and search_query:
            from datetime import datetime
            search_date = datetime.strptime(search_query, '%Y-%m-%d')
            query = query.filter(Track.uploaded_at >= search_date)
        elif filter_by == 'user_id' and search_query.isdigit():
            query = query.filter(Track.user_id == int(search_query))
        elif filter_by == 'both':
            query = query.filter(or_(
                User.username.ilike(f"%{search_query}%"),
                Track.artistname.ilike(f"%{search_query}%"),
                Track.genre.ilike(f"%{search_query}%"),
                Track.title.ilike(f"%{search_query}%")
            ))
    except ValueError as e:
        current_app.logger.error(f"Filtering error: {e}")

    # Fetch track data
    try:
        tracks_data = query.all()
    except Exception as e:
        current_app.logger.error(f"Error retrieving track data: {e}")
        tracks_data = []

    if not tracks_data:
        current_app.logger.warning("No tracks found.")

    # Process track data
    processed_tracks_data = [
        {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'username': username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
        }
        for track, username in tracks_data
    ]

    # Check for unread notifications
    has_unread_notifications = False
    if current_user.is_authenticated:
        # This would check for unread notifications
        pass

    featured_campaign = AdvertisingCampaign.query.order_by(AdvertisingCampaign.created_at.desc()).first()
    featured_campaign_id = featured_campaign.id if featured_campaign else None

    track = None
    if user:
        track, _ = get_user_settings_track(user)

    quick_hub = None
    try:
        from musicchain.presentation.quick_hub import safe_build_quick_hub

        quick_hub = safe_build_quick_hub(
            user=user,
            track=track,
            advertising_featured_campaign_id=featured_campaign_id,
        )
    except Exception as exc:
        current_app.logger.warning("Quick Hub unavailable: %s", exc)

    return render_template(
        'index.html',
        title=title,
        tracks_data=processed_tracks_data,
        user=user,
        user_status=user_status,
        track=track,
        search_query=search_query,
        filter_by="both",
        has_unread_notifications=has_unread_notifications,
        advertising_featured_campaign_id=featured_campaign_id,
        quick_hub=quick_hub,
    )

@main_bp.route("/frontpage/", endpoint='frontpage')
def frontpage():
    title = "MusicChain - Frontpage"
    user = current_user if current_user.is_authenticated else None
    return render_template('frontpage.html', title=title, user=user)


@main_bp.route("/musicchainfuel/", endpoint='musicchainfuel')
def musicchainfuel():
    title = "MusicChain - FUEL"
    user = current_user if current_user.is_authenticated else None
    
    # ---- Gather Stats (Optimized) ----
    from routes.helpers.stats_helpers import (
        get_optimized_user_stats, get_optimized_balance_stats, 
        get_optimized_interaction_stats, get_optimized_track_stats,
        get_active_users_count, calculate_mccc_generation_optimized
    )
    
    # Get all stats with optimized queries
    user_stats = get_optimized_user_stats()
    balance_stats = get_optimized_balance_stats()
    interaction_stats = get_optimized_interaction_stats()
    track_stats = get_optimized_track_stats()
    
    # Extract individual stats
    total_users = user_stats['total_users']
    iron_users = user_stats['iron_users']
    bronze_users = user_stats['bronze_users']
    silver_users = user_stats['silver_users']
    gold_users = user_stats['gold_users']
    platinum_users = user_stats['platinum_users']
    emerald_users = user_stats['emerald_users']
    diamond_users = user_stats['diamond_users']
    saphir_users = user_stats['saphir_users']
    pearl_users = user_stats['pearl_users']
    
    currently_logged_in_users = get_active_users_count(5)
    
    total_mccc_balance = balance_stats['total_mccc_balance']
    total_claimed_free_mccc = total_users * 3.1333
    activated_mccc_sum = balance_stats['activated_mccc_sum']
    total_mccc_done = total_mccc_balance + activated_mccc_sum
    total_itc_balance = balance_stats['total_itc_balance']
    
    total_pinteraction_balance = balance_stats['total_pinteraction_balance']
    total_tinteraction_balance = balance_stats['total_tinteraction_balance']
    total_available_interaction_balance = total_pinteraction_balance + total_tinteraction_balance
    
    total_pinteractions_done = interaction_stats['total_pinteractions_done']
    total_tinteractions_done = interaction_stats['total_tinteractions_done']
    total_interactions_done = total_pinteractions_done + total_tinteractions_done
    
    # Combined interaction sums
    total_pias = total_pinteraction_balance + total_pinteractions_done
    total_tias = total_tinteraction_balance + total_tinteractions_done
    total_interactions_sum = total_pias + total_tias
    
    # Fuel and Gas
    total_fuel_balance = balance_stats['total_fuel_balance']
    total_gas_balance = balance_stats['total_gas_balance']
    total_activated_fuels = balance_stats['total_activated_fuels']
    total_activated_gas = balance_stats['total_activated_gas']
    
    # Track stats
    total_tracks = track_stats['total_tracks']
    total_tracks_playtime = track_stats['total_tracks_playtime']
    total_tracks_listenings = track_stats['total_tracks_listenings']
    total_tracks_likes = track_stats['total_tracks_likes']
    total_tracks_boosts = track_stats['total_tracks_boosts']
    
    # Optimized McCC generation calculation
    total_mccc_generated = calculate_mccc_generation_optimized()

    return render_template(
        'musicchainfuel.html',
        title=title,
        iron_users=iron_users,
        bronze_users=bronze_users,
        silver_users=silver_users,
        gold_users=gold_users,
        platinum_users=platinum_users,
        emerald_users=emerald_users,
        diamond_users=diamond_users,
        saphir_users=saphir_users,
        pearl_users=pearl_users,
        total_users=total_users,
        currently_logged_in_users=currently_logged_in_users,
        total_mccc_balance=total_mccc_balance,
        total_claimed_free_mccc=total_claimed_free_mccc,
        total_mccc_done=total_mccc_done,
        activated_mccc_sum=activated_mccc_sum,
        total_itc_balance=total_itc_balance,
        total_pinteraction_balance=total_pinteraction_balance,
        total_tinteraction_balance=total_tinteraction_balance,
        total_available_interaction_balance=total_available_interaction_balance,
        total_pinteractions_done=total_pinteractions_done,
        total_tinteractions_done=total_tinteractions_done,
        total_interactions_done=total_interactions_done,
        total_pias=total_pias,
        total_tias=total_tias,
        total_interactions_sum=total_interactions_sum,
        total_fuel_balance=total_fuel_balance,
        total_gas_balance=total_gas_balance,
        total_activated_fuels=total_activated_fuels,
        total_activated_gas=total_activated_gas,
        total_mccc_generated=total_mccc_generated,
        total_tracks=total_tracks,
        total_tracks_playtime=total_tracks_playtime,
        total_tracks_listenings=total_tracks_listenings,
        total_tracks_likes=total_tracks_likes,
        total_tracks_boosts=total_tracks_boosts,
        user=user
    )


@main_bp.route("/musicchaingas/", endpoint='musicchaingas')
def musicchaingas():
    title = "MusicChain - GAS"
    user = current_user if current_user.is_authenticated else None
    return render_template('musicchaingas.html', title=title, user=user)


@main_bp.route("/musicchainitc/", endpoint='musicchainitc')
def musicchainitc():
    title = "MusicChain - ITC"
    user = current_user if current_user.is_authenticated else None
    return render_template('musicchainitc.html', title=title, user=user)


@main_bp.route("/iThree", endpoint="iThree")
@main_bp.route("/whitepaper", endpoint="whitepaper")
def iThree():
    """MusicChain whitepaper (public)."""
    return render_template("iThree.html", title="iThree")


@main_bp.route("/musicchainiThree", endpoint="musicchainiThree")
@login_required
def musicchainiThree():
    """MusicChain system balances — passive generation and burned resources."""
    user = current_user
    musicchain = MusicChain.query.order_by(MusicChain.id.asc()).first()

    if musicchain:
        balance = SafeBalance(
            mccc=float(musicchain.musicchain_balance_mccc or 0),
            fuel=float(musicchain.musicchain_balance_fuel or 0),
            gas=float(musicchain.musicchain_balance_gas or 0),
            itc=float(musicchain.musicchain_balance_itc or 0),
        )
        musicchain_balance_itc = balance.itc
        musicchain_balance_mccc = balance.mccc
        musicchain_balance_fuel = balance.fuel
        musicchain_balance_gas = balance.gas
    else:
        musicchain_balance_itc = 0
        musicchain_balance_mccc = 0
        musicchain_balance_fuel = 0
        musicchain_balance_gas = 0

    passive_sync_at = None
    treasury_replay_ok = None
    synced_balances = None
    passive_flow = {}
    try:
        from hybrid_bridge import (
            aggregate_musicchain_passive_totals,
            compute_musicchain_balance_extremes,
            sync_musicchain_treasury_balances,
        )

        synced_balances = sync_musicchain_treasury_balances(
            musicchain=musicchain,
            persist=True,
        )
        if synced_balances:
            musicchain_balance_itc = float(synced_balances.get("itc", musicchain_balance_itc) or 0)
            musicchain_balance_mccc = float(synced_balances.get("mccc", musicchain_balance_mccc) or 0)
            musicchain_balance_fuel = float(synced_balances.get("fuel", musicchain_balance_fuel) or 0)
            musicchain_balance_gas = float(synced_balances.get("gas", musicchain_balance_gas) or 0)
            treasury_replay_ok = synced_balances.get("replay_ok")
            try:
                from routes.helpers.helpers_complete import safe_commit
                safe_commit(db.session)
            except Exception:
                db.session.rollback()

        passive_totals = aggregate_musicchain_passive_totals()
        passive_generated = passive_totals["generated"]
        passive_burned = passive_totals["burned"]
        passive_net = passive_totals["net"]
        passive_flow = passive_totals.get("flow") or {}
        passive_burned_display = {
            "total": abs(float(passive_burned.get("total", 0) or 0)),
            "mccc": float(passive_burned.get("mccc", 0) or 0),
            "fuel": abs(float(passive_burned.get("fuel", 0) or 0)),
            "gas": abs(float(passive_burned.get("gas", 0) or 0)),
        }

        current_balances = {
            "itc": float(musicchain_balance_itc or 0),
            "mccc": float(musicchain_balance_mccc or 0),
            "fuel": float(musicchain_balance_fuel or 0),
            "gas": float(musicchain_balance_gas or 0),
        }
        highest_balance_ever, lowest_balance_ever = compute_musicchain_balance_extremes(
            current_balances
        )
        passive_sync_at = datetime.now(timezone.utc)
    except Exception:
        passive_generated = {
            "itc": (getattr(musicchain, "musicchain_generation_itc", 0) or 0) if musicchain else 0,
            "mccc": (getattr(musicchain, "musicchain_generation_mccc", 0) or 0) if musicchain else 0,
            "fuel": (getattr(musicchain, "musicchain_generation_fuel", 0) or 0) if musicchain else 0,
            "gas": (getattr(musicchain, "musicchain_generation_gas", 0) or 0) if musicchain else 0,
        }
        passive_burned = {
            "total": (getattr(musicchain, "burned_total", 0) or 0) if musicchain else 0,
            "mccc": (getattr(musicchain, "burned_mccc", 0) or 0) if musicchain else 0,
            "fuel": (getattr(musicchain, "burned_fuel", 0) or 0) if musicchain else 0,
            "gas": (getattr(musicchain, "burned_gas", 0) or 0) if musicchain else 0,
        }
        passive_burned_display = {
            "total": abs(float(passive_burned.get("total", 0) or 0)),
            "mccc": float(passive_burned.get("mccc", 0) or 0),
            "fuel": abs(float(passive_burned.get("fuel", 0) or 0)),
            "gas": abs(float(passive_burned.get("gas", 0) or 0)),
        }
        passive_net = {
            "mccc": passive_generated["mccc"] - passive_burned["mccc"],
            "fuel": passive_generated["fuel"] - passive_burned["fuel"],
            "gas": passive_generated["gas"] - passive_burned["gas"],
        }
        highest_balance_ever = None
        lowest_balance_ever = None
        passive_flow = {}

    system_totals = None
    community_rewards = None
    treasury_snapshot = {
        "itc": float(musicchain_balance_itc or 0),
        "mccc": float(musicchain_balance_mccc or 0),
        "fuel": float(musicchain_balance_fuel or 0),
        "gas": float(musicchain_balance_gas or 0),
    }
    try:
        from musicchain.network.community_reward_pipeline import (
            aggregate_community_reward_totals,
            aggregate_system_resource_totals,
        )

        system_totals = aggregate_system_resource_totals(db.session, treasury=treasury_snapshot)
        community_rewards = aggregate_community_reward_totals(db.session)
    except Exception:
        current_app.logger.exception("System/community totals failed")
        system_totals = {
            "circulation": {"itc": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0, "users": 0},
            "treasury": dict(treasury_snapshot),
            "total": dict(treasury_snapshot),
        }
        community_rewards = {
            "totals": {"itc": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0, "events": 0},
            "by_reason": {},
            "validated_nodes": 0,
            "rooted_nodes": 0,
            "subblock_chain": {
                "hidden": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0},
                "itc_subblocks": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "count": 0},
            },
        }

    i3ank = None
    try:
        from musicchain.core.i3ank_engine import load_i3ank_payload

        i3ank = load_i3ank_payload(db.session, history_limit=5)
    except Exception:
        current_app.logger.exception("I³ank embed payload failed")

    return render_template(
        "musicchainiThree.html",
        title="MusicChain - Total Resources",
        user=user,
        musicchain_balance_itc=musicchain_balance_itc,
        musicchain_balance_mccc=musicchain_balance_mccc,
        musicchain_balance_fuel=musicchain_balance_fuel,
        musicchain_balance_gas=musicchain_balance_gas,
        passive_generated=passive_generated,
        passive_burned=passive_burned_display,
        passive_net=passive_net,
        passive_flow=passive_flow,
        highest_balance_ever=highest_balance_ever,
        lowest_balance_ever=lowest_balance_ever,
        musicchain_notes=getattr(musicchain, "notes", "") if musicchain else "",
        musicchain_last_update=(
            passive_sync_at
            or (getattr(musicchain, "last_updated", None) if musicchain else None)
        ),
        treasury_replay_ok=treasury_replay_ok,
        system_totals=system_totals,
        community_rewards=community_rewards,
        i3ank=i3ank,
        is_admin=bool(getattr(user, "is_admin", False)),
    )


@main_bp.route("/api/musicchain/treasury-balances", methods=["GET"])
@login_required
def musicchain_treasury_balances_api():
    """Live MusicChain treasury balances (McCC/FUEL/GAS/ITC) with log replay sync."""
    from hybrid_bridge import sync_musicchain_treasury_balances, _quantize_treasury

    musicchain = MusicChain.query.order_by(MusicChain.id.asc()).first()
    synced = sync_musicchain_treasury_balances(musicchain=musicchain, persist=True)
    if synced and synced.get("changed"):
        try:
            from routes.helpers.helpers_complete import safe_commit
            safe_commit(db.session)
        except Exception:
            db.session.rollback()

    if not synced:
        return jsonify({"ok": False, "error": "treasury_unavailable"}), 503

    return jsonify({
        "ok": True,
        "itc": _quantize_treasury(synced.get("itc", 0)),
        "mccc": _quantize_treasury(synced.get("mccc", 0)),
        "fuel": _quantize_treasury(synced.get("fuel", 0)),
        "gas": _quantize_treasury(synced.get("gas", 0)),
        "replay_ok": bool(synced.get("replay_ok")),
        "changed": bool(synced.get("changed")),
        "synced_at": datetime.now(timezone.utc).isoformat(),
    })


@main_bp.route("/stream", methods=["GET"], endpoint="main_stream")
@main_bp.route("/stream/<int:track_id>", methods=["GET"], endpoint="main_stream_track")
@login_required
def stream(track_id=None):
    title = "MusicChain - Stream"
    user = current_user
    query = request.args.get("q", "").strip().lower()
    mode = request.args.get("mode", "track")  # 'track' or 'profile'
    track_data = None
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param
    
    # Use KAI search query if available, otherwise use original query
    if kai_search_query:
        query = kai_search_query.lower()

    if track_id:
        track = Track.query.get(track_id)
        if track:
            track_data = {
                'id': track.id,
                'genre': track.genre,
                'name': track.trackname,
            }

    # ✅ Always define these, even if mode != "profile"
    total_profile_rewards = {}
    profile_interactions = []
    interaction_type_counts = {}
    PINTERACTION_REWARDS = {}

    if mode == "profile":
        from routes.interactions.pia_economics import (
            PINTERACTION_REWARDS,
            compute_pinteraction_flows,
            get_pia_role_resources,
        )

        valid_interactions = set(PINTERACTION_REWARDS.keys()) | {'harmonie'}
        for reward_map in PINTERACTION_REWARDS.values():
            reward_map.setdefault("itc", 0)

        # Auto-generate costs from negative reward values
        PINTERACTION_COSTS = {
            interaction: {k: -v for k, v in values.items()}
            for interaction, values in PINTERACTION_REWARDS.items()
        }
        # Build the base query
        profile_interaction_query = PInteraction.query.filter(PInteraction.interaction_type.in_(valid_interactions))

        # Apply search filter
        if query:
            profile_interaction_query = profile_interaction_query.filter(
                or_(
                    User.username.ilike(f"%{query}%"),     # sender username
                    User.username.ilike(f"%{query}%")      # target username (joined aliasing handled below)
                )
            ).join(User, or_(
            PInteraction.user_id == User.id,
            PInteraction.target_user_id == User.id
        ))


        # Get data
        profile_interactions = profile_interaction_query.order_by(
            PInteraction.timestamp.desc()
        ).limit(1300).all()

        total_profile_rewards = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0'),}
        interaction_type_counts = {}
        profile_burned_totals = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}

        for p in profile_interactions:
            flows = compute_pinteraction_flows(p.interaction_type)
            display = flows["display_rewards"]
            total_profile_rewards['mccc'] = safe_decimal(total_profile_rewards['mccc']) + safe_decimal(display['mccc'])
            total_profile_rewards['fuel'] = safe_decimal(total_profile_rewards['fuel']) + safe_decimal(display['fuel'])
            total_profile_rewards['gas'] = safe_decimal(total_profile_rewards['gas']) + safe_decimal(display['gas'])
            total_profile_rewards['itc'] = safe_decimal(total_profile_rewards['itc']) + safe_decimal(display['itc'])
            profile_burned_totals['mccc'] += float(flows.get('burned_mccc', 0) or 0)
            profile_burned_totals['fuel'] += float(flows.get('burned_fuel', 0) or 0)
            profile_burned_totals['gas'] += float(flows.get('burned_gas', 0) or 0)

            # Count the interaction types
            interaction_type_counts[p.interaction_type] = interaction_type_counts.get(p.interaction_type, 0) + 1

        interactions_data = [{
            'type': p.interaction_type,
            'time': p.timestamp.strftime("%Y-%m-%d %H:%M:%S") if p.timestamp else None,
            'interactor_username': User.query.get(p.user_id).username if p.user_id else "Unknown",
            'owner_username': User.query.get(p.target_user_id).username if p.target_user_id else "Unknown",
            'sender_costs': get_pia_role_resources(
                p.interaction_type, "sender", from_user_id=p.user_id, to_user_id=p.target_user_id
            ),
            'receiver_rewards': get_pia_role_resources(
                p.interaction_type, "receiver", from_user_id=p.user_id, to_user_id=p.target_user_id
            ),
        } for p in profile_interactions]

        burned_resources = _stream_burned_resources(
            ("burned_PInteraction%",),
            profile_burned_totals,
            user_ids={p.user_id for p in profile_interactions}
            | {p.target_user_id for p in profile_interactions},
        )

        return render_template(
            "stream.html",
            track=None,
            user=user,
            title=title,
            total_profile_rewards=total_profile_rewards,
            profile_interactions=interactions_data,
            interaction_type_counts=interaction_type_counts,
            mode="profile",
            PINTERACTION_REWARDS=PINTERACTION_REWARDS,
            PINTERACTION_COSTS=PINTERACTION_COSTS,
            interactions_data=interactions_data,
            burned_resources=burned_resources,
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=format_signed(0, precision=2),
        )

    elif mode == "sia":
        sia_state = build_stream_sia_state(query)
        burned_resources = _stream_burned_resources(
            ("burned_%", "live_session%"),
            sia_state["chain_totals"],
            user_ids=sia_state.get("participant_user_ids"),
        )

        return render_template(
            "stream.html",
            interactions=[],
            track=track_data,
            user=user,
            title=title,
            mode="sia",
            sia_totals=sia_state["sia_totals"],
            sia_totals_formatted=sia_state["sia_totals_formatted"],
            sia_audience_totals=sia_state["sia_audience_totals"],
            sia_breakdown=sia_state["sia_breakdown"],
            sia_breakdown_formatted=sia_state["sia_breakdown_formatted"],
            sia_recent_interactions=sia_state["sia_recent_interactions"],
            sia_points_total=sia_state["sia_points_total"],
            sia_actions_catalog=build_stream_action_catalog(),
            sia_multiplier_breakdown=sia_state["sia_multiplier_breakdown"],
            burned_resources=burned_resources,
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=format_signed(0, precision=2),
        )

    elif mode == "ads":
        return render_template(
            "stream.html",
            **build_stream_ads_page_context(user, title=title, search_query=query),
        )

    # === Track Interactions Mode ===
    def fetch_interactions(base_query, interaction_type):
        rows = base_query.limit(1300).all()
        return build_interaction_data(rows, interaction_type)

    def filter_query(base_query):
        if query:
            base_query = base_query.filter(
                or_(
                    Track.artistname.ilike(f"%{query}%"),
                    Track.trackname.ilike(f"%{query}%")
                )
            )
        return base_query

    interactions_data = []

    # Likes
    likes_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        TrackLikenings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        TrackLikenings.action
    ).join(TrackLikenings, TrackLikenings.track_id == Track.id) \
     .join(User, User.id == TrackLikenings.user_id) \
     .order_by(TrackLikenings.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(likes_query), "like"))

    # Boosts
    boost_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        UserBoost.timestamp.label("interaction_timestamp"),
        UserBoost.boost_count.label("interaction_count"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        db.literal('boost').label("action")
    ).join(UserBoost, UserBoost.track_id == Track.id) \
     .join(User, User.id == UserBoost.user_id) \
     .order_by(UserBoost.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(boost_query), "boost"))

    # Follows
    follow_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        TrackFollower.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        TrackFollower.action
    ).join(TrackFollower, TrackFollower.track_id == Track.id) \
     .join(User, User.id == TrackFollower.follower_id) \
     .order_by(TrackFollower.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(follow_query), "follow"))

    # Downloads
    download_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        Downloadings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        Downloadings.action
    ).join(Downloadings, Downloadings.track_id == Track.id) \
     .join(User, User.id == Downloadings.user_id) \
     .order_by(Downloadings.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(download_query), "download"))

    # Comments
    comment_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        Commentings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        Commentings.action
    ).join(Commentings, Commentings.track_id == Track.id) \
     .join(User, User.id == Commentings.user_id) \
     .order_by(Commentings.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(comment_query), "comment"))

    # Final sorting
    interactions_data.sort(key=lambda x: x["interaction_timestamp"], reverse=True)

    # Cost metadata
    costs = {
        'like': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.0000466')],
            'fuel': [Decimal('-0.00850'), Decimal('0.00620'), Decimal('0.0012')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0012')]
        },
        'boost': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.000046')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0012')],
            'gas': [Decimal('-0.00380'), Decimal('0.00220'), Decimal('0.0012')]
        },
        'follow': {
            'mccc': [Decimal('-0.025'), Decimal('0.025'), Decimal('0.000466')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0012')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0012')]
        },
        'download': {
            'mccc': [Decimal('-0.231'), Decimal('0.231'), Decimal('0.076')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0166')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0166')]
        },
        'comment': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.000466')],
            'fuel': [Decimal('-0.00100'), Decimal('0.00370'), Decimal('0.0012')],
            'gas': [Decimal('-0.00130'), Decimal('-0.00030'), Decimal('0.0012')]
        }
    }

    def sum_costs(count, values):
        return {
            'listener': safe_decimal(count) * safe_decimal(values[0]),
            'creator': safe_decimal(count) * safe_decimal(values[1]),
            'musicchain': safe_decimal(count) * safe_decimal(values[2])
        }

    # Counts per interaction type
    like_count = UserLike.query.count()
    boost_count = UserBoost.query.count()
    follow_count = TrackFollower.query.count()
    download_count = Downloadings.query.count()
    comment_count = Commentings.query.count()

    roles = ['listener', 'creator', 'musicchain']
    tokens = ['mccc', 'fuel', 'gas']

    def make_summary():
        return {
            'count': Decimal('0'),
            'mccc': {role: Decimal('0') for role in roles},
            'fuel': {role: Decimal('0') for role in roles},
            'gas': {role: Decimal('0') for role in roles},
        }

    track_interaction_costs = {}
    track_interaction_costs_base = {}

    for record in interactions_data:
        interaction_type = record['type']

        if interaction_type not in track_interaction_costs:
            track_interaction_costs[interaction_type] = make_summary()
        if interaction_type not in track_interaction_costs_base:
            track_interaction_costs_base[interaction_type] = make_summary()

        summary = track_interaction_costs[interaction_type]
        base_summary = track_interaction_costs_base[interaction_type]

        try:
            summary_count = summary['count']
            summary['count'] = safe_decimal(summary_count) + Decimal('1')
        except (ValueError, TypeError, AttributeError, KeyError):
            summary['count'] = Decimal('1')
        
        try:
            base_summary_count = base_summary['count']
            base_summary['count'] = safe_decimal(base_summary_count) + Decimal('1')
        except (ValueError, TypeError, AttributeError, KeyError):
            base_summary['count'] = Decimal('1')

        chain_rewards_tier, chain_rewards_base = _chain_reward_keys(record)

        for token in tokens:
            try:
                listener_value = summary[token]['listener']
                if listener_value is None:
                    listener_current = Decimal('0')
                else:
                    listener_current = safe_decimal(listener_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                listener_current = Decimal('0')
            try:
                listener_reward_value = record['listener_rewards'][token]
                if listener_reward_value is None:
                    listener_reward = Decimal('0')
                else:
                    listener_reward = safe_decimal(listener_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                listener_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            summary[token]['listener'] = listener_current + listener_reward
            
            try:
                creator_value = summary[token]['creator']
                if creator_value is None:
                    creator_current = Decimal('0')
                else:
                    creator_current = safe_decimal(creator_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                creator_current = Decimal('0')
            try:
                creator_reward_value = record['creator_rewards'][token]
                if creator_reward_value is None:
                    creator_reward = Decimal('0')
                else:
                    creator_reward = safe_decimal(creator_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                creator_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            summary[token]['creator'] = creator_current + creator_reward
            
            try:
                chain_value = summary[token]['musicchain']
                if chain_value is None:
                    chain_current = Decimal('0')
                else:
                    chain_current = safe_decimal(chain_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                chain_current = Decimal('0')
            try:
                chain_reward_value = chain_rewards_tier[token]
                if chain_reward_value is None:
                    chain_reward = Decimal('0')
                else:
                    chain_reward = safe_decimal(chain_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                chain_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            summary[token]['musicchain'] = chain_current + chain_reward

            # Handle base_summary calculations with Decimal consistency
            try:
                base_listener_value = base_summary[token]['listener']
                if base_listener_value is None:
                    base_listener_current = Decimal('0')
                else:
                    base_listener_current = safe_decimal(base_listener_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_listener_current = Decimal('0')
            try:
                base_listener_reward_value = record.get('listener_rewards_base', record['listener_rewards'])[token]
                if base_listener_reward_value is None:
                    base_listener_reward = Decimal('0')
                else:
                    base_listener_reward = safe_decimal(base_listener_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_listener_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            base_summary[token]['listener'] = base_listener_current + base_listener_reward
            
            try:
                base_creator_value = base_summary[token]['creator']
                if base_creator_value is None:
                    base_creator_current = Decimal('0')
                else:
                    base_creator_current = safe_decimal(base_creator_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_creator_current = Decimal('0')
            try:
                base_creator_reward_value = record.get('creator_rewards_base', record['creator_rewards'])[token]
                if base_creator_reward_value is None:
                    base_creator_reward = Decimal('0')
                else:
                    base_creator_reward = safe_decimal(base_creator_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_creator_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            base_summary[token]['creator'] = base_creator_current + base_creator_reward
            
            try:
                base_musicchain_value = base_summary[token]['musicchain']
                if base_musicchain_value is None:
                    base_musicchain_current = Decimal('0')
                else:
                    base_musicchain_current = safe_decimal(base_musicchain_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_musicchain_current = Decimal('0')
            try:
                base_musicchain_reward_value = chain_rewards_base[token]
                if base_musicchain_reward_value is None:
                    base_musicchain_reward = Decimal('0')
                else:
                    base_musicchain_reward = safe_decimal(base_musicchain_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_musicchain_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            base_summary[token]['musicchain'] = base_musicchain_current + base_musicchain_reward

    track_interaction_costs_diff = {}
    for interaction_type, summary in track_interaction_costs.items():
        base_summary = track_interaction_costs_base.get(interaction_type)
        diff_summary = make_summary()
        diff_summary['count'] = summary['count']
        for token in tokens:
            for role in roles:
                try:
                    base_value = safe_decimal(base_summary[token][role]) if base_summary else Decimal('0')
                except (ValueError, TypeError):
                    base_value = Decimal('0')
                try:
                    current_value = safe_decimal(summary[token][role])
                except (ValueError, TypeError):
                    current_value = Decimal('0')
                diff_summary[token][role] = current_value - base_value
        track_interaction_costs_diff[interaction_type] = diff_summary

    def finalize_costs(costs_dict):
        for summary in costs_dict.values():
            formatted = {token: {} for token in tokens}
            for token in tokens:
                for role in roles:
                    try:
                        value_d = safe_decimal(summary[token][role])
                    except (ValueError, TypeError):
                        value_d = Decimal('0')
                    formatted[token][role] = format_signed(value_d, precision=10)
                    summary[token][role] = value_d  # Keep as Decimal to maintain type consistency
            summary['formatted'] = formatted

    finalize_costs(track_interaction_costs)
    finalize_costs(track_interaction_costs_base)
    finalize_costs(track_interaction_costs_diff)

    def accumulate_totals(costs_dict):
        totals = {token: {role: Decimal('0') for role in roles} for token in tokens}
        for summary in costs_dict.values():
            for token in tokens:
                for role in roles:
                    try:
                        summary_value = safe_decimal(summary[token][role])
                    except (ValueError, TypeError):
                        summary_value = Decimal('0')
                    try:
                        current_total = safe_decimal(totals[token][role])
                    except (ValueError, TypeError):
                        current_total = Decimal('0')
                    # Use Decimal for addition
                    totals[token][role] = current_total + summary_value
        return totals

    total_rewards = accumulate_totals(track_interaction_costs)
    total_rewards_base = accumulate_totals(track_interaction_costs_base)
    total_rewards_diff = accumulate_totals(track_interaction_costs_diff)

    burned_resources = _stream_burned_resources(
        ("burned_TInteraction%",),
        {token: float(total_rewards[token]["musicchain"]) for token in tokens},
    )
    _apply_treasury_burns_to_chain_totals(
        total_rewards,
        total_rewards_base,
        total_rewards_diff,
        burned_resources,
        tokens,
    )

    def format_totals(totals):
        formatted = {}
        for token in tokens:
            formatted[token] = {}
            for role in roles:
                try:
                    value = safe_decimal(totals[token][role])
                except (ValueError, TypeError):
                    value = Decimal('0')
                # Keep Decimal consistency by using format_signed with Decimal
                formatted[token][role] = format_signed(value, precision=10)
        return formatted

    total_rewards_formatted = format_totals(total_rewards)
    total_rewards_base_formatted = format_totals(total_rewards_base)
    total_rewards_diff_formatted = format_totals(total_rewards_diff)

    # === Global totals (for top summary) ===
    def safe_sum_decimal(values):
        """Safely sum Decimal values without type mixing"""
        total = Decimal('0')
        for v in values:
            total += safe_decimal(v)
        return total
    
    global_totals = {
        'mccc': round(float(safe_sum_decimal(total_rewards['mccc'].values())), 10),
        'fuel': round(float(safe_sum_decimal(total_rewards['fuel'].values())), 10),
        'gas':  round(float(safe_sum_decimal(total_rewards['gas'].values())), 10),
        'itc':  0.0,
    }
    global_totals_formatted = {
        key: format_signed(global_totals[key], precision=10)
        for key in ("mccc", "fuel", "gas")
    }

    return render_template(
        "stream.html",
        interactions=interactions_data,
        track=track_data,
        user=user,
        title=title,
        track_interaction_costs=track_interaction_costs,
        track_interaction_costs_base=track_interaction_costs_base,
        track_interaction_costs_diff=track_interaction_costs_diff,
        total_rewards=total_rewards,
        total_rewards_formatted=total_rewards_formatted,
        total_rewards_base=total_rewards_base,
        total_rewards_base_formatted=total_rewards_base_formatted,
        total_rewards_diff=total_rewards_diff,
        total_rewards_diff_formatted=total_rewards_diff_formatted,
        global_totals=global_totals,  #
        global_totals_formatted=global_totals_formatted,
        mode="track",
        burned_resources=burned_resources,
        ad_interactions=[],
        ads_totals_formatted={},
        ads_totals_base_formatted={},
        ads_totals_delta_formatted={},
        ads_burn_totals_formatted={},
        ads_count=0,
        ads_aia_points_total=0.0,
        ads_aia_points_total_formatted=format_signed(0, precision=2),
    )

@main_bp.route("/musicchain/", methods=["GET"])
@main_bp.route("/musicchain/<int:track_id>", methods=["GET"])
def musicchain(track_id=None):
    title = "Welcome On MusicChain"
    user = current_user if current_user.is_authenticated else None
    guest = None if user else "Guest User"
    user_status = session.get('user_status')

    # Initialize session_id to prevent UnboundLocalError
    session_id = None

    track = None
    if track_id:
        track = Track.query.filter_by(id=track_id).first()
        if not track or track.is_deleted:
            abort(404, description="Track not found or has been deleted")

    requested_view = request.args.get('view', 'tracks').strip().lower()
    valid_views = {"tracks", "live", "ads"}
    view = requested_view if requested_view in valid_views else "tracks"

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    
    # Debug logging for search
    if search_query:
        print(f"🔍 MusicChain search: query='{search_query}', filter_by='{filter_by}'")

    # ---------------------------
    # Fetch MusicChain balances
    # ---------------------------
    musicchain = None
    musicchain_user_data = None

    try:
        musicchain = db.session.query(MusicChain).first()
    except Exception as exc:
        current_app.logger.warning("MusicChain ORM query failed: %s", exc)
        musicchain = None

    if musicchain:
        balance = SafeBalance(
            mccc=float(musicchain.musicchain_balance_mccc) if musicchain.musicchain_balance_mccc is not None else 0.0,
            fuel=float(musicchain.musicchain_balance_fuel) if musicchain.musicchain_balance_fuel is not None else 0.0,
            gas=float(musicchain.musicchain_balance_gas) if musicchain.musicchain_balance_gas is not None else 0.0,
            itc=float(musicchain.musicchain_balance_itc) if musicchain.musicchain_balance_itc is not None else 0.0
        )
        musicchain_balance = balance.to_dict()
    else:
        row = None
        try:
            row = db.session.execute(text(
                "SELECT musicchain_balance_mccc, musicchain_balance_fuel, musicchain_balance_gas, musicchain_balance_itc FROM musicchain LIMIT 1"
            )).mappings().first()
        except Exception as exc:
            current_app.logger.warning("MusicChain raw balance query failed: %s", exc)
        if row:
            balance = SafeBalance(
                mccc=row.get('musicchain_balance_mccc'),
                fuel=row.get('musicchain_balance_fuel'),
                gas=row.get('musicchain_balance_gas'),
                itc=row.get('musicchain_balance_itc'),
            )
            musicchain_balance = balance.to_dict()
        else:
            musicchain_balance = {k: 0.0 for k in ['total_balance', 'mccc_balance', 'itc_balance', 'gas_balance', 'fuel_balance']}

    musicchain_account = ensure_musicchain_user()
    if musicchain and musicchain_account:
        updated = False
        for attr, key in [
            ("mccc_balance", "musicchain_balance_mccc"),
            ("itc_balance", "musicchain_balance_itc"),
            ("fuel_balance", "musicchain_balance_fuel"),
            ("gas_balance", "musicchain_balance_gas"),
        ]:
            source_value = getattr(musicchain, key, 0) or 0
            current_value = Decimal(str(getattr(musicchain_account, attr, 0) or 0))
            target_value = Decimal(str(source_value))
            if current_value != target_value:
                setattr(musicchain_account, attr, target_value)
                updated = True
        if updated:
            db.session.add(musicchain_account)
            safe_commit(db.session)

    # ---------------------------
    # Burned passive resources (tracks view overwrites from computed chain totals)
    # ---------------------------
    burned_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0, "total": 0.0}

    # Ensure burned resource dicts always exist (avoids UnboundLocalError)
    live_burned_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
    ads_burned_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
    
    # Initialize live view variables to prevent UnboundLocalError
    processed_watchtime_blocks = []
    live_watchtime_blocks = []
    live_sia_interactions = []

    tokens = ['mccc', 'fuel', 'gas', 'itc']
    tracks_data = []
    total_rewards_formatted = {token: {} for token in tokens}
    total_rewards_base_formatted = {token: {} for token in tokens}
    total_rewards_diff_formatted = {token: {} for token in tokens}

    live_interactions = []
    live_interaction_totals_formatted = {token: {} for token in tokens}
    live_interaction_totals_base_formatted = {token: {} for token in tokens}
    live_interaction_totals_diff_formatted = {token: {} for token in tokens}
    live_watch_totals_formatted = {token: {} for token in tokens}
    live_watch_totals_base_formatted = {token: {} for token in tokens}
    live_watch_totals_diff_formatted = {token: {} for token in tokens}
    live_points_total = 0.0
    live_watch_details = []
    live_watch_sessions = []
    live_watch_summary = {}

    ads_listenings = []
    ads_totals_formatted = {token: {} for token in tokens}
    ads_totals_base_formatted = {token: {} for token in tokens}
    ads_totals_diff_formatted = {token: {} for token in tokens}
    ads_seconds_total = 0.0
    ads_aia_points_total = 0.0

    if view == "tracks":
        try:
            # Per-track listening stats (events + unique listeners)
            track_listenings_subq = (
                db.session.query(
                    UserListening.track_id,
                    func.coalesce(func.sum(UserListening.listenings), 0).label('track_listenings_count'),
                    func.count(func.distinct(UserListening.user_id)).label('track_unique_listeners'),
                )
                .group_by(UserListening.track_id)
                .subquery()
            )

            base_query = (
                db.session.query(
                    UserListening.id.label('listening_id'),
                    Track.id.label('track_id'),
                    Track.trackname,
                    Track.genre,
                    track_listenings_subq.c.track_listenings_count.label('total_listenings'),
                    track_listenings_subq.c.track_unique_listeners.label('unique_listeners'),
                    Track.playtime.label('total_playtime'),
                    Track.artistname.label('artist_username'),
                    Track.user_id.label('artist_user_id'),
                    UserListening.listened_at,
                    UserListening.user_id,
                    User.username.label('listener_username'),
                    UserListening.user_given_listening_specific_track,
                    UserListening.user_given_playtime_specific_track,
                    UserListening.listenings.label('user_total_given_listenings'),
                    UserListening.playtime.label('user_total_given_playtime'),
                )
                .join(UserListening, UserListening.track_id == Track.id)
                .join(track_listenings_subq, track_listenings_subq.c.track_id == Track.id)
                .join(User, User.id == UserListening.user_id)
                .filter(
                    or_(
                        UserListening.user_given_listening_specific_track >= 1,
                        UserListening.listenings >= 1,
                        UserListening.playtime > 0,
                        UserListening.user_given_playtime_specific_track > 0,
                    )
                )
            )

            if search_query:
                if filter_by == 'username':
                    base_query = base_query.filter(User.username.ilike(f"%{search_query}%"))
                elif filter_by == 'genre':
                    base_query = base_query.filter(Track.genre.ilike(f"%{search_query}%"))
                elif filter_by == 'trackname':
                    base_query = base_query.filter(Track.trackname.ilike(f"%{search_query}%"))
                elif filter_by == 'user_id' and search_query.isdigit():
                    base_query = base_query.filter(Track.user_id == int(search_query))
                else:
                    # General search - match across username, artist, trackname, genre
                    search_term = f"%{search_query}%"
                    base_query = base_query.filter(
                        or_(
                            User.username.ilike(search_term),
                            Track.artistname.ilike(search_term),
                            Track.trackname.ilike(search_term),
                            Track.genre.ilike(search_term)
                        )
                    )

            recent_tracks = base_query.order_by(UserListening.listened_at.desc()).limit(1300).all()
        except Exception as e:
            if "doesn't exist" in str(e).lower():
                current_app.logger.warning(f"[MusicChain] user_listening table query failed (fresh database?): {e}")
                recent_tracks = []
            else:
                raise

        user_ids = {row.user_id for row in recent_tracks} | {row.artist_user_id for row in recent_tracks}
        users_dict = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()}

        page_track_ids = list({int(row.track_id) for row in recent_tracks})
        page_tracks = Track.query.filter(Track.id.in_(page_track_ids)).all() if page_track_ids else []
        page_track_stats = track_listening_stats_map(
            page_track_ids,
            {int(t.id): int(t.listenings or 0) for t in page_tracks},
        )

        total_listener_rewards = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_artist_rewards = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_chain_rewards = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_listener_base = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_artist_base = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_chain_base = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_listener_diff = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_artist_diff = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_chain_diff = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}

        for row in recent_tracks:
            listener_user = users_dict.get(row.user_id)
            artist_user = users_dict.get(row.artist_user_id)
            playtime = row.user_given_playtime_specific_track or row.user_total_given_playtime or 0.0
            if playtime <= 0:
                continue

            listened_at_formatted = (
                "-" if not row.listened_at else row.listened_at.strftime('%Y-%m-%d %H:%M:%S')
            )

            from routes.user.listening_stats import effective_listening_playtime

            is_own_play = bool(
                row.user_id == row.artist_user_id
                or (
                    row.listener_username
                    and row.artist_username
                    and row.listener_username.strip().lower() == row.artist_username.strip().lower()
                )
            )
            effective_playtime = effective_listening_playtime(playtime, own_track=is_own_play)

            rewards = calculate_resource_gain("SEC", effective_playtime, listener_user, artist_user)
            base_rewards = calculate_resource_gain("SEC", effective_playtime, IRON_TIER_STUB, IRON_TIER_STUB)
            if is_own_play:
                rewards['creator'] = {res: Decimal("0") for res in tokens}
                base_rewards['creator'] = {res: Decimal("0") for res in tokens}

            # ensure all expected resource keys exist before summing
            for role in ["listener", "creator", "chain"]:
                rewards.setdefault(role, {})
                base_rewards.setdefault(role, {})
                for res in tokens:
                    rewards[role].setdefault(res, 0.0)
                    base_rewards[role].setdefault(res, 0.0)

            tier_fmt = {}
            base_fmt = {}
            delta_fmt = {}
            creator_tier_fmt = {}
            creator_base_fmt = {}
            creator_delta_fmt = {}

            for res in tokens:
                l_tier = float(rewards['listener'][res])
                l_base = float(base_rewards['listener'][res])
                l_delta = l_tier - l_base
                c_tier = float(rewards['creator'][res])
                c_base = float(base_rewards['creator'][res])
                c_delta = c_tier - c_base
                ch_tier = float(rewards['chain'][res])
                ch_base = float(base_rewards['chain'][res])
                ch_delta = ch_tier - ch_base

                total_listener_rewards[res] += l_tier
                total_artist_rewards[res] += c_tier
                total_chain_rewards[res] += ch_tier
                total_listener_base[res] += l_base
                total_artist_base[res] += c_base
                total_chain_base[res] += ch_base
                total_listener_diff[res] += l_delta
                total_artist_diff[res] += c_delta
                total_chain_diff[res] += ch_delta

                tier_fmt[res] = f"{l_tier:+.10f}"
                base_fmt[res] = f"{l_base:+.10f}"
                delta_fmt[res] = f"{l_delta:+.10f}"
                creator_tier_fmt[res] = f"{c_tier:+.10f}"
                creator_base_fmt[res] = f"{c_base:+.10f}"
                creator_delta_fmt[res] = f"{c_delta:+.10f}"

            track_stats = page_track_stats.get(
                int(row.track_id),
                {
                    'total_listenings': int(row.total_listenings or 0),
                    'unique_listeners': int(row.unique_listeners or 0),
                },
            )

            tracks_data.append({
                'listening_id': row.listening_id,
                'track_id': row.track_id,
                'trackname': row.trackname,
                'genre': row.genre,
                'total_listenings': int(track_stats['total_listenings']),
                'unique_listeners': int(track_stats['unique_listeners']),
                'user_given_listenings': int(row.user_total_given_listenings or 0),
                'total_playtime': row.total_playtime,
                'artist_username': row.artist_username,
                'listener_username': row.listener_username,
                'listened_at': listened_at_formatted,
                'listened_at_ts': int(row.listened_at.timestamp()) if row.listened_at and hasattr(row.listened_at, 'timestamp') else 0,
                'listener_tier': resolve_tier(listener_user) if listener_user else 'Iron',
                'creator_tier': resolve_tier(artist_user) if artist_user else 'Iron',
                'user_given_playtime_specific_track': playtime,
                'user_total_given_playtime': row.user_total_given_playtime,
                'is_own_play': is_own_play,
                'rewards': {
                    'listener': {'tier_fmt': tier_fmt, 'base_fmt': base_fmt, 'delta_fmt': delta_fmt},
                    'creator': {'tier_fmt': creator_tier_fmt, 'base_fmt': creator_base_fmt, 'delta_fmt': creator_delta_fmt},
                },
            })

        total_rewards = {
            'listener': total_listener_rewards,
            'artist': total_artist_rewards,
            'musicchain': total_chain_rewards,
        }
        total_rewards_base_map = {
            'listener': total_listener_base,
            'artist': total_artist_base,
            'musicchain': total_chain_base,
        }
        total_rewards_diff_map = {
            'listener': total_listener_diff,
            'artist': total_artist_diff,
            'musicchain': total_chain_diff,
        }

        burned_resources = _stream_burned_resources(
            ("burned_listening_playtime_resource",),
            total_rewards["musicchain"],
        )
        apply_treasury_burns_to_listening_totals(
            total_rewards,
            burned_resources,
            tokens,
        )

        def fmt_signed(value):
            return format_signed(value, precision=10)

        roles = ['listener', 'artist', 'musicchain']

        for token in tokens:
            for role in roles:
                val = safe_decimal(total_rewards.get(role, {}).get(token, 0))
                total_rewards_formatted[token][role] = fmt_signed(val)
                if role == 'musicchain':
                    base_val = val
                    diff_val = Decimal('0')
                else:
                    base_val = safe_decimal(total_rewards_base_map.get(role, {}).get(token, 0))
                    diff_val = safe_decimal(total_rewards_diff_map.get(role, {}).get(token, 0))
                total_rewards_base_formatted[token][role] = fmt_signed(base_val)
                total_rewards_diff_formatted[token][role] = fmt_signed(diff_val)

    elif view == "live":
        watch_state = build_musicchain_live_watch_state(search_query, tuple(tokens))
        live_watch_details = watch_state["live_watch_details"]
        live_watch_sessions = watch_state["live_watch_sessions"]
        live_watch_summary = watch_state["live_watch_summary"]
        live_watch_totals_formatted = watch_state["live_watch_totals_formatted"]
        live_watch_totals_base_formatted = watch_state["live_watch_totals_base_formatted"]
        live_watch_totals_diff_formatted = watch_state["live_watch_totals_diff_formatted"]
        live_watch_totals = watch_state["live_watch_totals"]

        live_burned_resources = _stream_burned_resources(
            ("burned_%", "live_session_watchtime%"),
            live_watch_totals.get("chain", {}),
            user_ids=watch_state.get("watch_user_ids"),
        )

        sia_state = build_musicchain_live_sia_state(search_query, tuple(tokens))
        live_interactions = sia_state["live_interactions"]
        live_sia_interactions = sia_state["live_sia_interactions"]
        live_points_total = sia_state["live_points_total"]
        live_interaction_totals_formatted = sia_state["live_interaction_totals_formatted"]
        live_interaction_totals_base_formatted = sia_state["live_interaction_totals_base_formatted"]
        live_interaction_totals_diff_formatted = sia_state["live_interaction_totals_diff_formatted"]

    elif view == "ads":
        ads_state = build_musicchain_ads_state(search_query=search_query, tokens=tokens)
        ads_listenings = ads_state["ads_listenings"]
        ads_totals_formatted = ads_state["ads_totals_formatted"]
        ads_totals_base_formatted = ads_state["ads_totals_base_formatted"]
        ads_totals_diff_formatted = ads_state["ads_totals_diff_formatted"]
        ads_seconds_total = ads_state["ads_seconds_total"]
        ads_aia_points_total = ads_state["ads_aia_points_total"]
        ads_burned_resources = ads_state["ads_burned_resources"]

    return render_template(
        "musicchain.html",
        title=title,
        user=user,
        guest=guest,
        user_status=user_status,
        track=track,
        tracks_data=tracks_data,
        musicchain_balance=musicchain_balance,
        musicchain_account=musicchain_account,
        search_query=search_query,
        filter_by=filter_by,
        burned_resources=burned_resources,
        total_rewards_formatted=total_rewards_formatted,
        total_rewards_base_formatted=total_rewards_base_formatted,
        total_rewards_diff_formatted=total_rewards_diff_formatted,
        view=view,
        live_interactions=live_interactions,
        live_listenings=live_interactions,
        live_watch_totals_formatted=live_watch_totals_formatted,
        live_watch_totals_base_formatted=live_watch_totals_base_formatted,
        live_watch_totals_diff_formatted=live_watch_totals_diff_formatted,
        live_interaction_totals_formatted=live_interaction_totals_formatted,
        live_interaction_totals_base_formatted=live_interaction_totals_base_formatted,
        live_interaction_totals_diff_formatted=live_interaction_totals_diff_formatted,
        live_points_total=live_points_total,
        live_watch_details=live_watch_details,
        live_watch_sessions=live_watch_sessions,
        live_watch_summary=live_watch_summary,
        ads_listenings=ads_listenings,
        ads_totals_formatted=ads_totals_formatted,
        ads_totals_base_formatted=ads_totals_base_formatted,
        ads_totals_diff_formatted=ads_totals_diff_formatted,
        ads_seconds_total=ads_seconds_total,
        ads_aia_points_total=ads_aia_points_total,
        live_burned_resources=live_burned_resources,
        ads_burned_resources=ads_burned_resources,
        live_watchtime_blocks=processed_watchtime_blocks,
        live_sia_interactions=live_sia_interactions,
    )

def _attach_trust_tutorial(ctx: dict) -> dict:
    """Per-request Trust / Upload Eligibility snapshot (never cached with platform stats)."""
    ctx["trust_ledger"] = None
    try:
        from flask_login import current_user

        if not getattr(current_user, "is_authenticated", False):
            return ctx
        from musicchain.core.trust_block_engine import trust_ledger_summary

        ctx["trust_ledger"] = trust_ledger_summary(current_user)
    except Exception as exc:
        current_app.logger.debug("dashboard trust tutorial skipped: %s", exc)
    return ctx


@main_bp.route('/dashboard')
def dashboard():
    view_mode = (request.args.get("view") or request.args.get("tab") or "").strip().lower()
    if view_mode in ("live", "live-metricz", "live_metricz"):
        return dashboard_live()

    title = "Dashboard"
    try:
        ctx = _gather_dashboard_stats(title)
        return render_template("dashboard_new.html", **_attach_trust_tutorial(ctx))
    except Exception as exc:
        current_app.logger.exception("Dashboard render failed: %s", exc)
        fallback = _dashboard_default_context(title, light=False)
        fallback["dashboard_error"] = (
            "Some dashboard stats are temporarily unavailable — showing safe defaults."
        )
        return render_template("dashboard_new.html", **_attach_trust_tutorial(fallback))


@main_bp.route("/api/dashboard/network-terminal/html")
def dashboard_network_terminal_html_api():
    """Pre-rendered network terminal partial (cached server-side)."""
    network_terminal = resolve_network_terminal_payload(db.session)
    html = _render_network_terminal_panel(network_terminal)
    return Response(html, mimetype="text/html; charset=utf-8")


@main_bp.route("/api/dashboard/refresh", methods=["POST"])
def dashboard_refresh_cache():
    """Clear dashboard caches (admin/dev)."""
    from musicchain.core.dashboard_cache import clear_cached

    clear_cached()
    return jsonify({"status": "ok", "message": "Dashboard caches cleared"})


@main_bp.route("/api/dashboard/network-terminal")
def dashboard_network_terminal_api():
    """JSON triad ecology for dashboard polling."""
    return jsonify(resolve_network_terminal_payload(db.session))


@main_bp.route("/api/dashboard/presence")
def dashboard_presence_api():
    """Live online-user count for dashboard polling."""
    return jsonify(presence_snapshot(minutes=15))


@main_bp.route('/dashboard/live')
def dashboard_live():
    """Dedicated live metrics dashboard page with cached data"""
    title = "Live Metricz"

    try:
        cached_data = build_live_metrics_payload(
            MetricSnapshotSecond=MetricSnapshotSecond,
            TInteraction=TInteraction,
            UserListening=UserListening,
            PInteraction=PInteraction,
            get_global_blockchain_stats=get_global_blockchain_stats,
            get_blockchain_metrics_direct=get_blockchain_metrics_direct,
            get_global_model_stats=get_global_model_stats,
        )
        return render_template('dashboardlive.html', title=title, cached_data=cached_data)
    except Exception as e:
        current_app.logger.error(f"Error in dashboard_live: {str(e)}")
        return render_template(
            'dashboardlive.html',
            title=title,
            cached_data=empty_dashboard_cached_data(),
        )


@main_bp.route('/live_metrics_global', methods=['GET'])
def get_live_metrics_global():
    """JSON feed for live dashboard polling."""
    try:
        payload = build_live_metrics_payload(
            MetricSnapshotSecond=MetricSnapshotSecond,
            TInteraction=TInteraction,
            UserListening=UserListening,
            PInteraction=PInteraction,
            get_global_blockchain_stats=get_global_blockchain_stats,
            get_blockchain_metrics_direct=get_blockchain_metrics_direct,
            get_global_model_stats=get_global_model_stats,
        )
        return jsonify(payload)
    except Exception as e:
        current_app.logger.error(f"Error fetching global live metrics: {str(e)}")
        return jsonify({'error': 'Failed to fetch global metrics'}), 500

# Simple telemetry endpoints for dashboard
@main_bp.route('/api/creator/live/snapshot', methods=['GET'])
@cross_origin()
@login_required
def creator_live_snapshot():
    """Simple live telemetry snapshot for dashboard"""
    try:
        # Get real concurrent listeners data
        now = datetime.utcnow()
        one_minute_ago = now - timedelta(minutes=1)
        
        # Get active listening sessions in the last minute
        active_sessions = db.session.query(UserListening)\
            .filter(UserListening.timestamp >= one_minute_ago)\
            .distinct(UserListening.user_id)\
            .count()
        
        # Get tracks being currently listened to
        active_tracks = db.session.query(UserListening.track_id, Track.trackname, Track.artistname, func.count(UserListening.user_id).label('listeners'))\
            .join(Track, UserListening.track_id == Track.id)\
            .filter(UserListening.timestamp >= one_minute_ago)\
            .group_by(UserListening.track_id, Track.trackname, Track.artistname)\
            .all()
        
        tracks_data = {}
        for track_id, trackname, artistname, listeners in active_tracks:
            tracks_data[str(track_id)] = {
                'trackname': trackname,
                'artistname': artistname,
                'listeners': listeners
            }
        
        telemetry_data = {
            'total_concurrent_listeners': active_sessions,
            'tracks': tracks_data,
            'timestamp': now.isoformat()
        }
        
        return jsonify(telemetry_data)
    except Exception as e:
        current_app.logger.error(f"Error in telemetry snapshot: {str(e)}")
        return jsonify({'error': 'Failed to fetch telemetry data'}), 500

@main_bp.route('/api/creator/live/stream', methods=['GET'])
@cross_origin()
def creator_live_stream():
    """Simple SSE stream for dashboard - public endpoint"""
    def generate():
        try:
            while True:
                # Get real-time metrics instead of mock data
                data = {
                    'total_concurrent_listeners': get_active_listeners_count(),
                    'active_sessions': get_active_sessions_count(),
                    'active_tracks': get_active_tracks_count(),
                    'timestamp': datetime.utcnow().isoformat()
                }
                yield f"data: {json.dumps(data)}\n\n"
                time.sleep(5)  # Update every 5 seconds
        except GeneratorExit:
            pass
        except Exception as e:
            current_app.logger.error(f"Error in telemetry stream: {str(e)}")
    
    return Response(generate(), mimetype='text/event-stream')

@main_bp.route('/api/live/ping', methods=['POST'])
@cross_origin()
@login_required
def live_ping():
    """Simple ping endpoint for listeners"""
    try:
        data = request.get_json() or {}
        # Process ping data here
        return jsonify({'status': 'ok'})
    except Exception as e:
        current_app.logger.error(f"Error in live ping: {str(e)}")
        return jsonify({'error': 'Failed to process ping'}), 500


@main_bp.route('/search', methods=['GET'], strict_slashes=False)
def search():
    """MusicChain Universe Search Blueprint Delegation (No login barrier)."""
    from flask import current_app, request, render_template, session, make_response, jsonify
    from flask_login import current_user
    view_fn = current_app.view_functions.get('search')
    if view_fn and view_fn != search:
        return view_fn()
    from app import execute_universe_search
    query = (request.args.get('q') or '').strip()
    category = (request.args.get('category') or request.args.get('focus') or 'all').lower()
    sort_by = (request.args.get('sort') or 'relevance').lower()
    data = execute_universe_search(query, category, sort_by)
    if request.args.get('format') == 'json':
        resp = jsonify(data)
        resp.headers['Cache-Control'] = 'private, max-age=60'
        return resp
    title = "MusicChain - Search"
    user_status = session.get('user_status')
    user = current_user if getattr(current_user, 'is_authenticated', False) else None
    html_content = render_template(
        "search.html",
        title=title,
        query=query,
        category=category,
        active_focus=category,
        counts=data['counts'],
        elapsed_ms=data['elapsed_ms'],
        tracks=data['tracks'],
        users=data['users'],
        genres=data['genres'],
        pages=data['pages'],
        portals=data['portals'],
        blockchain=data['blockchain'],
        economics=data['economics'],
        ads=data['ads'],
        live_sessions=data['live_sessions'],
        trades=data['trades'],
        playlists=data['playlists'],
        faq=data['faq'],
        tracks_total=data['tracks_total'],
        users_total=data['users_total'],
        ads_total=data['ads_total'],
        live_sessions_total=data['live_sessions_total'],
        trades_total=data['trades_total'],
        playlists_total=data['playlists_total'],
        users_displayed=len(data['users']),
        user=user,
        user_status=user_status,
        sort_by=sort_by,
    )
    resp = make_response(html_content)
    resp.headers['Cache-Control'] = 'private, no-cache, must-revalidate'
    return resp

def _legacy_search_unused():
    from flask import session, request
    query = request.args.get('q', '').strip()
    normalized_query = query.lower()
    query_tokens = [token for token in normalized_query.split() if token]
    title = "MusicChain - Search"
    user_status = session.get('user_status')
    focus = (request.args.get('focus', '') or '').lower()
    user_alias_terms = {"user", "users", "artist", "artists", "people"}
    is_user_alias = normalized_query in user_alias_terms
    if is_user_alias and focus != "users":
        focus = "users"

    tracks, users, ads, portals, pages, live_sessions, trades = [], [], [], [], [], [], []
    tracks_total = 0
    users_total = 0
    ads_total = 0
    live_sessions_total = 0
    trades_total = 0
    users_displayed = 0
    show_users_more = False
    showing_all_users = focus == 'users'

    if normalized_query:
        try:
            active_user_filter = or_(User.is_deleted == False, User.is_deleted.is_(None))

            # === TRACKS ===
            tracks_query_base = (
                db.session.query(Track, User.username)
                .join(User, Track.user_id == User.id)
                .filter(active_user_filter)
            )

            if query_tokens:
                token_filters = []
                for token in query_tokens:
                    like_token = f"%{token}%"
                    token_filters.append(
                        db.or_(
                            Track.title.ilike(like_token),
                            Track.artistname.ilike(like_token),
                            Track.genre.ilike(like_token),
                            User.username.ilike(like_token)
                        )
                    )
                tracks_query_base = tracks_query_base.filter(db.and_(*token_filters))
            else:
                like_query = f"%{query}%"
                tracks_query_base = tracks_query_base.filter(
                    db.or_(
                        Track.title.ilike(like_query),
                        Track.artistname.ilike(like_query),
                        Track.genre.ilike(like_query),
                        User.username.ilike(like_query)
                    )
                )

            tracks_total = tracks_query_base.count()
            tracks_query = tracks_query_base.order_by(Track.uploaded_at.desc()).limit(30).all()
            for track, username in tracks_query:
                tracks.append({
                    'id': track.id,
                    'title': track.title,
                    'artistname': track.artistname,
                    'username': username,
                    'genre': track.genre,
                    'uploaded_at': track.uploaded_at,
                    'track_image_filename': track.track_image_filename,
                    'listenings': track.listenings or 0,
                    'like_count': track.like_count,
                    'boost_count': track.boost_count,
                    'downloads_count': track.downloads_count,
                })

            # === USERS ===
            users_query_base = db.session.query(User).filter(active_user_filter)
            if not is_user_alias:
                if query_tokens:
                    token_filters = []
                    for token in query_tokens:
                        like_token = f"%{token}%"
                        token_filters.append(
                            db.or_(
                                User.username.ilike(like_token),
                                User.biography.ilike(like_token),
                                func.coalesce(User.name, "").ilike(like_token)
                            )
                        )
                    users_query_base = users_query_base.filter(db.and_(*token_filters))
                else:
                    like_query = f"%{query}%"
                    users_query_base = users_query_base.filter(
                        db.or_(
                            User.username.ilike(like_query),
                            User.biography.ilike(like_query),
                            func.coalesce(User.name, "").ilike(like_query)
                        )
                    )

            users_total = users_query_base.count()
            if is_user_alias:
                users_rows = (
                    users_query_base
                    .order_by(func.lower(User.username))
                    .all()
                )
                showing_all_users = True
            else:
                user_limit = 200 if focus == 'users' else 25
                users_rows = (
                    users_query_base
                    .order_by(func.lower(User.username))
                    .limit(user_limit)
                    .all()
                )
            for user in users_rows:
                users.append({
                    'id': user.id,
                    'username': user.username,
                    'bio': user.biography,
                    'profile_pic': user.profile_picture_path,
                    'mccc_balance': user.mccc_balance or 0,
                    'fuel_balance': user.fuel_balance or 0,
                    'gas_balance': user.gas_balance or 0,
                })
            users_displayed = len(users)
            show_users_more = (focus != 'users' and users_total > users_displayed)

            # === ADS ===
            try:
                ads_query_base = (
                    db.session.query(AdvertisingCampaign)
                    .outerjoin(Advertiser, AdvertisingCampaign.advertiser_id == Advertiser.id)
                )
                if query_tokens:
                    token_filters = []
                    for token in query_tokens:
                        like_token = f"%{token}%"
                        token_filters.append(
                            db.or_(
                                AdvertisingCampaign.title.ilike(like_token),
                                AdvertisingCampaign.description.ilike(like_token),
                                func.coalesce(Advertiser.brand_name, "").ilike(like_token)
                            )
                        )
                    ads_query_base = ads_query_base.filter(db.and_(*token_filters))
                else:
                    like_query = f"%{query}%"
                    ads_query_base = ads_query_base.filter(
                        db.or_(
                            AdvertisingCampaign.title.ilike(like_query),
                            AdvertisingCampaign.description.ilike(like_query),
                            func.coalesce(Advertiser.brand_name, "").ilike(like_query)
                        )
                    )

                ads_total = ads_query_base.count()
                ads_query = ads_query_base.limit(25).all()
                for ad in ads_query:
                    advertiser = Advertiser.query.get(ad.advertiser_id) if ad.advertiser_id else None
                    ads.append({
                        'id': ad.id,
                        'title': ad.title,
                        'advertiser': advertiser.brand_name if advertiser else "Unknown",
                        'image_url': ad.poster_image_url,
                        'total_views': ad.total_views or 0,
                        'reward_mccc': ad.reward_mccc or 0,
                        'created_at': (ad.created_at.strftime("%Y-%m-%d") if ad.created_at else None),
                    })
            except Exception as e:
                current_app.logger.warning(f"Skip ads search: {e}")

            # === LIVE SESSIONS ===
            try:
                from blockchain_models import LiveSession
                live_sessions_query_base = (
                    db.session.query(LiveSession, User.username)
                    .join(User, LiveSession.host_id == User.id)
                    .filter(active_user_filter)
                )
                if query_tokens:
                    token_filters = []
                    for token in query_tokens:
                        like_token = f"%{token}%"
                        token_filters.append(
                            db.or_(
                                LiveSession.title.ilike(like_token),
                                User.username.ilike(like_token)
                            )
                        )
                    live_sessions_query_base = live_sessions_query_base.filter(db.and_(*token_filters))
                else:
                    like_query = f"%{query}%"
                    live_sessions_query_base = live_sessions_query_base.filter(
                        db.or_(
                            LiveSession.title.ilike(like_query),
                            User.username.ilike(like_query)
                        )
                    )

                live_sessions_total = live_sessions_query_base.count()
                live_sessions_query = live_sessions_query_base.order_by(LiveSession.start_time.desc()).limit(25).all()
                for session, username in live_sessions_query:
                    live_sessions.append({
                        'id': session.id,
                        'title': session.title or f"Live Session #{session.id}",
                        'host_username': username,
                        'is_active': session.is_active,
                        'start_time': session.start_time,
                        'viewers_count': session.viewers_count or 0,
                    })
            except Exception as e:
                current_app.logger.warning(f"Skip live sessions search: {e}")

            # === TRADES ===
            try:
                from blockchain_models import Trade
                User2 = User.alias()
                trades_query_base = (
                    db.session.query(Trade, User.username.label('from_username'), User2.username.label('to_username'))
                    .join(User, Trade.from_user_id == User.id)
                    .join(User2, Trade.to_user_id == User2.id)
                )
                if query_tokens:
                    token_filters = []
                    for token in query_tokens:
                        like_token = f"%{token}%"
                        token_filters.append(
                            db.or_(
                                Trade.description.ilike(like_token),
                                User.username.ilike(like_token),
                                User2.username.ilike(like_token)
                            )
                        )
                    trades_query_base = trades_query_base.filter(db.and_(*token_filters))
                else:
                    like_query = f"%{query}%"
                    trades_query_base = trades_query_base.filter(
                        db.or_(
                            Trade.description.ilike(like_query),
                            User.username.ilike(like_query),
                            User2.username.ilike(like_query)
                        )
                    )

                trades_total = trades_query_base.count()
                trades_query = trades_query_base.order_by(Trade.created_at.desc()).limit(25).all()
                for trade, from_username, to_username in trades_query:
                    trades.append({
                        'id': trade.id,
                        'from_user': from_username,
                        'to_user': to_username,
                        'description': trade.description,
                        'amount': trade.amount,
                        'created_at': trade.created_at,
                    })
            except Exception as e:
                current_app.logger.warning(f"Skip trades search: {e}")

            # === PAGES / QUICK LINKS ===
            seen_endpoints = set()
            for entry in SEARCH_PAGE_INDEX:
                haystack = " ".join(
                    entry.get("keywords", [])
                    + [entry.get("label", ""), entry.get("description", "")]
                ).lower()
                haystack_words = [w for w in re.split(r'[^a-z0-9]+', haystack) if w]

                def matches_token(token: str) -> bool:
                    token = token.lower()
                    if not token:
                        return False
                    if token in haystack:
                        return True
                    for word in haystack_words:
                        if not word:
                            continue
                        if token in word or word.startswith(token) or word.endswith(token):
                            return True
                        if len(token) >= 2 and SequenceMatcher(None, token, word).ratio() >= 0.7:
                            return True
                    return False

                if query_tokens:
                    if not any(matches_token(token) for token in query_tokens):
                        continue
                else:
                    if not matches_token(normalized_query):
                        continue
                try:
                    from application.legacy_routing import legacy_url_for

                    link = legacy_url_for(
                        entry["endpoint"],
                        **entry.get("endpoint_kwargs", {}),
                    )
                except Exception:
                    continue
                endpoint_key = (entry["endpoint"], tuple(sorted(entry.get("endpoint_kwargs", {}).items())))
                if endpoint_key in seen_endpoints:
                    continue
                seen_endpoints.add(endpoint_key)
                pages.append({
                    'label': entry["label"],
                    'link': link,
                    'description': entry.get("description"),
                })

            portals = pages[:6]

        except Exception as e:
            current_app.logger.error(f"Search error: {e}")

    return render_template(
        "search.html",
        title=title,
        query=query,
        tracks=tracks,
        users=users,
        ads=ads,
        pages=pages,
        portals=portals,
        live_sessions=live_sessions,
        trades=trades,
        user_status=user_status,
        tracks_total=tracks_total,
        users_total=users_total,
        ads_total=ads_total,
        live_sessions_total=live_sessions_total,
        trades_total=trades_total,
        users_displayed=users_displayed,
        show_users_more=show_users_more,
        showing_all_users=showing_all_users,
        active_focus=focus,
    )

@main_bp.route('/discord')
def discord():
    title = "MusicChain - Discord"

    return render_template('discord.html', title=title)

@main_bp.route('/personalized')
@login_required
def personalized():
    """Personalized hub — stalk/follow/favorites and gift center links."""
    recent_gifts = []
    gift_bp_flag = None
    try:
        from gift_system import gift_bp as _gift_bp, get_gift_models
        gift_bp_flag = _gift_bp
        Gift, _GiftRedemptionOption = get_gift_models()
        recent_gifts = (
            Gift.query.filter_by(recipient_id=current_user.id)
            .order_by(Gift.created_at.desc())
            .limit(13)
            .all()
        )
    except Exception:
        recent_gifts = []

    stalk_bp_flag = None
    try:
        from blueprint_files.stalk_bp import stalk_bp as _stalk_bp
        stalk_bp_flag = _stalk_bp
    except ImportError:
        stalk_bp_flag = None

    inspire_promote_bp = None
    try:
        from blueprint_files.inspire_promote_bp import inspire_promote_bp
    except ImportError:
        inspire_promote_bp = None

    return render_template(
        "personalized.html",
        recent_gifts=recent_gifts,
        gift_bp=gift_bp_flag,
        stalk_bp=stalk_bp_flag,
        inspire_promote_bp=inspire_promote_bp,
    )

@main_bp.route('/in-depth-score-board', endpoint='in_depth_score_board')
@login_required
def in_depth_score_board():
    """In-depth scoreboard page with 31-day history and live today totals."""
    import os

    from routes.scoreboard.daily_aggregation import (
        aggregate_daily_data,
        accumulate_scoreboard_window,
        attach_today_effectificienty,
        ensure_scoreboard_history_window,
        fill_missing_days,
        finalize_scoreboard_progression,
        get_today_bounds,
        persist_scoreboard_effectificienty,
        scoreboard_history_row_to_dict,
    )
    from blockchain_models import ScoreBoardHistory
    from datetime_utils import today_berlin

    ensure_scoreboard_history_window()

    progression = []
    progression_file = "data/progression_31days.json"
    if os.path.exists(progression_file):
        try:
            with open(progression_file) as f:
                loaded = json.load(f)
                if isinstance(loaded, list) and loaded:
                    progression = loaded
        except Exception as exc:
            current_app.logger.warning("Failed loading %s: %s", progression_file, exc)

    start_block_id = request.args.get('start_block_id', type=int)
    end_block_id = request.args.get('end_block_id', type=int)
    if start_block_id and end_block_id:
        try:
            from blockchain_scoreboard_complete import get_blockchain_scoreboard_data
            today_data = get_blockchain_scoreboard_data(
                start_block_id=start_block_id,
                end_block_id=end_block_id,
            )
        except Exception as exc:
            current_app.logger.exception("Block-range scoreboard failed: %s", exc)
            start, end = get_today_bounds()
            today_data = aggregate_daily_data(start, end)
    else:
        start, end = get_today_bounds()
        today_data = aggregate_daily_data(start, end)
        try:
            from app import aggregate_daily_data as monolith_aggregate_daily_data
            monolith_today = monolith_aggregate_daily_data(start, end, silent=True)
            for key, value in monolith_today.items():
                if value not in (None, 0, 0.0, [], {}):
                    today_data[key] = value
        except Exception as exc:
            current_app.logger.warning("Monolith scoreboard overlay skipped: %s", exc)

    today_data.update({"chain_gain": 0.0, "listener_gain": 0.0, "creator_gain": 0.0})

    if not progression:
        history = (
            ScoreBoardHistory.query.order_by(ScoreBoardHistory.date.desc())
            .limit(31)
            .all()
        )
        progression = [scoreboard_history_row_to_dict(h) for h in reversed(history)]
        progression = fill_missing_days(progression, days=31)

    progression = finalize_scoreboard_progression(progression, today_data, days=31)
    today_data = attach_today_effectificienty(today_data, progression)
    if progression:
        progression[-1].update({
            "effectificienty": today_data.get("effectificienty"),
            "effectificienty_delta": today_data.get("effectificienty_delta"),
            "effectificienty_delta_pct": today_data.get("effectificienty_delta_pct"),
        })
    try:
        persist_scoreboard_effectificienty(today_berlin(), today_data)
    except Exception as exc:
        current_app.logger.warning("Today effectificienty persist skipped: %s", exc)
    window_totals = accumulate_scoreboard_window(progression)

    return render_template(
        'in_depth_score_board.html',
        title="MusicChain - In-Depth Scoreboard",
        today_data=today_data,
        progression_json=progression,
        window_totals=window_totals,
        scoreboard=today_data,
    )

