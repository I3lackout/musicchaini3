"""Advertising profile helpers (from monolith app.py)."""

from __future__ import annotations

import json
import logging
import random
import hashlib
from datetime import datetime
from decimal import Decimal
from urllib.parse import parse_qs, quote, urlencode, urlparse, urlunparse
from uuid import uuid4

from flask import current_app
from sqlalchemy.sql import func

from blockchain_models import (
    Advertiser,
    AIAExchange,
    BlockModel as _BlockModel,
    MusicChain,
    TransactionModel,
)
from extensions import db
from routes.helpers.helpers_complete import safe_commit
from datetime_utils import utc_now_naive
from routes.constants.constants import (
    AIA_PER_EXCHANGE,
    AIA_SECONDS,
    ADVERTISER_EXTRA_BURN_RATIO,
    CHAIN_BURN_RATIO,
    FUEL_PER_SEC,
    GAS_PER_SEC,
    IRON_TIER_STUB,
    MCCC_PER_SEC,
)
from crypto_bp import determine_reward_mode_from_values, normalize_reward_mode
from routes.constants.constants import AD_REWARD_MODES
from routes.helpers.helpers_complete import format_resource, format_signed
from routes.tier.tier_functions import apply_mult, split_mults

logger = logging.getLogger(__name__)


def get_advertiser_for_user(user):
    if not user:
        return None
    return Advertiser.query.filter_by(user_id=user.id).first()


def ensure_advertiser(user, brand_name=None):
    advertiser = get_advertiser_for_user(user)
    if advertiser:
        return advertiser
    advertiser = Advertiser(
        user_id=user.id,
        brand_name=brand_name or (user.username or f"Brand-{user.id}"),
        contact_email=getattr(user, "email", None),
    )
    from extensions import db

    db.session.add(advertiser)
    return advertiser


def award_creator_aia_for_ad_view(advertiser, aia_points: float):
    """
    Credit Creator AIA to the campaign owner when a viewer earns AIA from their ad.
    Mirrors monolith record_ad_view behaviour (same points as the viewer).
    """
    from blockchain_models import User

    if not advertiser or not advertiser.user_id:
        return None
    points = float(aia_points or 0.0)
    if points <= 0:
        return None
    creator_user = User.query.get(advertiser.user_id)
    if not creator_user:
        return None
    creator_user.ad_creator_interaction_points = (
        float(creator_user.ad_creator_interaction_points or 0.0) + points
    )
    db.session.add(creator_user)
    logger.info(
        "Awarded %.4f Creator AIA to user %s (advertiser %s)",
        points,
        creator_user.id,
        advertiser.id,
    )
    return creator_user


def resolve_or_create_advertiser(user, auto_create=False, brand_name=None):
    """Return advertiser for user; optionally bootstrap a minimal profile."""
    if not user:
        return None, False

    from extensions import db

    advertiser = get_advertiser_for_user(user)
    if advertiser or not auto_create:
        return advertiser, False

    fallback_brand = (
        brand_name
        or getattr(user, "brand_name", None)
        or getattr(user, "username", None)
    )
    user_id = getattr(user, "id", None)
    if not fallback_brand:
        fallback_brand = f"Brand-{user_id or uuid4()}"

    advertiser = ensure_advertiser(user, brand_name=fallback_brand)

    if not advertiser.contact_email:
        advertiser.contact_email = getattr(user, "email", None)
    if not advertiser.website:
        advertiser.website = getattr(user, "website", None)

    db.session.add(advertiser)
    return advertiser, True


def _aia_role_key(role: str) -> str:
    return "listener" if (role or "").lower() == "viewer" else "creator"


def _apply_aia_tiers(user, base_totals):
    tier_mults = split_mults(user)
    iron_mults = split_mults(IRON_TIER_STUB)

    def transform(value, token, mults):
        if token == "mccc":
            return float(value * mults["mccc_gain"])
        if token == "fuel":
            return float(apply_mult(value, mults["fuel_gain"], mults["fuel_cost"]))
        return float(apply_mult(value, mults["gas_gain"], mults["gas_cost"]))

    tiered = {token: transform(value, token, tier_mults) for token, value in base_totals.items()}
    iron = {token: transform(value, token, iron_mults) for token, value in base_totals.items()}
    delta = {token: tiered[token] - iron[token] for token in base_totals}
    return tiered, iron, delta


def compute_aia_exchange_breakdown(user, role, total_seconds, *, weights=None, burn_ratio=None):
    tokens = ("mccc", "fuel", "gas")
    role_key = _aia_role_key(role)
    weights = weights or {}

    base_totals = {
        "mccc": float(MCCC_PER_SEC[role_key]) * total_seconds,
        "fuel": float(FUEL_PER_SEC[role_key]) * total_seconds,
        "gas": float(GAS_PER_SEC[role_key]) * total_seconds,
    }

    for token in tokens:
        base_totals[token] *= weights.get(token, 1.0)

    tiered_preburn, iron_preburn, delta_preburn = _apply_aia_tiers(user, base_totals)

    effective_burn = float(CHAIN_BURN_RATIO if burn_ratio is None else burn_ratio)

    burn_actual = {token: abs(tiered_preburn[token]) * effective_burn for token in tokens}
    burn_base = {token: abs(iron_preburn[token]) * effective_burn for token in tokens}
    burn_delta = {token: burn_actual[token] - burn_base[token] for token in tokens}

    if (role or "").lower() == "viewer":
        net_actual = {token: tiered_preburn[token] - burn_actual[token] for token in tokens}
        net_base = {token: iron_preburn[token] - burn_base[token] for token in tokens}
        net_delta = {token: delta_preburn[token] - burn_delta[token] for token in tokens}
    else:
        net_actual = tiered_preburn.copy()
        net_base = iron_preburn.copy()
        net_delta = delta_preburn.copy()

    return {
        "base_preburn": iron_preburn,
        "actual_preburn": tiered_preburn,
        "delta_preburn": delta_preburn,
        "net": net_actual,
        "net_base": net_base,
        "net_delta": net_delta,
        "burn_actual": burn_actual,
        "burn_base": burn_base,
        "burn_delta": burn_delta,
        "burn_ratio": effective_burn,
    }


def build_aia_exchange_preview(user, role, exchange_count):
    if exchange_count <= 0:
        return None
    total_seconds_preview = exchange_count * AIA_SECONDS
    breakdown = compute_aia_exchange_breakdown(user, role, total_seconds_preview)
    net = {k: round(v, 12) for k, v in breakdown["net"].items()}
    base = {k: round(v, 12) for k, v in breakdown["net_base"].items()}
    delta = {k: round(v, 12) for k, v in breakdown["net_delta"].items()}
    return {
        "count": exchange_count,
        "used_aia": exchange_count * AIA_PER_EXCHANGE,
        "net": net,
        "base": base,
        "delta": delta,
        "formatted": {
            "net": {k: format_signed(v, precision=10) for k, v in net.items()},
            "base": {k: format_signed(v, precision=10) for k, v in base.items()},
            "delta": {k: format_signed(v, precision=10) for k, v in delta.items()},
        },
    }


