"""MusicChain-iThree Quick Hub — 3×5 navigation registry.

Tiles point at existing Flask endpoints. Sub-quicklinks live on the tile,
not as extra homepage slots. URL building never invents routes: unresolved
endpoints render as disabled.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

UrlBuilder = Callable[..., str]


@dataclass(frozen=True)
class QuickLinkSpec:
    id: str
    label: str
    description: str = ""
    endpoints: Tuple[str, ...] = ()
    param_from_context: Tuple[Tuple[str, str], ...] = ()
    requires: Tuple[str, ...] = ()
    style: str = ""


@dataclass(frozen=True)
class QuickTileSpec:
    slot: int
    id: str
    label: str
    description: str
    endpoints: Tuple[str, ...]
    param_from_context: Tuple[Tuple[str, str], ...] = ()
    requires: Tuple[str, ...] = ()
    style: str = ""
    children: Tuple[QuickLinkSpec, ...] = ()


def _link(
    id: str,
    label: str,
    *endpoints: str,
    description: str = "",
    params: Sequence[Tuple[str, str]] = (),
    requires: Sequence[str] = (),
    style: str = "",
) -> QuickLinkSpec:
    return QuickLinkSpec(
        id=id,
        label=label,
        description=description,
        endpoints=tuple(endpoints),
        param_from_context=tuple(params),
        requires=tuple(requires),
        style=style,
    )


# 3 columns × 5 rows. Slot = (row - 1) * 3 + col.
QUICK_HUB_TILES: Tuple[QuickTileSpec, ...] = (
    QuickTileSpec(
        slot=1,
        id="dashboard",
        label="Dashboard",
        description="Overview & status",
        endpoints=("dashboard", "main.dashboard"),
        children=(
            _link("live-dashboard", "Live", "dashboard/live", "main.live_dashboard", "dashboard_live"),
            _link("earnings-dashboard", "Earnings", "dashboard_earnings"),
            _link("live-313", "Live 313", "live_313.live_313_terminal"),
            _link("matrix-terminal", "Terminal", "live_313_matrix", "live_313.live_313_matrix"),
            _link("chronicle-313", "Chronicle", "live_313.live_313_chronicle"),
            _link("neural-economy", "Neural Economy", "neural_economy.neural_economy_page"),
            _link("index-map", "Index Map", "index", "main.index"),
        ),
    ),
    QuickTileSpec(
        slot=2,
        id="cash",
        label="Cash",
        description="Balance & claims",
        endpoints=("cash", "cash_claim.cash_page", "main.cash"),
        children=(
            _link("claim-reward", "Claim Reward", "claim_reward"),
            _link("shop", "Shop", "shop", "shop.shop"),
            _link("purchases", "Purchases", "purchases"),
            _link("wallet", "Wallet", "wallet", "remaining.wallet"),
            _link("trading-market", "Trading Market", "trading_market", "main.trading_market"),
            _link("membership", "Membership", "membership", "membership_bp.membership_page"),
            _link("upgrade-instant", "Upgrade Instantly", "upgrade_instantly_membership", "membership.upgrade_instantly_membership"),
            _link("itc-exchange", "ITC Exchange", "itc_exchange", "main.itc_exchange", "utility.itc_exchange"),
        ),
    ),
    QuickTileSpec(
        slot=3,
        id="musicchain",
        label="MusicChain",
        description="Music & streams",
        endpoints=("musicchain", "main.musicchain"),
        style="Index-Link-Red",
        children=(
            _link("stream", "Stream", "stream", "main.main_stream", "main.stream"),
            _link("musicchain-listen", "Listenings", "musicchain", "main.musicchain"),
            _link("radio", "Radio", "radio", "main.radio"),
            _link("frontpage", "Frontpage", "frontpage", "main.frontpage"),
            _link("welcome", "Welcome", "welcome"),
            _link(
                "start",
                "Start",
                "start",
                "analytics.guest_start",
                params=(("username", "username"),),
            ),
            _link("guide", "Guide", "guide.guide_essence"),
            _link("disclaimer", "Disclaimer", "disclaimer", "main.disclaimer"),
        ),
    ),
    QuickTileSpec(
        slot=4,
        id="library-tracks",
        label="Library & Tracks",
        description="Collection & management",
        endpoints=("library",),
        style="Index-Link-Red",
        children=(
            _link("tracks", "Tracks", "tracks", "track.tracks"),
            _link("playlists", "Playlists", "playlists", "playlists_library", "library_playlists"),
            _link("lia-leaderboard", "LIA Board", "get_lia_leaderboard"),
            _link("favourites", "Favourites", "favourite_recordings", "feed.favourite_recordings"),
            _link(
                "upload",
                "Upload",
                "upload_track",
                params=(("username", "username"),),
            ),
            _link(
                "genres",
                "By Genre",
                "tracks_by_genre",
                params=(("track_id", "track_id"), ("track_genre", "track_genre")),
            ),
            _link(
                "single-track",
                "Single Track",
                "track",
                params=(("track_id", "track_id"), ("track_title", "track_title")),
            ),
            _link("creators", "Creators", "creators", "main.creators", "artists", "main.artists"),
            _link("artists", "Artists", "artists", "main.artists", "track.artists"),
            _link("display-uploads", "Uploads Gallery", "display_upload_tracks"),
            _link(
                "edit-track",
                "Edit Track",
                "edit_track",
                params=(("track_id", "track_id"),),
            ),
        ),
    ),
    QuickTileSpec(
        slot=5,
        id="live",
        label="Live",
        description="Sessions & broadcasts",
        endpoints=("live_session", "live_pages.live_session"),
        style="Index-Link-Red",
        children=(
            _link("live-discovery", "Discovery", "live_session_discovery_new", "live_pages.live_session_discovery_new"),
            _link("live-main", "Main", "live_session_main_new"),
            _link("live-active", "Active", "live_session_active_new", "live_pages.live_session_active_new"),
            _link("live-create", "Create", "live_session_create", "live_pages.live_session_create"),
            _link("live-manage", "Manage", "live_session_manage_new", "live_pages.live_session_manage_new"),
            _link("live-settings", "Settings", "live_session_settings_new", "live_pages.live_session_settings_new"),
            _link("live-analytics", "Analytics", "live_session_analytics_new"),
        ),
    ),
    QuickTileSpec(
        slot=6,
        id="advertising",
        label="Advertising",
        description="Campaigns & rewards",
        endpoints=("advertising", "advertising.advertising"),
        style="Index-Link-Red",
        children=(
            _link("ads-discovery", "Discovery", "advertising_discovery"),
            _link("ads-active", "Active", "advertising_active", params=(("campaign_id", "campaign_id"),)),
            _link("ads-manage", "Manage", "advertising_manage", "advertising.advertising_manage"),
            _link("ads-create", "Create", "advertising_create", "advertising.advertising_create"),
            _link("ads-analytics", "Analytics", "advertising_analytics"),
            _link("ads-settings", "Settings", "advertising_settings", "advertising.advertising_settings"),
            _link("ads-exchange", "AIA Exchange", "advertising_exchange", "advertising.advertising_exchange", "utility.advertising_exchange"),
        ),
    ),
    QuickTileSpec(
        slot=7,
        id="spotlight",
        label="Spotlight",
        description="Discovery & rankings",
        endpoints=("feed", "feed.feed"),
        style="Index-Link-Red",
        children=(
            _link("charts", "Charts", "charts.charts", "charts"),
            _link("recommendation", "Recommendation", "recommendation", "feed.recommendation"),
            _link("personalized", "Personalized", "personalized"),
            _link("top-tracks", "Top Tracks", "get_top_tracks"),
            _link("highest-valuable", "Highest-Valuable", "highest_valuable_tracks", "feed.highest_valuable_tracks"),
            _link("most-wanted", "Most-Wanted", "most_wanted", "feed.most_wanted"),
            _link("top-chainers", "Top Chainers", "top_chainers", "main.top_chainers"),
            _link("ranking-artists", "Top Artists", "ranking.top_artists"),
            _link("ranking-earners", "Top Earners", "ranking.top_earners"),
            _link("ranking-rising", "Rising Artists", "ranking.rising_artists"),
            _link("who-to-follow", "Who to Follow", "whotofollow.whotofollow"),
            _link("stalk-hub", "Stalk Hub", "stalk_bp.hub"),
            _link("gifts", "Gifts", "gift.received_gifts", "gift.send_gift"),
            _link("search", "Search", "search", "main.search"),
        ),
    ),
    QuickTileSpec(
        slot=8,
        id="blockchains",
        label="Blockchains",
        description="Chain overview & explorer",
        endpoints=("I3lockchain_view", "i3lockchain.I3lockchain_view", "blockchain_overview"),
        children=(
            _link("blockchain-overview", "Overview", "blockchain_overview"),
            _link("i3lockchain", "I3lockChain", "I3lockchain_view", "i3lockchain.I3lockchain_view"),
            _link("track-blockchain", "Track-Blockchain", "track_blockchain", "trackblockchain.track_blockchain"),
            _link("user-chain", "User-Chain", "user_chain", "userchain.user_chain"),
            _link("proof-explorer", "Proof Explorer", "proof_explorer", "proof_explorer.index"),
            _link("cfcm-matrix", "CFCM Matrix", "proof_explorer.cfcm_matrix"),
            _link("itc-epoch", "ITC Epoch", "itc_epoch.dashboard", "itc_epoch.index", "create_itc_epoch", "itc_epoch.create_epoch"),
            _link("birth-certs", "Birth Certs", "economic_history.birth_certificates_gallery"),
            _link("inclusion-proof", "Inclusion Proof", "economic_history.inclusion_proof_explorer_page"),
            _link("settlements", "Settlements", "economic_history.settlements_gallery"),
            _link("causal-mesh", "Causal Mesh", "utility.causal_mesh"),
            _link("i3-users", "I3 Users", "i3.users"),
            _link("seed-node", "Seed Node", "seed_node.seed_a_node_page", "seed_node.referral_grants_page"),
            _link("pentapool", "PentaPool", "pentapool_status"),
        ),
    ),
    QuickTileSpec(
        slot=9,
        id="analytics",
        label="Analytics",
        description="Insights, stats & matrix",
        endpoints=("start", "analytics.analytics_dashboard"),
        param_from_context=(("username", "username"),),
        style="Index-Link-Red",
        children=(
            _link(
                "analytics-normal",
                "Normal",
                "start",
                "analytics.analytics_dashboard",
                params=(("username", "username"),),
            ),
            _link("insights", "Insights", "insights", "insights.insights"),
            _link("insights-diary", "Diary", "insights_diary"),
            _link("insights-listening", "Listening", "insights_listening"),
            _link(
                "uploaded-tracks",
                "Uploaded",
                "uploaded_tracks",
                params=(("username", "username"), ("track_id", "track_id")),
            ),
            _link(
                "tinteractions",
                "TInteractions",
                "TInteractions",
                params=(("user_id", "user_id"), ("username", "username"), ("track_id", "track_id")),
            ),
            _link(
                "pinteractions",
                "PInteractions",
                "PInteractions",
                params=(("user_id", "user_id"), ("username", "username")),
            ),
            _link(
                "sinteractions",
                "SInteractions",
                "SInteractions",
                params=(("user_id", "user_id"),),
            ),
            _link(
                "track-listenings",
                "Listenings",
                "user_track_listenings",
                params=(("username", "username"), ("track_id", "track_id")),
            ),
            _link(
                "track-likenings",
                "Likenings",
                "user_track_likenings",
                params=(("username", "username"), ("track_id", "track_id")),
            ),
            _link(
                "track-boostings",
                "Boostings",
                "user_track_boostings",
                params=(("username", "username"), ("track_id", "track_id")),
            ),
            _link(
                "resources-breakdown",
                "Resources Breakdown",
                "track_resources_breakdown",
                params=(("username", "username"), ("track_id", "track_id")),
            ),
            _link("effectificienty", "Effectificienty", "effectificienty.effectificienty", "effectificienty"),
            _link("effectivity", "Effectivity", "effectivity.effectivity"),
            _link("efficienz", "Efficienz", "efficienz.efficienz"),
            _link(
                "membership-evolution",
                "Evolution",
                "private_membership_evolution",
                params=(("username", "username"),),
            ),
        ),
    ),
    QuickTileSpec(
        slot=10,
        id="kai",
        label="KAI",
        description="AI & agents district",
        endpoints=("ki_district.district_home",),
        children=(
            _link("kai-district", "KI District", "ki_district.district_home"),
            _link("kai-theater", "Theater", "ki_district.theater"),
            _link("kai-motion", "Motion Studio", "ki_district.motion_studio"),
            _link("kai-canvas", "Canvas Studio", "ki_district.canvas_studio"),
            _link("kai-search", "KI Search", "search", "main.search", "ki_search.ki_search_home", "ki_search"),
        ),
    ),
    QuickTileSpec(
        slot=11,
        id="i3ank",
        label="I3ank",
        description="Platform economy & balances",
        endpoints=("i3ank.i3ank_page", "i3ank"),
        children=(
            _link("fuel", "FUEL", "musicchainfuel", "main.musicchainfuel"),
            _link("gas", "GAS", "musicchaingas", "main.musicchaingas"),
            _link("itc", "ITC", "musicchainitc"),
            _link("mccc", "McCC", "mccc.mccc", "mccc"),
            _link("i3-balances", "iThree Balances", "musicchainiThree", "main.musicchainiThree"),
            _link("economics", "Economics Hub", "economics_page", "economics.hub", "economics"),
            _link("my-economics", "My Economics", "my_economics"),
            _link("protocol-twin", "Protocol Twin", "economic_history.protocol_twin_page"),
        ),
    ),
    QuickTileSpec(
        slot=12,
        id="system",
        label="System",
        description="Tools, docs & policies",
        endpoints=("settings", "settings.settings"),
        children=(
            _link("settings", "Settings", "settings", "settings.settings"),
            _link("more", "More", "more.more", "more"),
            _link("guide-docs", "Guide", "guide.guide_essence"),
            _link("mobile-app", "Mobile App", "mobile_app.landing"),
            _link("test-pilot", "Test Pilot", "test_pilot.test_pilot_page"),
            _link("scoreboard", "Score Board", "in_depth_score_board", "main.in_depth_score_board"),
            _link("chain-scoreboard", "Chain Scoreboard", "blockchain_scoreboard"),
            _link("whitepaper", "Whitepaper", "iThree", "main.iThree", "whitepaper"),
            _link("support", "Support", "support.support", "support"),
            _link("faqs", "FAQ's", "faqs.faqs", "faqs"),
            _link("tac", "TAC", "tac.tac", "tac"),
            _link("dataprivacy", "Privacy", "dataprivacy.dataprivacy", "dataprivacy"),
            _link("cookies", "Cookies", "cookies.cookies", "cookies"),
            _link("impressum", "Impressum", "impressum.impressum", "impressum"),
            _link("aboutus", "About Us", "aboutus.aboutus", "aboutus"),
            _link("blog", "Blog", "blog.blog", "blog"),
            _link("bug-report", "Bug Report", "report_bug", "main.report_bug"),
            _link("discord", "Discord", "discord", "main.discord"),
            _link("backpage", "Backpage", "backpage.backpage", "backpage"),
        ),
    ),
    QuickTileSpec(
        slot=13,
        id="profile",
        label="Profile",
        description="Identity, account & activity",
        endpoints=("user", "user.user_profile", "start"),
        param_from_context=(
            ("username", "username"),
            ("user_id", "user_id"),
            ("track_id", "track_id"),
        ),
        style="Index-Link-Red",
        children=(
            _link("profile-info", "Profile info", "profile_information", "profile.profile_information"),
            _link("profile-settings", "Profile Settings", "profilesettings"),
            _link("creator-identity", "Creator Identity", "creator_identity_settings"),
            _link("telegram-verify", "Telegram", "telegram_verification.telegram_settings"),
            _link("notifications", "Notifications", "notifications", "notifications.notifications"),
            _link("notif-settings", "Notif Settings", "notifications.notification_settings"),
            _link("biography", "Biography", "biography", "profile.biography"),
            _link("profile-picture", "Profile Picture", "upload_profile_picture_page"),
            _link("banner-picture", "Banner Picture", "upload_background_picture_page"),
            _link("change-email", "Email", "change_email"),
            _link("change-password", "Password", "change_password", "profile.change_password"),
            _link("enable-2fa", "2FA", "enable_2fa", "profile.enable_2fa"),
            _link("phone", "Phone", "change_phone", "add_phone", "verify_phone"),
            _link("followings", "Followings", "get_user_followings", params=(("user_id", "user_id"),)),
            _link("followers", "Followers", "get_user_followers", params=(("user_id", "user_id"),)),
            _link("user-listenings", "Listenings", "user_listenings", params=(("username", "username"),)),
            _link("user-listeneds", "Listeneds", "user_listeneds", params=(("username", "username"),)),
            _link("user-likenings", "Likenings", "tracklikenings", params=(("username", "username"),)),
            _link("user-liked", "Liked", "likedtracks", params=(("username", "username"),)),
            _link("user-boostings", "Boostings", "boostings", params=(("username", "username"),)),
            _link("user-boosted", "Boosted", "boosted", params=(("username", "username"),)),
            _link("user-trackfollowings", "Track Followings", "trackfollowings", params=(("username", "username"),)),
            _link("user-trackfollowed", "Track Followed", "trackfollowed", params=(("username", "username"),)),
            _link("user-downloads", "Downloads", "downloadings", params=(("username", "username"),)),
            _link("user-downloaded", "Downloaded", "downloaded", params=(("username", "username"),)),
            _link("user-comments", "Comments", "commentings", params=(("username", "username"),)),
            _link("user-commented", "Commented", "commented", params=(("username", "username"),)),
            _link("login", "Login", "login", "auth.login"),
            _link("signup", "SignUp", "signup", "auth.signup"),
            _link("logout", "LogOut", "logout", "logout_bp.logout"),
        ),
    ),
    QuickTileSpec(
        slot=14,
        id="ix3",
        label="ix3",
        description="Smart contracts & flow",
        endpoints=("ix3_bp.ix3",),
        style="Index-Link-Green",
        children=(
            _link("ix3-overview", "Overview", "ix3_bp.ix3", style="Index-Link-Green"),
            _link("ix3-contracts", "Contracts", "ix3_bp.ix3_contracts", style="Index-Link-Green"),
            _link("ix3-flow", "Flow", "ix3_bp.ix3_flow", style="Index-Link-Green"),
            _link("ix3-ascend", "Ascend", "ix3_bp.ix3_ascend", style="Index-Link-Green"),
            _link("ix3-trade", "Trade", "ix3_bp.musicchain_trade", style="Index-Link-Green"),
        ),
    ),
    QuickTileSpec(
        slot=15,
        id="on-chain",
        label="On-Chain",
        description="On-chain activity & state",
        endpoints=("on_chain_bp.on_chain",),
        style="Index-Link-Purple",
        children=(
            _link("onchain-main", "Main", "on_chain_bp.on_chain", style="Index-Link-Purple"),
            _link("onchain-chunks", "Chunks", "on_chain_bp.on_chain_chunks", style="Index-Link-Purple"),
            _link("onchain-contracts", "Contracts", "on_chain_bp.on_chain_contracts", style="Index-Link-Purple"),
            _link("onchain-exchanges", "Exchanges", "on_chain_bp.on_chain_exchanges", style="Index-Link-Purple"),
            _link("onchain-trades", "Trades", "on_chain_bp.on_chain_musicchain_trades", style="Index-Link-Purple"),
            _link("onchain-itc-impact", "ITC Impact", "on_chain_bp.on_chain_itc_impact", style="Index-Link-Purple"),
            _link("onchain-upgrades", "Upgrades", "on_chain_bp.on_chain_upgrades", style="Index-Link-Purple"),
            _link("onchain-governance", "Governance", "on_chain_bp.on_chain_governance", style="Index-Link-Purple"),
            _link("onchain-nodes", "Nodes", "on_chain_bp.on_chain_nodes", style="Index-Link-Purple"),
        ),
    ),
)

QUICK_HUB_COLUMNS = 3
QUICK_HUB_ROWS = 5


def hub_context(
    user: Any = None,
    track: Any = None,
    advertising_featured_campaign_id: Any = None,
) -> Dict[str, Any]:
    username = getattr(user, "username", None) or "guest"
    user_id = getattr(user, "id", None)
    if user_id is None:
        user_id = 0
    track_id = getattr(track, "id", None) or 0
    track_title = getattr(track, "title", None) or "musicchain"
    track_genre = getattr(track, "genre", None) or "all"
    return {
        "username": username,
        "user_id": user_id,
        "track_id": track_id,
        "track_title": str(track_title).replace(" ", "+"),
        "track_genre": str(track_genre).replace(" ", "+"),
        "campaign_id": advertising_featured_campaign_id or 1,
        "authenticated": bool(user) and username != "guest",
    }


def _kwargs_for(spec: QuickLinkSpec | QuickTileSpec, ctx: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    for required in spec.requires:
        if not ctx.get(required):
            return None
    kwargs: Dict[str, Any] = {}
    for param, source in spec.param_from_context:
        value = ctx.get(source)
        if value in (None, ""):
            return None
        kwargs[param] = value
    return kwargs


def resolve_url(
    endpoints: Sequence[str],
    kwargs: Mapping[str, Any],
    url_for: Optional[UrlBuilder] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Return (url, matched_endpoint). Never invents a path."""
    builder = url_for
    if builder is None:
        try:
            from flask import url_for as flask_url_for

            builder = flask_url_for
        except Exception:
            return None, None

    def _try(builder_fn: UrlBuilder, endpoint: str) -> Optional[str]:
        try:
            return builder_fn(endpoint, **kwargs)
        except Exception:
            if kwargs:
                try:
                    return builder_fn(endpoint)
                except Exception:
                    return None
            return None

    candidates: List[str] = []
    seen = set()
    for endpoint in endpoints:
        if endpoint and endpoint not in seen:
            seen.add(endpoint)
            candidates.append(endpoint)

    try:
        from application.legacy_routing import (
            ECONOMY_HARD_PATHS,
            LEGACY_ENDPOINT_MAP,
            NAV_HARD_FALLBACKS,
        )
    except Exception:
        LEGACY_ENDPOINT_MAP = {}
        NAV_HARD_FALLBACKS = {}
        ECONOMY_HARD_PATHS = {}

    for endpoint in list(candidates):
        mapped = LEGACY_ENDPOINT_MAP.get(endpoint)
        if mapped and mapped not in seen:
            seen.add(mapped)
            candidates.append(mapped)

    for endpoint in candidates:
        href = _try(builder, endpoint)
        if href:
            return href, endpoint

    for endpoint in candidates:
        hard = NAV_HARD_FALLBACKS.get(endpoint) or ECONOMY_HARD_PATHS.get(endpoint)
        if hard:
            return hard, endpoint

    return None, None