def _is_public_http_target(url: str) -> bool:
    """Reject loopback, RFC1918, link-local, multicast, or reserved hosts (SSRF defense)."""
    import ipaddress
    import socket

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        return False

    try:
        ip = ipaddress.ip_address(host)
        return ip.is_global and not (
            ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved
        )
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except OSError:
        return False
    if not infos:
        return False
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            return False
        if not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            return False
    return True


def resolve_media_redirect_url(url: str) -> str:
    """Follow HTTP redirects for direct audio/video URLs so <audio>/<video> can play them."""
    raw = (url or "").strip()
    if not raw or raw.startswith("/") or raw.startswith("data:"):
        return raw
    if not _is_public_http_target(raw):
        return raw
    try:
        import requests

        current_url = raw
        for _ in range(5):
            response = requests.get(
                current_url,
                allow_redirects=False,
                timeout=8,
                stream=True,
                headers={"User-Agent": "MusicChain-AdPlayer/1.0"},
            )
            status_code = response.status_code
            location = response.headers.get("Location")
            response.close()
            if status_code in (301, 302, 303, 307, 308) and location:
                from urllib.parse import urljoin

                next_url = urljoin(current_url, location).strip()
                if not _is_public_http_target(next_url):
                    return raw
                current_url = next_url
                continue
            return current_url or raw
        return current_url or raw
    except Exception as exc:
        logger.debug("resolve_media_redirect_url failed for %s: %s", raw, exc)
        return raw


def derive_campaign_embed(campaign):
    """
    Determine how to render the campaign creative inside the app.
    Returns a dict with keys: mode (youtube|video|audio|banner|iframe|missing), src, provider, height.
    """
    if not campaign:
        return {"mode": "missing", "src": None, "provider": None, "height": None}

    content_url = (campaign.content_url or "").strip()
    ad_type = (campaign.ad_type or "").lower()
    embed = {
        "mode": ad_type or "missing",
        "src": content_url or None,
        "provider": None,
        "height": None,
        "video_id": None,
        "poster_image": campaign.poster_image_url,
        "audio_background": campaign.audio_background_url,
    }

    if not content_url:
        return embed

    parsed = urlparse(content_url)
    host = (parsed.netloc or "").lower()
    path = parsed.path or ""

    def set_embed(mode, src, provider=None, height=None):
        embed["mode"] = mode
        embed["src"] = src
        embed["provider"] = provider
        embed["height"] = height
        return embed

    if "youtube.com" in host or "youtu.be" in host:
        video_id = None
        try:
            if "youtu.be" in host:
                video_id = path.lstrip("/")
            else:
                params = parse_qs(parsed.query or "")
                video_id = (params.get("v") or [None])[0]
                if not video_id:
                    segments = [seg for seg in path.split("/") if seg]
                    video_id = segments[-1] if segments else None
            if video_id:
                params = parse_qs(parsed.query or "")
                params["enablejsapi"] = ["1"]
                params.setdefault("playsinline", ["1"])
                params.setdefault("rel", ["0"])
                params.setdefault("modestbranding", ["1"])
                flattened = []
                for key, values in params.items():
                    if isinstance(values, (list, tuple)):
                        for val in values:
                            flattened.append((key, val))
                    else:
                        flattened.append((key, values))
                query_str = urlencode(flattened, doseq=True)
                src = f"https://www.youtube.com/embed/{video_id}"
                if query_str:
                    src = f"{src}?{query_str}"
                embed_info = set_embed("youtube", src, provider="youtube")
                embed_info["video_id"] = video_id
                return embed_info
        except Exception:
            pass
        fallback = set_embed("video", content_url, provider="youtube")
        fallback["mode"] = "youtube"
        fallback["video_id"] = video_id
        return fallback

    if "vimeo.com" in host:
        segments = [seg for seg in path.split("/") if seg]
        video_id = None
        for seg in reversed(segments):
            if seg.isdigit():
                video_id = seg
                break
        if video_id:
            src = f"https://player.vimeo.com/video/{video_id}"
            if parsed.query:
                src = f"{src}?{parsed.query}"
            return set_embed("iframe", src, provider="vimeo", height=380)
        return set_embed("iframe", content_url, provider="vimeo", height=380)

    if "spotify.com" in host:
        segments = [seg for seg in path.split("/") if seg]
        if segments:
            if segments[0] != "embed":
                embed_path = "/embed/" + "/".join(segments)
            else:
                embed_path = "/" + "/".join(segments)
        else:
            embed_path = "/embed"
        query = f"?{parsed.query}" if parsed.query else ""
        src = f"https://open.spotify.com{embed_path}{query}"
        return set_embed("iframe", src, provider="spotify", height=380)

    if "deezer.com" in host or "dzcdn.net" in host:
        if host.startswith("widget."):
            src = content_url
        else:
            segments = [seg for seg in path.split("/") if seg]
            if segments:
                embed_path = "/widget/auto/" + "/".join(segments)
            else:
                embed_path = "/widget/auto"
            query = f"?{parsed.query}" if parsed.query else ""
            src = f"https://widget.deezer.com{embed_path}{query}"
        return set_embed("iframe", src, provider="deezer", height=300)

    if "music.apple.com" in host or "itunes.apple.com" in host:
        if host.startswith("embed."):
            src = content_url
        else:
            src = urlunparse(parsed._replace(netloc="embed.music.apple.com"))
        return set_embed("iframe", src, provider="apple_music", height=400)

    if "soundcloud.com" in host:
        if host.startswith("w.soundcloud.com"):
            src = content_url
        else:
            encoded = quote(content_url, safe="")
            extras = "&".join(filter(None, [parsed.query, "color=%23ff5500"]))
            query = f"&{extras}" if extras else ""
            src = f"https://w.soundcloud.com/player/?url={encoded}{query}"
        return set_embed("iframe", src, provider="soundcloud", height=166)

    if "mixcloud.com" in host:
        if host.startswith("player.") or "widget/iframe" in path:
            src = content_url
        else:
            clean_path = path if path.endswith("/") else f"{path}/"
            if not clean_path.startswith("/"):
                clean_path = f"/{clean_path}"
            feed = quote(clean_path, safe="")
            params = ["hide_cover=1", f"feed={feed}"]
            if parsed.query:
                params.append(parsed.query)
            src = f"https://www.mixcloud.com/widget/iframe/?{'&'.join(params)}"
        return set_embed("iframe", src, provider="mixcloud", height=180)

    if "twitter.com" in host or "x.com" in host:
        segments = [seg for seg in path.split("/") if seg]
        if "status" in segments:
            try:
                status_index = segments.index("status")
                tweet_id = segments[status_index + 1]
                src = f"https://platform.twitter.com/embed/Tweet.html?id={tweet_id}"
                return set_embed("iframe", src, provider="twitter", height=520)
            except (ValueError, IndexError):
                pass
        return set_embed("iframe", content_url, provider="twitter", height=520)

    if "discord.com" in host:
        return set_embed("iframe", content_url, provider="discord", height=500)

    if "instagram.com" in host:
        segments = [seg for seg in path.split("/") if seg]
        if segments:
            if segments[-1] != "embed":
                segments.append("embed")
            embed_path = "/" + "/".join(segments) + "/"
        else:
            embed_path = "/embed/"
        src = urlunparse(parsed._replace(netloc="www.instagram.com", path=embed_path, query=""))
        return set_embed("iframe", src, provider="instagram", height=560)

    if "tiktok.com" in host:
        segments = [seg for seg in path.split("/") if seg]
        video_id = None
        if "video" in segments:
            try:
                idx = segments.index("video")
                video_id = segments[idx + 1]
            except (ValueError, IndexError):
                video_id = None
        if video_id:
            src = f"https://www.tiktok.com/embed/v2/{video_id}"
        else:
            src = content_url
        return set_embed("iframe", src, provider="tiktok", height=600)

    if ad_type == "video":
        return set_embed("video", resolve_media_redirect_url(content_url))

    if ad_type == "audio":
        return set_embed("audio", resolve_media_redirect_url(content_url))

    if ad_type == "banner":
        return set_embed("banner", content_url)

    return embed