def _render_link(
    spec: QuickLinkSpec,
    ctx: Mapping[str, Any],
    url_for: Optional[UrlBuilder],
) -> Dict[str, Any]:
    kwargs = _kwargs_for(spec, ctx)
    href = None
    matched = None
    if kwargs is not None:
        href, matched = resolve_url(spec.endpoints, kwargs, url_for=url_for)
    return {
        "id": spec.id,
        "label": spec.label,
        "description": spec.description,
        "style": spec.style,
        "href": href,
        "endpoint": matched,
        "available": bool(href),
    }


def _render_tile(
    spec: QuickTileSpec,
    ctx: Mapping[str, Any],
    url_for: Optional[UrlBuilder],
) -> Dict[str, Any]:
    kwargs = _kwargs_for(spec, ctx) or {}
    href, matched = resolve_url(spec.endpoints, kwargs, url_for=url_for)
    if href is None and spec.id == "profile" and not ctx.get("authenticated"):
        href, matched = resolve_url(("start",), {"username": "guest"}, url_for=url_for)
    children = [_render_link(child, ctx, url_for) for child in spec.children]
    row = ((spec.slot - 1) // QUICK_HUB_COLUMNS) + 1
    col = ((spec.slot - 1) % QUICK_HUB_COLUMNS) + 1
    return {
        "slot": spec.slot,
        "id": spec.id,
        "label": spec.label,
        "description": spec.description,
        "style": spec.style,
        "href": href,
        "endpoint": matched,
        "available": bool(href),
        "row": row,
        "col": col,
        "children": children,
    }


def build_quick_hub(
    user: Any = None,
    track: Any = None,
    advertising_featured_campaign_id: Any = None,
    url_for: Optional[UrlBuilder] = None,
    tiles: Sequence[QuickTileSpec] = QUICK_HUB_TILES,
) -> Dict[str, Any]:
    ctx = hub_context(
        user=user,
        track=track,
        advertising_featured_campaign_id=advertising_featured_campaign_id,
    )
    rendered = [_render_tile(spec, ctx, url_for) for spec in tiles]
    return {
        "schema": "quick_hub_v1",
        "title": "⚡ Quick ⚡",
        "columns": QUICK_HUB_COLUMNS,
        "rows": QUICK_HUB_ROWS,
        "count": len(rendered),
        "tiles": rendered,
        "context": ctx,
    }


def tile_ids(tiles: Iterable[QuickTileSpec] = QUICK_HUB_TILES) -> List[str]:
    return [spec.id for spec in tiles]


def safe_build_quick_hub(**kwargs: Any) -> Dict[str, Any]:
    try:
        return build_quick_hub(**kwargs)
    except Exception:
        return {
            "schema": "quick_hub_v1",
            "title": "⚡ Quick ⚡",
            "columns": QUICK_HUB_COLUMNS,
            "rows": QUICK_HUB_ROWS,
            "count": 0,
            "tiles": [],
            "context": {},
        }