def is_campaign_active(campaign, now=None):
    """Return True when a campaign is actively serving (flag, dates, view cap)."""
    if not campaign or not campaign.is_active:
        return False
    now = now or utc_now_naive()
    if campaign.start_date and campaign.start_date > now:
        return False
    if campaign.end_date and campaign.end_date < now:
        return False
    if campaign.max_views is not None and (campaign.total_views or 0) >= campaign.max_views:
        return False
    return True


def serialize_campaign(campaign):
    """Serialize an AdvertisingCampaign for API responses."""
    if not campaign:
        return {}
    remaining_views = (
        max((campaign.max_views or 0) - campaign.total_views, 0) if campaign.max_views else None
    )
    budget_remaining = None
    if campaign.budget_mccc and campaign.budget_mccc > 0 and campaign.reward_mccc:
        spent = campaign.total_views * campaign.reward_mccc
        budget_remaining = max(campaign.budget_mccc - spent, 0.0)
    reward_mode = normalize_reward_mode(
        campaign.reward_mode or determine_reward_mode_from_values(
            campaign.reward_mccc,
            campaign.reward_fuel,
            campaign.reward_gas,
        )
    )
    mode_meta = AD_REWARD_MODES.get(reward_mode, {})
    return {
        "id": campaign.id,
        "title": campaign.title,
        "ad_type": campaign.ad_type,
        "content_url": campaign.content_url,
        "poster_image_url": campaign.poster_image_url,
        "audio_background_url": campaign.audio_background_url,
        "ad_genre": campaign.ad_genre,
        "ad_subgenre": campaign.ad_subgenre,
        "description": campaign.description,
        "reward_mode": reward_mode,
        "reward_mode_label": mode_meta.get("label"),
        "reward": {
            "mccc": campaign.reward_mccc,
            "fuel": campaign.reward_fuel,
            "gas": campaign.reward_gas,
            "mccc_fmt": format_resource(campaign.reward_mccc),
            "fuel_fmt": format_resource(campaign.reward_fuel),
            "gas_fmt": format_resource(campaign.reward_gas),
        },
        "budget_mccc": campaign.budget_mccc,
        "budget_mccc_fmt": format_resource(campaign.budget_mccc),
        "budget_fuel": campaign.budget_fuel,
        "budget_gas": campaign.budget_gas,
        "total_views": campaign.total_views,
        "max_views": campaign.max_views,
        "remaining_views": remaining_views,
        "budget_remaining": budget_remaining,
        "budget_remaining_fmt": format_resource(budget_remaining or 0),
        "entry_ticket": campaign.entry_ticket,
        "start_date": campaign.start_date.isoformat() if campaign.start_date else None,
        "end_date": campaign.end_date.isoformat() if campaign.end_date else None,
        "active": is_campaign_active(campaign),
        "region_target": campaign.region_target,
        "genre_target": campaign.genre_target,
        "emoji": campaign.emoji,
        "created_at": campaign.created_at.isoformat() if campaign.created_at else None,
        "totals": {
            "seconds_viewed": campaign.total_seconds_viewed or 0.0,
            "seconds_viewed_fmt": format_resource(campaign.total_seconds_viewed or 0.0),
            "rewards": {
                "mccc": campaign.total_reward_mccc or 0.0,
                "fuel": campaign.total_reward_fuel or 0.0,
                "gas": campaign.total_reward_gas or 0.0,
                "mccc_fmt": format_resource(campaign.total_reward_mccc or 0.0),
                "fuel_fmt": format_resource(campaign.total_reward_fuel or 0.0),
                "gas_fmt": format_resource(campaign.total_reward_gas or 0.0),
            },
            "aia_points": campaign.total_aia_points or 0.0,
            "aia_points_fmt": format_resource(campaign.total_aia_points or 0.0),
        },
    }


def build_advertising_exchange_context(user, title="🔄 MusicChain - AIA Exchange 🔄"):
    """Build full template context for advertising_exchange.html."""
    viewer_aia = float(user.ad_interaction_points or 0.0)
    creator_aia = float(user.ad_creator_interaction_points or 0.0)
    min_required = AIA_PER_EXCHANGE

    viewer_progress = min((viewer_aia / min_required) * 100, 100)
    creator_progress = min((creator_aia / min_required) * 100, 100)

    total_exchanges = (
        db.session.query(func.count(AIAExchange.id))
        .filter_by(user_id=user.id)
        .scalar() or 0
    )

    total_aia_used = (
        db.session.query(func.sum(AIAExchange.used_aia))
        .filter_by(user_id=user.id)
        .scalar() or 0.0
    )

    viewer_exchanges = (
        AIAExchange.query.filter_by(user_id=user.id, aia_type="ad_viewer")
        .order_by(AIAExchange.timestamp.desc())
        .limit(10)
        .all()
    )
    creator_exchanges = (
        AIAExchange.query.filter_by(user_id=user.id, aia_type="ad_creator")
        .order_by(AIAExchange.timestamp.desc())
        .limit(10)
        .all()
    )

    viewer_exchange_count = int(viewer_aia // min_required)
    creator_exchange_count = int(creator_aia // min_required)

    viewer_preview_per_exchange = build_aia_exchange_preview(user, "viewer", 1)
    creator_preview_per_exchange = build_aia_exchange_preview(user, "creator", 1)
    viewer_preview_total = (
        build_aia_exchange_preview(user, "viewer", viewer_exchange_count)
        if viewer_exchange_count > 0
        else None
    )
    creator_preview_total = (
        build_aia_exchange_preview(user, "creator", creator_exchange_count)
        if creator_exchange_count > 0
        else None
    )

    return {
        "title": title,
        "viewer_aia": viewer_aia,
        "creator_aia": creator_aia,
        "viewer_progress": viewer_progress,
        "creator_progress": creator_progress,
        "total_aia_used": total_aia_used,
        "total_exchanges": total_exchanges,
        "viewer_exchanges": viewer_exchanges,
        "creator_exchanges": creator_exchanges,
        "min_required": min_required,
        "viewer_exchange_count": viewer_exchange_count,
        "creator_exchange_count": creator_exchange_count,
        "viewer_preview_per_exchange": viewer_preview_per_exchange,
        "creator_preview_per_exchange": creator_preview_per_exchange,
        "viewer_preview_total": viewer_preview_total,
        "creator_preview_total": creator_preview_total,
    }


def build_stream_ads_state(user, search_query: str = "", *, exchange_limit: int = 50):
    """Stream mode=ads: AIA exchange center + global history (no ad-view playtime)."""
    from blockchain_models import User

    ctx = build_advertising_exchange_context(user)
    # Stream page sets its own title — do not inherit the exchange page heading.
    ctx.pop("title", None)

    all_exchanges = (
        AIAExchange.query.order_by(AIAExchange.timestamp.desc()).limit(exchange_limit).all()
    )

    if search_query:
        q_lower = search_query.lower()
        filtered = []
        for exchange in all_exchanges:
            exchange_user = User.query.get(exchange.user_id)
            username = ((exchange_user.username if exchange_user else "") or "").lower()
            aia_type = (exchange.aia_type or "").lower()
            type_label = "viewer" if aia_type == "ad_viewer" else "creator"
            if q_lower in username or q_lower in type_label or q_lower in aia_type:
                filtered.append(exchange)
        all_exchanges = filtered

    exchange_users = {}
    for exchange in all_exchanges:
        if exchange.user_id not in exchange_users:
            exchange_users[exchange.user_id] = User.query.get(exchange.user_id)

    ctx.update(
        {
            "all_exchanges": all_exchanges,
            "exchange_users": exchange_users,
            "ad_interactions": [],
            "ads_totals_formatted": {},
            "ads_totals_base_formatted": {},
            "ads_totals_delta_formatted": {},
            "ads_burn_totals_formatted": {},
            "ads_count": 0,
            "ads_aia_points_total": 0.0,
            "ads_aia_points_total_formatted": format_signed(0, precision=2),
        }
    )
    return ctx


def build_stream_ads_page_context(user, *, title: str, search_query: str = ""):
    """Template context for /stream?mode=ads (single source for inline + blueprint routes)."""
    ads_state = build_stream_ads_state(user, search_query=search_query)
    return {
        "interactions": [],
        "track": None,
        "user": user,
        "title": title,
        "track_interaction_costs": {},
        "track_interaction_costs_base": {},
        "track_interaction_costs_diff": {},
        "total_rewards": {},
        "total_rewards_formatted": {},
        "total_rewards_base": {},
        "total_rewards_base_formatted": {},
        "total_rewards_diff": {},
        "total_rewards_diff_formatted": {},
        "mode": "ads",
        "burned_resources": {"fuel": 0.0, "gas": 0.0, "mccc": 0.0, "total": 0.0},
        **ads_state,
    }


def commit_advertising_view_blockchain(
    view,
    campaign,
    advertiser,
    user,
    *,
    net_rewards,
    gross_rewards,
    burn_rewards,
    aia_points,
    seconds_viewed,
    reward_mode,
    burn_rate_label="18%",
):
    """Persist an advertising view as block_type='advertising' for I3lockchain."""
    try:
        tx_timestamp = utc_now_naive()
        rewards_formatted = {
            "mccc": format_resource(net_rewards.get("mccc", 0.0)),
            "fuel": format_resource(net_rewards.get("fuel", 0.0)),
            "gas": format_resource(net_rewards.get("gas", 0.0)),
        }

        tx_payloads = [
            {
                "from_user": advertiser.user_id if advertiser else None,
                "to_user": user.id,
                "amount": net_rewards.get("mccc", 0.0),
                "tx_type": "advertising_view_reward",
                "user_id": user.id,
                "data": {
                    "campaign_id": campaign.id,
                    "view_id": view.id,
                    "advertiser_id": advertiser.id if advertiser else None,
                    "seconds_viewed": seconds_viewed,
                    "reward_mode": reward_mode,
                    "rewards": net_rewards,
                    "aia_points": aia_points,
                    "timestamp": tx_timestamp.isoformat(),
                    "emoji": "👀",
                },
                "timestamp": tx_timestamp.isoformat(),
            },
            {
                "from_user": advertiser.user_id if advertiser else None,
                "to_user": None,
                "amount": burn_rewards.get("mccc", 0.0),
                "tx_type": "advertising_burn_fee",
                "user_id": user.id,
                "data": {
                    "campaign_id": campaign.id,
                    "view_id": view.id,
                    "burn_fee": burn_rewards,
                    "rate": burn_rate_label,
                    "timestamp": tx_timestamp.isoformat(),
                    "emoji": "🔥",
                },
                "timestamp": tx_timestamp.isoformat(),
            },
            {
                "from_user": None,
                "to_user": None,
                "amount": gross_rewards.get("mccc", 0.0),
                "tx_type": "advertising_summary",
                "user_id": user.id,
                "data": {
                    "campaign_id": campaign.id,
                    "view_id": view.id,
                    "user_id": user.id,
                    "seconds_viewed": seconds_viewed,
                    "aia_points": aia_points,
                    "emoji": "📣",
                    "type": "advertising_summary",
                },
                "timestamp": tx_timestamp.isoformat(),
            },
        ]

        latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
        new_index = (latest_db_block.index + 1) if latest_db_block else 1
        previous_hash = latest_db_block.hash if latest_db_block else "0"
        proof = random.randint(100000, 999999)

        block_model = _BlockModel(
            index=new_index,
            timestamp=tx_timestamp,
            previous_hash=previous_hash,
            proof=proof,
            block_type="advertising",
            creator_id=user.id,
            hash="pending",
            data=json.dumps(tx_payloads, default=str),
        )
        block_model.hash = hashlib.sha256(
            json.dumps(
                {
                    "index": new_index,
                    "timestamp": tx_timestamp.isoformat(),
                    "transactions": tx_payloads,
                    "previous_hash": previous_hash,
                    "proof": proof,
                    "block_type": "advertising",
                    "creator_id": user.id,
                },
                sort_keys=True,
                default=str,
            ).encode()
        ).hexdigest()
        db.session.add(block_model)
        db.session.flush()

        tx_models = []
        for payload in tx_payloads:
            tx_models.append(
                TransactionModel(
                    from_user=payload.get("from_user"),
                    to_user=payload.get("to_user"),
                    amount=payload.get("amount", 0.0),
                    tx_type=payload.get("tx_type"),
                    user_id=payload.get("user_id"),
                    block_id=block_model.id,
                    data=json.dumps(payload.get("data", {}), default=str),
                    timestamp=tx_timestamp,
                )
            )
        db.session.add_all(tx_models)

        total_mccc_dec = Decimal(str(gross_rewards.get("mccc", 0.0)))
        total_fuel_dec = Decimal(str(gross_rewards.get("fuel", 0.0)))
        total_gas_dec = Decimal(str(gross_rewards.get("gas", 0.0)))
        if total_mccc_dec or total_fuel_dec or total_gas_dec:
            from i3_blockchain_pipeline import I3SubBlock

            i3_subblock = I3SubBlock(
                pentablock_id=block_model.id,
                mc_used=total_mccc_dec,
                fuel_used=total_fuel_dec,
                gas_used=total_gas_dec,
                meta={
                    "interaction_type": "advertising",
                    "campaign_id": campaign.id,
                    "view_id": view.id,
                    "viewer_id": user.id,
                    "advertiser_id": advertiser.id if advertiser else None,
                    "seconds_viewed": seconds_viewed,
                    "aia_points": aia_points,
                    "source": "advertising_view",
                },
            )
            db.session.add(i3_subblock)
            db.session.flush()
            view.subblock_id = i3_subblock.id

        if tx_models:
            view.tx_id = tx_models[0].id
        db.session.add(view)
        safe_commit(db.session)

        return {
            "id": block_model.id,
            "index": block_model.index,
            "hash": block_model.hash,
        }
    except Exception as exc:
        logger.exception("Advertising blockchain commit failed: %s", exc)
        db.session.rollback()
        return None


def perform_aia_exchange(user, role):
    """Exchange AIA points for resources and return result for blockchain commit."""
    from blockchain_models import User as _UserModel

    locked_user = (
        db.session.query(_UserModel)
        .filter(_UserModel.id == int(user.id))
        .with_for_update()
        .first()
    )
    if locked_user is not None:
        user = locked_user

    aia_type = "ad_viewer" if role == "viewer" else "ad_creator"
    aia_balance = float(
        (user.ad_interaction_points if role == "viewer" else user.ad_creator_interaction_points) or 0.0
    )

    if aia_balance < AIA_PER_EXCHANGE:
        return None, {"error": "You need at least 1000 AIA points to exchange."}, 400

    exchanges = int(aia_balance // AIA_PER_EXCHANGE)
    used_aia = exchanges * AIA_PER_EXCHANGE
    total_seconds = exchanges * AIA_SECONDS

    breakdown = compute_aia_exchange_breakdown(
        user,
        role,
        total_seconds,
        burn_ratio=CHAIN_BURN_RATIO,
    )

    net_actual = breakdown["net"]
    burn_actual = breakdown["burn_actual"]

    def round_map(values):
        return {k: round(v, 12) for k, v in values.items()}

    rounded_net = round_map(net_actual)
    rounded_burn = round_map(burn_actual)

    if role == "viewer":
        user.ad_interaction_points -= used_aia
    else:
        user.ad_creator_interaction_points -= used_aia

    user.mccc_balance = (user.mccc_balance or 0.0) + net_actual["mccc"]
    user.fuel_balance = (user.fuel_balance or 0.0) + net_actual["fuel"]
    user.gas_balance = (user.gas_balance or 0.0) + net_actual["gas"]

    musicchain = db.session.query(MusicChain).with_for_update().first()
    if not musicchain:
        musicchain = MusicChain(
            musicchain_balance_mccc=Decimal(str(burn_actual["mccc"])),
            musicchain_balance_fuel=Decimal(str(burn_actual["fuel"])),
            musicchain_balance_gas=Decimal(str(burn_actual["gas"])),
            musicchain_interaction=Decimal(str(burn_actual["fuel"])),
        )
        db.session.add(musicchain)
    else:
        musicchain.musicchain_balance_mccc = Decimal(str(musicchain.musicchain_balance_mccc or 0)) + Decimal(str(burn_actual["mccc"]))
        musicchain.musicchain_balance_fuel = Decimal(str(musicchain.musicchain_balance_fuel or 0)) + Decimal(str(burn_actual["fuel"]))
        musicchain.musicchain_balance_gas = Decimal(str(musicchain.musicchain_balance_gas or 0)) + Decimal(str(burn_actual["gas"]))
        musicchain.musicchain_interaction = Decimal(str(musicchain.musicchain_interaction or 0)) + Decimal(str(burn_actual["fuel"]))

    exchange = AIAExchange(
        user_id=user.id,
        role=role,
        aia_type=aia_type,
        used_aia=used_aia,
        mccc_gain=net_actual["mccc"],
        fuel_gain=net_actual["fuel"],
        gas_gain=net_actual["gas"],
        burned_mccc=burn_actual["mccc"],
        burned_fuel=burn_actual["fuel"],
        burned_gas=burn_actual["gas"],
    )
    db.session.add(exchange)
    if not safe_commit(db.session):
        db.session.rollback()
        return None, {"error": "AIA exchange failed"}, 500

    result = {
        "role": role,
        "used_aia": used_aia,
        "mccc": rounded_net["mccc"],
        "fuel": rounded_net["fuel"],
        "gas": rounded_net["gas"],
        "burned_mccc": abs(rounded_burn["mccc"]),
        "burned_fuel": abs(rounded_burn["fuel"]),
        "burned_gas": abs(rounded_burn["gas"]),
        "calculation": {
            "base_preburn": round_map(breakdown["base_preburn"]),
            "actual_preburn": round_map(breakdown["actual_preburn"]),
            "tier_delta_preburn": round_map(breakdown["delta_preburn"]),
            "net": rounded_net,
            "net_delta": round_map(breakdown["net_delta"]),
            "burn": rounded_burn,
            "burn_base": round_map(breakdown["burn_base"]),
            "burn_delta": round_map(breakdown["burn_delta"]),
            "burn_ratio": float(breakdown["burn_ratio"]),
        },
        "seconds": total_seconds,
        "exchange_id": exchange.id,
    }
    return result, None, 200


def _ads_role_reward_maps(
    values, user, tokens, *, chain_role: bool = False, base_values=None
):
    """Tier / iron-base / delta maps for ads viewer, advertiser, or chain."""
    if chain_role:
        tier_fmt = {}
        base_fmt = {}
        delta_fmt = {}
        for token in tokens:
            val = float(values.get(token, 0.0))
            base = (
                float(base_values.get(token, val))
                if isinstance(base_values, dict)
                else val
            )
            tier_fmt[token] = format_signed(val, precision=10)
            base_fmt[token] = format_signed(base, precision=10)
            delta_fmt[token] = format_signed(val - base, precision=10)
        return {"tier_fmt": tier_fmt, "base_fmt": base_fmt, "delta_fmt": delta_fmt}

    mults = split_mults(user) if user else split_mults(IRON_TIER_STUB)
    tier_fmt = {}
    base_fmt = {}
    delta_fmt = {}
    for token in tokens:
        val = float(values.get(token, 0.0))
        if isinstance(base_values, dict) and token in base_values:
            base = float(base_values.get(token, 0.0))
        else:
            if token == "mccc":
                mult = float(mults.get("mccc_gain", 1.0) or 1.0)
            elif token == "fuel":
                mult = float(
                    (mults.get("fuel_gain", 1.0) if val >= 0 else mults.get("fuel_cost", 1.0))
                    or 1.0
                )
            elif token == "gas":
                mult = float(
                    (mults.get("gas_gain", 1.0) if val >= 0 else mults.get("gas_cost", 1.0))
                    or 1.0
                )
            else:
                mult = 1.0
            base = val / mult if mult else val
        tier_fmt[token] = format_signed(val, precision=10)
        base_fmt[token] = format_signed(base, precision=10)
        delta_fmt[token] = format_signed(val - base, precision=10)
    return {"tier_fmt": tier_fmt, "base_fmt": base_fmt, "delta_fmt": delta_fmt}


def _ads_playtime_role_values(seconds, viewer, advertiser, tokens):
    """Standard SEC playtime economics (same model as track listenings)."""
    from routes.tier.tier_functions import calculate_resource_gain

    rewards = calculate_resource_gain(
        "SEC",
        seconds,
        viewer or IRON_TIER_STUB,
        advertiser or IRON_TIER_STUB,
    )
    return {
        "viewer": {token: float(rewards["listener"].get(token, 0) or 0) for token in tokens},
        "advertiser": {token: float(rewards["creator"].get(token, 0) or 0) for token in tokens},
        "chain": {token: float(rewards["chain"].get(token, 0) or 0) for token in tokens},
    }


def _ads_campaign_bonus_role_values(
    seconds,
    campaign,
    viewer,
    advertiser,
    tokens,
    burn_rate=0.0,
):
    """Campaign reward rates from advertiser to viewer, with optional chain skim."""
    iron_mults = split_mults(IRON_TIER_STUB)
    viewer_mults = split_mults(viewer)
    advertiser_mults = split_mults(advertiser)

    reward_mccc_rate = float(getattr(campaign, "reward_mccc", 0.0) or 0.0)
    reward_fuel_rate = float(getattr(campaign, "reward_fuel", 0.0) or 0.0)
    reward_gas_rate = float(getattr(campaign, "reward_gas", 0.0) or 0.0)

    base_rates = {
        "mccc": reward_mccc_rate * seconds,
        "fuel": reward_fuel_rate * seconds,
        "gas": reward_gas_rate * seconds,
        "itc": 0.0,
    }
    for token in tokens:
        base_rates.setdefault(token, 0.0)

    def apply_tier_value(value, token, mults):
        if token == "mccc":
            return float(value * mults["mccc_gain"])
        if token == "fuel":
            return float(apply_mult(value, mults["fuel_gain"], mults["fuel_cost"]))
        return float(apply_mult(value, mults["gas_gain"], mults["gas_cost"]))

    tiered_gross = {
        token: apply_tier_value(base_rates[token], token, viewer_mults) for token in tokens
    }
    base_gross = {
        token: apply_tier_value(base_rates[token], token, iron_mults) for token in tokens
    }
    tiered_advertiser = {
        token: apply_tier_value(base_rates[token], token, advertiser_mults) for token in tokens
    }
    base_advertiser = {
        token: apply_tier_value(base_rates[token], token, iron_mults) for token in tokens
    }

    viewer_vals = {}
    advertiser_vals = {}
    chain_vals = {}
    viewer_base = {}
    advertiser_base = {}
    chain_base = {}
    viewer_delta = {}
    advertiser_delta = {}
    chain_delta = {}

    for token in tokens:
        chain_tier = tiered_gross[token] * burn_rate
        chain_base[token] = base_gross[token] * burn_rate
        chain_delta[token] = chain_tier - chain_base[token]

        viewer_vals[token] = tiered_gross[token] - chain_tier
        viewer_base[token] = base_gross[token] - chain_base[token]
        viewer_delta[token] = viewer_vals[token] - viewer_base[token]

        advertiser_vals[token] = -tiered_advertiser[token]
        advertiser_base[token] = -base_advertiser[token]
        advertiser_delta[token] = advertiser_vals[token] - advertiser_base[token]

        chain_vals[token] = chain_tier

    return {
        "viewer": viewer_vals,
        "advertiser": advertiser_vals,
        "chain": chain_vals,
        "viewer_base": viewer_base,
        "advertiser_base": advertiser_base,
        "chain_base": chain_base,
        "viewer_delta": viewer_delta,
        "advertiser_delta": advertiser_delta,
        "chain_delta": chain_delta,
    }


def _ads_format_role_maps(tier_vals, base_vals, delta_vals, tokens):
    return {
        "tier_fmt": {
            token: format_signed(float(tier_vals.get(token, 0.0)), precision=10) for token in tokens
        },
        "base_fmt": {
            token: format_signed(float(base_vals.get(token, 0.0)), precision=10) for token in tokens
        },
        "delta_fmt": {
            token: format_signed(float(delta_vals.get(token, 0.0)), precision=10) for token in tokens
        },
    }


def _merge_role_token_maps(left, right, tokens):
    merged = {}
    for role in ("viewer", "advertiser", "chain"):
        merged[role] = {
            token: float(left.get(role, {}).get(token, 0.0))
            + float(right.get(role, {}).get(token, 0.0))
            for token in tokens
        }
    return merged


def _ads_apply_total_burn(
    playtime_vals,
    bonus_vals,
    tokens,
    burn_rate=None,
    advertiser_extra_rate=None,
    advertiser_extra_tokens=None,
):
    effective_burn_rate = CHAIN_BURN_RATIO if burn_rate is None else float(burn_rate)
    effective_advertiser_rate = (
        ADVERTISER_EXTRA_BURN_RATIO
        if advertiser_extra_rate is None
        else float(advertiser_extra_rate)
    )
    extra_tokens = tuple(advertiser_extra_tokens or ("fuel", "gas"))
    preburn = _merge_role_token_maps(playtime_vals, bonus_vals, tokens)
    burn = {
        token: abs(float(preburn["viewer"].get(token, 0.0))) * effective_burn_rate
        for token in tokens
    }
    advertiser_burn = {
        token: abs(float(preburn["viewer"].get(token, 0.0)))
        * (effective_advertiser_rate if token in extra_tokens else effective_burn_rate)
        for token in tokens
    }
    roles = {
        role: {
            token: float(preburn.get(role, {}).get(token, 0.0)) for token in tokens
        }
        for role in ("viewer", "advertiser", "chain")
    }
    for token in tokens:
        roles["viewer"][token] = preburn["viewer"][token] - burn[token]
        roles["chain"][token] = preburn["chain"][token] + burn[token]
        advertiser_delta = advertiser_burn[token] if token == "fuel" else -advertiser_burn[token]
        roles["advertiser"][token] = preburn["advertiser"][token] + advertiser_delta
    return {
        "roles": roles,
        "preburn": preburn,
        "burn": burn,
        "advertiser_burn": advertiser_burn,
        "burn_rate": effective_burn_rate,
        "advertiser_extra_rate": effective_advertiser_rate,
    }


def build_musicchain_ads_state(
    *,
    search_query: str = "",
    tokens=None,
    limit: int = 500,
):
    """Build advertising listenings + role totals for MusicChain view=ads."""
    from blockchain_models import AdvertisingCampaign, AdvertisingView, User

    if tokens is None:
        tokens = ["mccc", "fuel", "gas", "itc"]

    roles = ("viewer", "advertiser", "chain")

    try:
        ad_views = (
            AdvertisingView.query.order_by(AdvertisingView.timestamp.desc()).limit(limit).all()
        )
    except Exception as exc:
        current_app.logger.exception(
            "[MusicChain] advertising_view query failed (view=ads): %s", exc
        )
        ad_views = []

    if search_query:
        q_lower = search_query.lower()
        filtered_views = []
        for view_obj in ad_views:
            viewer_user = User.query.get(view_obj.user_id)
            viewer_name = ((viewer_user.username if viewer_user else "") or "").lower()
            campaign = (
                AdvertisingCampaign.query.get(view_obj.campaign_id)
                if view_obj.campaign_id
                else None
            )
            advertiser = (
                Advertiser.query.get(campaign.advertiser_id)
                if campaign and campaign.advertiser_id
                else None
            )
            advertiser_user = (
                User.query.get(advertiser.user_id)
                if advertiser and advertiser.user_id
                else None
            )
            advertiser_name = ((advertiser_user.username if advertiser_user else "") or "").lower()
            campaign_title = ((campaign.title if campaign else "") or "").lower()
            if (
                q_lower in viewer_name
                or q_lower in advertiser_name
                or q_lower in campaign_title
            ):
                filtered_views.append(view_obj)
        ad_views = filtered_views

    ads_totals = {role: {token: 0.0 for token in tokens} for role in roles}
    ads_totals_base = {role: {token: 0.0 for token in tokens} for role in roles}
    ads_totals_diff = {role: {token: 0.0 for token in tokens} for role in roles}
    ads_burn_totals = {token: 0.0 for token in tokens}
    ads_listenings = []
    ads_seconds_total = 0.0
    ads_aia_points_total = 0.0

    for view_obj in ad_views:
        campaign = (
            AdvertisingCampaign.query.get(view_obj.campaign_id)
            if view_obj.campaign_id
            else None
        )
        advertiser = (
            Advertiser.query.get(campaign.advertiser_id)
            if campaign and campaign.advertiser_id
            else None
        )
        advertiser_user = (
            User.query.get(advertiser.user_id) if advertiser and advertiser.user_id else None
        )
        viewer = User.query.get(view_obj.user_id)

        seconds_viewed = float(view_obj.seconds_viewed or 0.0)
        if seconds_viewed <= 0:
            continue

        playtime_vals = _ads_playtime_role_values(
            seconds_viewed, viewer, advertiser_user, tokens
        )
        playtime_iron = _ads_playtime_role_values(
            seconds_viewed, IRON_TIER_STUB, IRON_TIER_STUB, tokens
        )
        bonus_vals = _ads_campaign_bonus_role_values(
            seconds_viewed,
            campaign,
            viewer,
            advertiser_user,
            tokens,
            0.0,
        )
        burn_result = _ads_apply_total_burn(playtime_vals, bonus_vals, tokens)
        combined = burn_result["roles"]
        bonus_iron = _ads_campaign_bonus_role_values(
            seconds_viewed,
            campaign,
            IRON_TIER_STUB,
            IRON_TIER_STUB,
            tokens,
            0.0,
        )
        base_burn_result = _ads_apply_total_burn(playtime_iron, bonus_iron, tokens)
        base_combined = base_burn_result["roles"]

        tier_maps = {role: {} for role in roles}
        base_maps = {role: {} for role in roles}
        delta_maps = {role: {} for role in roles}

        for token in tokens:
            for role in roles:
                tier_val = combined[role][token]
                base_val = base_combined[role][token]
                delta_val = tier_val - base_val
                tier_maps[role][token] = tier_val
                base_maps[role][token] = base_val
                delta_maps[role][token] = delta_val

                ads_totals[role][token] += tier_val
                ads_totals_base[role][token] += base_val
                ads_totals_diff[role][token] += delta_val

            ads_burn_totals[token] += burn_result["burn"][token]

        ads_seconds_total += seconds_viewed
        ads_aia_points_total += float(view_obj.aia_points or 0.0)

        viewer_fmt = _ads_format_role_maps(
            tier_maps["viewer"], base_maps["viewer"], delta_maps["viewer"], tokens
        )
        advertiser_fmt = _ads_format_role_maps(
            tier_maps["advertiser"], base_maps["advertiser"], delta_maps["advertiser"], tokens
        )
        chain_fmt = _ads_format_role_maps(
            tier_maps["chain"], base_maps["chain"], delta_maps["chain"], tokens
        )
        playtime_fmt = {
            "viewer": _ads_role_reward_maps(
                playtime_vals["viewer"],
                viewer,
                tokens,
                base_values=playtime_iron["viewer"],
            ),
            "advertiser": _ads_role_reward_maps(
                playtime_vals["advertiser"],
                advertiser_user,
                tokens,
                base_values=playtime_iron["advertiser"],
            ),
            "chain": _ads_role_reward_maps(
                playtime_vals["chain"],
                None,
                tokens,
                chain_role=True,
                base_values=playtime_iron["chain"],
            ),
        }
        bonus_fmt = {
            "viewer": _ads_role_reward_maps(
                bonus_vals["viewer"],
                viewer,
                tokens,
                base_values=bonus_iron["viewer"],
            ),
            "advertiser": _ads_role_reward_maps(
                bonus_vals["advertiser"],
                advertiser_user,
                tokens,
                base_values=bonus_iron["advertiser"],
            ),
            "chain": _ads_role_reward_maps(
                bonus_vals["chain"],
                None,
                tokens,
                chain_role=True,
                base_values=bonus_iron["chain"],
            ),
        }

        from routes.tier.tier_functions import resolve_tier

        ads_listenings.append(
            {
                "view_id": view_obj.id,
                "viewer_username": viewer.username if viewer else None,
                "viewer_id": viewer.id if viewer else None,
                "viewer_tier": resolve_tier(viewer) if viewer else "Iron",
                "campaign_id": campaign.id if campaign else None,
                "campaign_title": campaign.title if campaign else None,
                "advertiser_username": advertiser_user.username if advertiser_user else None,
                "advertiser_user_id": advertiser_user.id if advertiser_user else None,
                "advertiser_tier": resolve_tier(advertiser_user) if advertiser_user else "Iron",
                "seconds_viewed": seconds_viewed,
                "timestamp_ts": int(view_obj.timestamp.timestamp()) if view_obj.timestamp else 0,
                "timestamp": (
                    view_obj.timestamp.strftime("%Y-%m-%d %H:%M:%S")
                    if view_obj.timestamp
                    else "-"
                ),
                "rewards": {
                    "viewer": viewer_fmt,
                    "advertiser": advertiser_fmt,
                    "chain": chain_fmt,
                },
                "playtime_rewards": playtime_fmt,
                "bonus_rewards": bonus_fmt,
                "aia_points": float(view_obj.aia_points or 0.0),
            }
        )

    ads_totals_formatted = {token: {} for token in tokens}
    ads_totals_base_formatted = {token: {} for token in tokens}
    ads_totals_diff_formatted = {token: {} for token in tokens}
    for token in tokens:
        for role in roles:
            ads_totals_formatted[token][role] = format_signed(
                ads_totals[role][token], precision=10
            )
            ads_totals_base_formatted[token][role] = format_signed(
                ads_totals_base[role][token], precision=10
            )
            ads_totals_diff_formatted[token][role] = format_signed(
                ads_totals_diff[role][token], precision=10
            )

    ads_burned_resources = {
        "mccc": ads_burn_totals["mccc"],
        "fuel": ads_burn_totals["fuel"],
        "gas": ads_burn_totals["gas"],
        "itc": ads_burn_totals.get("itc", 0.0),
    }

    return {
        "ads_listenings": ads_listenings,
        "ads_totals_formatted": ads_totals_formatted,
        "ads_totals_base_formatted": ads_totals_base_formatted,
        "ads_totals_diff_formatted": ads_totals_diff_formatted,
        "ads_seconds_total": ads_seconds_total,
        "ads_aia_points_total": ads_aia_points_total,
        "ads_burned_resources": ads_burned_resources,
    }


def get_user_campaign_earnings_map(user, campaigns) -> dict[int, dict]:
    """Return per-campaign viewer earnings, tier delta, SUM, and McCC EQV for watched campaigns."""
    if not user or not getattr(user, "is_authenticated", False) or not campaigns:
        return {}

    from blockchain_models import AdvertisingView, User

    campaign_ids = [c.id for c in campaigns]
    views = (
        AdvertisingView.query.filter(
            AdvertisingView.user_id == user.id,
            AdvertisingView.campaign_id.in_(campaign_ids),
        ).all()
    )
    if not views:
        return {}

    campaign_by_id = {c.id: c for c in campaigns}
    tokens = ("mccc", "fuel", "gas")
    agg: dict[int, dict] = {}

    for view_obj in views:
        cid = view_obj.campaign_id
        campaign = campaign_by_id.get(cid)
        if not campaign:
            continue
        seconds_viewed = float(view_obj.seconds_viewed or 0.0)
        if seconds_viewed <= 0:
            continue

        advertiser = (
            Advertiser.query.get(campaign.advertiser_id)
            if campaign.advertiser_id
            else None
        )
        advertiser_user = (
            User.query.get(advertiser.user_id) if advertiser and advertiser.user_id else None
        )

        playtime_vals = _ads_playtime_role_values(seconds_viewed, user, advertiser_user, tokens)
        playtime_iron = _ads_playtime_role_values(seconds_viewed, IRON_TIER_STUB, IRON_TIER_STUB, tokens)
        bonus_vals = _ads_campaign_bonus_role_values(
            seconds_viewed, campaign, user, advertiser_user, tokens, 0.0
        )
        bonus_iron = _ads_campaign_bonus_role_values(
            seconds_viewed, campaign, IRON_TIER_STUB, IRON_TIER_STUB, tokens, 0.0
        )
        combined = _ads_apply_total_burn(playtime_vals, bonus_vals, tokens)["roles"]["viewer"]
        base_combined = _ads_apply_total_burn(playtime_iron, bonus_iron, tokens)["roles"]["viewer"]

        entry = agg.setdefault(
            cid,
            {"seconds": 0.0, "aia": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0, "delta_mccc": 0.0, "delta_fuel": 0.0, "delta_gas": 0.0},
        )
        entry["seconds"] += seconds_viewed
        entry["aia"] += float(view_obj.aia_points or 0.0)
        for token in tokens:
            t_val = float(combined[token])
            b_val = float(base_combined[token])
            entry[token] += t_val
            entry[f"delta_{token}"] += t_val - b_val

    result: dict[int, dict] = {}
    for cid, entry in agg.items():
        total_sum = entry["mccc"] + entry["fuel"] + entry["gas"]
        # Exchange logic equivalent: 1 McCC = 3 FUEL = 12 GAS
        eqv_mccc = entry["mccc"] + (entry["fuel"] / 3.0) + (entry["gas"] / 12.0)
        result[cid] = {
            "seconds": entry["seconds"],
            "seconds_fmt": f"{entry['seconds']:.1f}s",
            "aia": entry["aia"],
            "aia_fmt": f"{entry['aia']:.2f}",
            "mccc_fmt": format_signed(entry["mccc"], precision=10),
            "fuel_fmt": format_signed(entry["fuel"], precision=10),
            "gas_fmt": format_signed(entry["gas"], precision=10),
            "delta_mccc_fmt": format_signed(entry["delta_mccc"], precision=10),
            "delta_fuel_fmt": format_signed(entry["delta_fuel"], precision=10),
            "delta_gas_fmt": format_signed(entry["delta_gas"], precision=10),
            "sum_fmt": format_signed(total_sum, precision=10),
            "eqv_mccc_fmt": format_signed(eqv_mccc, precision=10),
        }
    return result
