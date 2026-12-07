"""
Legacy endpoint reconciliation — maps monolith template vocabulary to blueprint routes.

Layer 3 (UI) still speaks old endpoint names; Layer 2 (Flask) uses modular blueprints.
This module is the translation dictionary between them.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from werkzeug.routing import BuildError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Explicit legacy → canonical endpoint map (highest priority)
# ---------------------------------------------------------------------------

LEGACY_ENDPOINT_MAP: Dict[str, str] = {
    # --- Core navigation ---
    "index": "main.index",
    "index_new": "main.index_new",
    "home": "main.home",
    "dashboard": "main.dashboard",
    "dashboard_live": "main.dashboard_live",
    "get_live_metrics_global": "main.get_live_metrics_global",
    "frontpage": "main.frontpage",
    "welcome": "main.welcome_panel_clean_new",
    "search": "search",
    "discord": "main.discord",
    "personalized": "main.personalized",
    "in_depth_score_board": "main.in_depth_score_board",
    "musicchain": "main.musicchain",
    "musicchainfuel": "main.musicchainfuel",
    "musicchaingas": "main.musicchaingas",
    "musicchainitc": "main.musicchainitc",
    "itc_exchange": "utility.itc_exchange",
    "gift.received_gifts": "gift.received_gifts",
    "gift.sent_gifts": "gift.sent_gifts",
    "gift.send_gift": "gift.send_gift",
    "stalk_bp.hub": "stalk_bp.hub",
    "stalk_bp.favorites_hub": "stalk_bp.favorites_hub",
    "stalk_bp.following_hub": "stalk_bp.following_hub",
    "stalk_bp.follow_relations": "stalk_bp.follow_relations",
    "itc_epoch_dashboard": "itc_epoch.dashboard",
    "itc_epoch_epochs": "itc_epoch.epochs",
    "itc_epoch_visual": "itc_epoch.visual_dashboard",
    "stream": "main.main_stream",
    # --- Auth ---
    "login": "auth.login",
    "signup": "auth.signup",
    "logout": "auth.logout",
    "change_password": "auth.change_password",
    "change_email": "auth.change_email",
    "forgot_password": "auth.forgot_password",
    "resend_verification": "auth.resend_verification",
    # --- More / settings / economy ---
    "more": "more.more",
    "more.more": "more.more",
    "membership": "membership.membership_page",
    "cash": "cash_claim.cash_page",
    "cash_claim": "cash_claim.cash_claim",
    "shop": "shop.shop",
    "purchases": "remaining.purchases",
    "purchase_history": "remaining.purchases",
    "trading": "trading.trading_market",
    "trading_market": "trading.trading_market",
    "crypto.trading_market": "trading.trading_market",
    # --- Advertising ---
    "advertising": "advertising.advertising",
    "advertising_discovery": "advertising.advertising_discovery",
    "advertising_manage": "advertising.advertising_manage",
    "advertising_create": "advertising.advertising_create",
    "create_advertising_campaign": "advertising.create_advertising_campaign",
    "advertising_settings": "advertising.advertising_settings",
    "advertising_exchange": "advertising.advertising_exchange",
    "advertising_active": "advertising.advertising_active",
    "record_ad_view": "ad_interactions.record_ad_view",
    "rate_campaign": "ad_interactions.rate_campaign",
    # --- User / profile ---
    "user": "user.user_profile",
    "start": "start.start",
    "user_listenings": "user.user_listenings",
    "user_listeneds": "user.user_listeneds",
    "user_track_listenings": "user.user_track_listenings",
    "user_track_followings": "user.user_track_followings",
    "user_track_likenings": "user.user_track_likenings",
    "user_track_boostings": "user.user_track_boostings",
    "user_track_downloadings": "user.user_track_downloadings",
    "user_track_commentings": "user.user_track_commentings",
    "track_resources_breakdown": "user.track_resources_breakdown",
    "biography": "profile.biography",
    "profile_information": "profile.profile_information",
    "creator_identity_settings": "profile.creator_identity_settings",
    "uploaded_tracks": "profile.uploaded_tracks",
    "upload_profile_picture_page": "user.upload_profile_picture_page",
    "upload_background_picture_page": "user.upload_background_picture_page",
    "upload_profile_picture": "remaining.upload_profile_picture",
    "upload_background_picture": "remaining.upload_background_picture",
    "test_pilot": "test_pilot.test_pilot_page",
    # --- Profile interaction lists (legacy_profile blueprint) ---
    "trackfollowings": "legacy_profile.trackfollowings",
    "trackfollowed": "legacy_profile.trackfollowed",
    "following_tracks": "legacy_profile.following_tracks",
    "followed_tracks": "legacy_profile.followed_tracks",
    "boostings": "legacy_profile.boostings",
    "boosted": "legacy_profile.boosted",
    "downloadings": "legacy_profile.downloadings",
    "downloaded": "legacy_profile.downloaded",
    "commentings": "legacy_profile.commentings",
    "commented": "legacy_profile.commented",
    "tracklikenings": "legacy_profile.tracklikenings",
    "likedtracks": "legacy_profile.likedtracks",
    "specifictracks": "legacy_profile.specifictracks",
    # --- Track / library ---
    "library": "library",
    "track": "track.track",
    "tracks": "track.tracks",
    "show_tracks": "track.tracks",
    "tracks_by_genre": "track.tracks_by_genre",
    "favourite_recordings": "feed.favourite_recordings",
    "artists": "track.artists",
    "playlists": "feed.playlists",
    "charts": "charts.charts",
    "charts.charts": "charts.charts",
    "descriptions": "track.descriptions",
    "convert_video_to_mp3": "remaining.convert_video_to_mp3",
    "serve_file": "serve_file",
    "edit_track": "remaining.edit_track",
    "upload_track": "upload_track",
    "boost_track": "track_interactions.boost_track",
    "like_track": "track_interactions.like_track",
    "follow_track": "track_interactions.follow_track",
    "track-follow": "track_interactions.follow_track",
    "track_follow": "track_interactions.follow_track",
    "unfollow_track": "track_interactions.unfollow_track",
    "download_file": "track_interactions.download_track_by_filename",
    "favourite": "track.favourite_track",
    # --- Feed / discovery ---
    "feed": "feed.feed",
    "feed_temps": "feed.feed_temps",
    "highest_valuable_tracks": "feed.highest_valuable_tracks",
    "most_wanted": "feed.most_wanted",
    "top_chainers": "feed.top_chainers",
    "recommendation": "feed.recommendation",
    # --- Live ---
    "live_session": "live_pages.live_session",
    "live_session_view": "live_pages.live_session_view",
    "live_session_create": "live_pages.live_session_create",
    "live_session_create_new": "live_pages.live_session_create_new",
    "live_session_manage_new": "live_pages.live_session_manage_new",
    "live_session_discovery_new": "live_pages.live_session_discovery_new",
    "live_session_active_new": "live_pages.live_session_active_new",
    "live_session_settings_new": "live_pages.live_session_settings_new",
    "live_session_end": "live_pages.live_session_end",
    "live_session_end_broadcast": "live_pages.live_session_end_broadcast",
    "live_session_send_gift": "live_pages.live_session_send_gift",
    "live_session_sia": "live_pages.live_session_sia",
    "api_live_session_interact": "live_session_api.api_live_session_interact",
    "live_session_host": "live_pages.live_session_host",
    "live_session_redirect": "live_pages.live_session_redirect",
    "live_session_chat": "live_pages.live_session_chat",
    "live_session_media": "live_pages.live_session_media",
    # --- Analytics ---
    "general_analytics": "analytics.general_analytics",
    "analytics.general_analytics": "analytics.general_analytics",
    "analytics.uploaded_tracks_analytics": "analytics.uploaded_tracks_analytics",
    "analytics.tias_analytics": "analytics.tias_analytics",
    "analytics.pias_analytics": "analytics.pias_analytics",
    "analytics.sias_analytics": "analytics.sias_analytics",
    "analytics.aias_analytics": "analytics.aias_analytics",
    "PInteractions": "analytics_user.PInteractions",
    "SInteractions": "analytics_user.SInteractions",
    "TInteractions": "analytics_user.TInteractions",
    "advertising_analytics": "analytics_user.advertising_analytics",
    "total_track_tinteraction_resources": "analytics_user.total_track_tinteraction_resources",
    "user_tinteraction_listened": "analytics_user.user_tinteraction_listened",
    "user_tinteraction_liked": "analytics_user.user_tinteraction_liked",
    "user_tinteraction_boosted": "analytics_user.user_tinteraction_boosted",
    "user_tinteraction_track_followed": "analytics_user.user_tinteraction_track_followed",
    "user_tinteraction_downloaded": "analytics_user.user_tinteraction_downloaded",
    "user_tinteraction_commented": "analytics_user.user_tinteraction_commented",
    # --- Scoreboard ---
    "blockchain_scoreboard": "scoreboard.blockchain_scoreboard",
    "proof_explorer": "proof_explorer.index",
    # --- Insights ---
    "insights": "insights.insights",
    "insights_diary": "insights.insights_diary",
    # --- Legacy blueprint files (dotted names used in base.html) ---
    "attention.attention": "attention.attention",
    "more": "more.more",
    "more.more": "more.more",
    "blog": "blog.blog",
    "blog.blog": "blog.blog",
    "copyright": "copyright.copyright",
    "copyright.copyright": "copyright.copyright",
    "creators": "creators.creators",
    "creators.creators": "creators.creators",
    "dapp": "dapp.dapp",
    "dapp.dapp": "dapp.dapp",
    "development": "development.development",
    "development.development": "development.development",
    "support": "support.support",
    "support.support": "support.support",
    "mccc": "mccc.mccc",
    "mccc.mccc": "mccc.mccc",
    "report_bug": "utils.report_bug",
    "feature_request": "utils.feature_request",
    "me3r.me3r_overview": "me3r.me3r_overview",
    # --- Notifications ---
    "notifications": "notifications.notifications",
    "notification_settings": "notifications.notification_settings",
    "notifications.notification_settings": "notifications.notification_settings",
    # --- I³ Guide ---
    "guide": "guide.guide_essence",
    "guide.guide_essence": "guide.guide_essence",
    # --- Notification settings ---
    "notifications_settings": "notifications.notification_settings",
    # --- Misc legacy pages ---
    "wallet": "remaining.wallet",
    "track_blockchain": "trackblockchain.track_blockchain",
    "trackblockchain.track_blockchain_history": "trackblockchain.track_blockchain_history",
    "track_blockchain_history": "trackblockchain.track_blockchain_history",
    "user_chain": "userchain.user_chain",
    "live_313_terminal": "live_313.live_313_terminal",
    "live_313_matrix": "live_313.live_313_matrix",
    "live_313_chronicle": "live_313.live_313_chronicle",
    "neural_economy_page": "neural_economy.neural_economy_page",
    "top_tracks": "charts.get_top_tracks",
    "top_tracks_playtime": "charts.get_top_tracks_by_playtime",
    "top_tracks_engagement": "charts.get_top_tracks_by_engagement",
    "top_tracks_mccc_value": "charts.top_tracks_mccc_value",
    "I3lockchain_view": "i3lockchain.I3lockchain_view",
    "aboutus": "aboutus.aboutus",
    "aboutus.aboutus": "aboutus.aboutus",
    "cookies": "cookies.cookies",
    "cookies.cookies": "cookies.cookies",
    "dataprivacy": "dataprivacy.dataprivacy",
    "dataprivacy.dataprivacy": "dataprivacy.dataprivacy",
    "faqs": "faqs.faqs",
    "faqs.faqs": "faqs.faqs",
    "impressum": "impressum.impressum",
    "impressum.impressum": "impressum.impressum",
    "tac": "tac.tac",
    "tac.tac": "tac.tac",
    "disclaimer": "remaining.disclaimer",
    "iThree": "main.iThree",
    "whitepaper": "main.whitepaper",
    "musicchainiThree": "main.musicchainiThree",
    "on_chain_bp.on_chain": "on_chain_bp.on_chain",
    "on_chain_bp.on_chain_chunks": "on_chain_bp.on_chain_chunks",
    "on_chain_bp.on_chain_contracts": "on_chain_bp.on_chain_contracts",
    "on_chain_bp.on_chain_exchanges": "on_chain_bp.on_chain_exchanges",
    "on_chain_bp.on_chain_governance": "on_chain_bp.on_chain_governance",
    "on_chain_bp.on_chain_nodes": "on_chain_bp.on_chain_nodes",
    "ix3_bp.ix3": "ix3_bp.ix3",
    "ix3_bp.ix3_contracts": "ix3_bp.ix3_contracts",
    "ix3_bp.ix3_flow": "ix3_bp.ix3_flow",
    "ix3_bp.ix3_ascend": "ix3_bp.ix3_ascend",
    "ix3_bp.musicchain_trade": "ix3_bp.musicchain_trade",
    "i3ank": "i3ank.i3ank_page",
    "i3ank.i3ank_page": "i3ank.i3ank_page",
    "blockchain_overview": "blockchain_overview",
    "ki_district.district_home": "ki_district.district_home",
    "ki_district.theater": "ki_district.theater",
    "effectificienty.effectificienty": "effectificienty.effectificienty",
    "effectificienty": "effectificienty.effectificienty",
    "backpage.backpage": "backpage.backpage",
    # --- Settings hub (More menu + profile settings pages) ---
    "settings": "settings.settings",
    "settings.settings": "settings.settings",
    "enable_2fa": "settings.enable_2fa",
    "delete_account": "remaining.delete_account",
    "delete_account_page": "remaining.delete_account_page",
}

# When auto-resolving ambiguous short names, prefer these blueprint prefixes.
BLUEPRINT_PRIORITY: Tuple[str, ...] = (
    "main",
    "user",
    "feed",
    "track",
    "charts",
    "auth",
    "profile",
    "membership",
    "cash_claim",
    "shop",
    "trading",
    "advertising",
    "live_pages",
    "analytics",
    "analytics_user",
    "scoreboard",
    "insights",
    "effectificienty",
    "settings",
    "remaining",
    "legacy_profile",
    "start",
    "upload_track",
    "track_interactions",
    "interactions",
    "frontpage",
)

# Legacy URL paths that differ from blueprint paths (same view, old path).
LEGACY_ROUTE_ALIASES: List[Tuple[str, str, str]] = [
    # (rule, canonical_endpoint, legacy_endpoint)
    ("/track/<int:track_id>/<path:track_title>", "track.track", "track"),
    ("/tracks/<track_genre>/<int:track_id>", "track.tracks_by_genre", "tracks_by_genre"),
    ("/artists/", "track.artists", "artists"),
    ("/track/<int:track_id>/descriptions", "track.descriptions", "descriptions"),
    ("/charts/", "charts.charts", "charts"),
    ("/favourite", "track.favourite_track", "favourite"),
    ("/pinteraction/<string:interaction_type>/<int:user_id>", "profile_interactions.pinteraction_user_route", "pinteraction"),
    ("/pinteraction/<string:interaction_type>", "profile_interactions.pinteraction_user_route", "pinteraction_no_user"),
    ("/follow_user/<int:followed_id>", "profile_interactions.follow_user_route", "follow_user"),
    ("/user/<username>", "user.user_profile", "user"),
    ("/user/<username>/start", "start.start", "start"),
    ("/insights/diary", "insights.insights_diary", "insights_diary"),
    ("/disclaimer", "remaining.disclaimer", "disclaimer"),
    ("/live-session/", "live_pages.live_session", "live_session_legacy_path"),
    # Advertising monolith root paths (outside /advertising prefix)
    ("/advertising-discovery", "advertising.advertising_discovery", "advertising_discovery"),
    ("/advertising-active/<int:campaign_id>", "advertising.advertising_active", "advertising_active_legacy"),
    ("/advertising-settings", "advertising.advertising_settings", "advertising_settings_legacy"),
    ("/advertising-create", "advertising.advertising_create", "advertising_create_legacy"),
    ("/advertising-manage", "advertising.advertising_manage", "advertising_manage_legacy"),
    ("/advertising-exchange", "advertising.advertising_exchange", "advertising_exchange_legacy"),
    # Live session monolith paths
    ("/live_session_active", "live_pages.live_session_active_new", "live_session_active_legacy"),
    ("/live_session_settings", "live_pages.live_session_settings_new", "live_session_settings_legacy"),
    ("/live-session/<int:session_id>/end", "live_pages.live_session_end", "live_session_end_legacy"),
    ("/live-session/create", "live_pages.live_session_create", "live_session_create_legacy"),
    # Trading monolith root paths (outside /trading prefix)
    ("/trading-market", "trading.trading_market", "trading_market_legacy_path"),
    ("/trading_market", "trading.trading_market", "trading_market_underscore"),
    # Membership monolith root path (outside /membership blueprint prefix)
    ("/membership", "membership.membership_page", "membership_legacy_path"),
    # Profile media upload pages (monolith root paths)
    ("/upload-profile-picture-page", "user.upload_profile_picture_page", "upload_profile_picture_page_legacy"),
    ("/upload-background-picture-page", "user.upload_background_picture_page", "upload_background_picture_page_legacy"),
]

# Nav endpoints that must never soft-fallback to index when blueprint wiring is stale.
ECONOMY_HARD_PATHS: Dict[str, str] = {
    "membership": "/membership/",
    "cash": "/cash/",
    "cash_claim": "/cash/",
    "shop": "/shop/",
    "test_pilot": "/test-pilot",
    "test_pilot.test_pilot_page": "/test-pilot",
    "mobile_app.landing": "/app",
    "mobile_app.open_app": "/app/open",
    "mobile_app.download_android": "/app/download/android",
}

# Last-resort paths when endpoint aliases are missing (e.g. main blueprint import failed).
NAV_HARD_FALLBACKS: Dict[str, str] = {
    "index": "/index",
    "index_new": "/index_new",
    "home": "/",
    "main.index": "/index",
    "main.index_new": "/index_new",
    "main.home": "/",
    "dashboard": "/dashboard",
    "main.dashboard": "/dashboard",
    "dashboard_live": "/dashboard/live",
    "main.dashboard_live": "/dashboard/live",
    "i3ank": "/i3ank/",
    "i3ank.i3ank_page": "/i3ank/",
    "ix3_bp.ix3": "/ix3_sc_tunnel/",
    "ix3_bp.ix3_contracts": "/ix3_sc_tunnel/contracts",
    "ix3_bp.ix3_flow": "/ix3_sc_tunnel/flow",
    "ix3_bp.ix3_ascend": "/ix3_sc_tunnel/ascend",
    "ix3_bp.musicchain_trade": "/ix3_sc_tunnel/musicchain-trade",
    "on_chain_bp.on_chain": "/on_chain/",
    "I3lockchain_view": "/I3lockchain",
    "i3lockchain.I3lockchain_view": "/I3lockchain",
    "ki_district.district_home": "/ki-musicchain-district/district-home/",
    "more": "/more/",
    "more.more": "/more/",
    "live_313_matrix": "/live-313/matrix",
    "live_313.live_313_matrix": "/live-313/matrix",
    "live_313.live_313_terminal": "/live-313",
    "live_313.live_313_chronicle": "/live-313/chronicle",
    "live_313_terminal": "/live-313",
    "live_313_chronicle": "/live-313/chronicle",
    "proof_explorer": "/proof-explorer/",
    "proof_explorer.index": "/proof-explorer/",
    "iThree": "/iThree",
    "main.iThree": "/iThree",
    "whitepaper": "/whitepaper",
    "main.whitepaper": "/whitepaper",
    "track_blockchain": "/track-blockchain",
    "trackblockchain.track_blockchain": "/trackblockchain/",
    "trackblockchain.track_blockchain_history": "/trackblockchain/history",
    "track_blockchain_history": "/trackblockchain/history",
    "track_blockchain_data": "/track-blockchain-data",
    "trackblockchain.track_blockchain_data": "/track-blockchain-data",
    "guide": "/guide/",
    "guide.guide_essence": "/guide/",
    "notifications_settings": "/notifications/settings/",
    "notifications.notification_settings": "/settings/notifications/",
}

# Settings hub links — must not 500 when a blueprint alias is missing on partial deploy.
SETTINGS_HARD_FALLBACKS: Dict[str, str] = {
    "settings": "/settings/",
    "settings.settings": "/settings/",
    "remaining.settings": "/settings",
    "creator_identity_settings": "/user/settings/creator-identity",
    "profile.creator_identity_settings": "/user/settings/creator-identity",
    "profile_information": "/user/profile_information",
    "profile.profile_information": "/user/profile_information",
    "biography": "/user/biography",
    "profile.biography": "/user/biography",
    "change_email": "/change-email",
    "auth.change_email": "/change-email",
    "change_password": "/change-password",
    "auth.change_password": "/change-password",
    "enable_2fa": "/enable-2fa",
    "settings.enable_2fa": "/enable-2fa",
    "delete_account": "/delete_account",
    "delete_account_page": "/delete_account",
    "remaining.delete_account": "/delete_account",
    "remaining.delete_account_page": "/delete_account",
    "upload_profile_picture": "/upload_profile_picture",
    "remaining.upload_profile_picture": "/upload_profile_picture",
    "upload_profile_picture_page": "/user/upload-profile-picture-page",
    "user.upload_profile_picture_page": "/user/upload-profile-picture-page",
    "upload_background_picture_page": "/user/upload-background-picture-page",
    "user.upload_background_picture_page": "/user/upload-background-picture-page",
    "edit_track": "/edit_track",
    "remaining.edit_track": "/edit_track",
}

INDEX_CANONICAL_CANDIDATES: Tuple[str, ...] = (
    "main.index",
    "main.home",
    "main.index_new",
)

# Blueprints that exist but were not wired into app_clean registration.
DEFERRED_BLUEPRINTS: List[Tuple[str, str, Optional[str]]] = [
    ("routes.user.user_routes", "user_bp", None),
    ("routes.track.track_routes", "track_bp", None),
    ("routes.feed.feed_routes", "feed_bp", None),
    ("routes.user.start_routes", "start_bp", None),
    ("routes.analytics.analytics_sub_routes", "legacy_profile_bp", None),
    ("blueprint_files.blueprint_files.notifications_bp", "notifications_bp", None),
    ("blueprint_files.blueprint_files.more_bp", "more_bp", None),
    ("blueprint_files.blueprint_files.charts_bp", "charts_bp", None),
    ("routes.terminal.live_313_routes", "live_313_bp", None),
    ("routes.i3ank.i3ank_routes", "i3ank_bp", None),
    ("routes.proof_explorer.proof_explorer_routes", "proof_explorer_bp", None),
    ("blueprint_files.effectivity_bp", "effectivity_bp", None),
    ("blueprint_files.efficienz_bp", "efficienz_bp", None),
    ("routes.app.mobile_app_routes", "mobile_app_bp", None),
    ("routes.blockchain.economic_history_routes", "economic_history_bp", None),
    ("routes.guide.guide_routes", "guide_bp", None),
    ("routes.userchain.userchain_routes", "userchain_bp", "/userchain"),
    ("routes.network.seed_node_routes", "seed_node_bp", None),
    ("routes.test_pilot.test_pilot_routes", "test_pilot_bp", None),
    ("routes.api.triad_routes", "triad_bp", None),
]


class LegacyEndpointRegistry:
    """Resolves monolith endpoint names to blueprint-qualified endpoints."""

    def __init__(self, app) -> None:
        self.app = app
        self._index: Dict[str, List[str]] = {}
        self._rebuild_index()

    def _rebuild_index(self) -> None:
        index: Dict[str, List[str]] = {}
        for rule in self.app.url_map.iter_rules():
            if rule.endpoint == "static":
                continue
            short = rule.endpoint.split(".")[-1]
            index.setdefault(short, []).append(rule.endpoint)
        self._index = index

    def resolve(self, endpoint: str) -> str:
        if endpoint in LEGACY_ENDPOINT_MAP:
            return LEGACY_ENDPOINT_MAP[endpoint]

        if endpoint in self.app.view_functions:
            return endpoint

        if "." in endpoint:
            return endpoint

        candidates = list(self._index.get(endpoint, []))
        if len(candidates) == 1:
            return candidates[0]

        if candidates:
            for prefix in BLUEPRINT_PRIORITY:
                for cand in candidates:
                    if cand.startswith(f"{prefix}."):
                        return cand
            return candidates[0]

        dotted = f"{endpoint}.{endpoint}"
        if dotted in self.app.view_functions:
            return dotted

        for prefix in BLUEPRINT_PRIORITY:
            qualified = f"{prefix}.{endpoint}"
            if qualified in self.app.view_functions:
                return qualified

        return endpoint

    def url_for(self, endpoint: str, **values: Any) -> str:
        from flask import url_for as flask_url_for

        if endpoint == "static":
            return flask_url_for("static", **values)

        candidates: List[str] = []
        seen: Set[str] = set()

        def _add(name: Optional[str]) -> None:
            if name and name not in seen:
                seen.add(name)
                candidates.append(name)

        _add(endpoint)
        _add(LEGACY_ENDPOINT_MAP.get(endpoint))
        resolved = self.resolve(endpoint)
        _add(resolved)

        if "." not in endpoint:
            _add(f"{endpoint}.{endpoint}")
            for prefix in BLUEPRINT_PRIORITY:
                _add(f"{prefix}.{endpoint}")

        for cand in candidates:
            try:
                return flask_url_for(cand, **values)
            except BuildError:
                continue

        hard_path = NAV_HARD_FALLBACKS.get(endpoint)
        if hard_path:
            logger.warning(
                "Legacy url_for nav path fallback: %s -> %s",
                endpoint,
                hard_path,
            )
            return hard_path

        for rule in self.app.url_map.iter_rules():
            if rule.rule in (f"/{endpoint}", f"/{endpoint}/"):
                try:
                    return flask_url_for(rule.endpoint, **values)
                except BuildError:
                    continue

        # Migration safety net — keep legacy templates renderable
        if endpoint.startswith(("live_session", "advertising")):
            logger.warning("Legacy url_for unresolved (no index fallback): %s", endpoint)
            raise BuildError(endpoint, values, self.app)

        hard_path = ECONOMY_HARD_PATHS.get(endpoint)
        if hard_path:
            logger.warning(
                "Legacy url_for hard path fallback: %s -> %s",
                endpoint,
                hard_path,
            )
            return hard_path

        for fallback_ep in ("main.index", "main.home"):
            try:
                return flask_url_for(fallback_ep, **values)
            except BuildError:
                continue

        hard_path = NAV_HARD_FALLBACKS.get(endpoint)
        if hard_path:
            logger.warning(
                "Legacy url_for nav path fallback: %s -> %s",
                endpoint,
                hard_path,
            )
            return hard_path

        hard_path = SETTINGS_HARD_FALLBACKS.get(endpoint)
        if hard_path:
            logger.warning(
                "Legacy url_for settings path fallback: %s -> %s",
                endpoint,
                hard_path,
            )
            return hard_path

        raise BuildError(endpoint, values, self.app)

    def bind_endpoint_aliases(self) -> int:
        """Register legacy endpoint names on existing URL rules (no new paths)."""
        bound = 0
        view_functions = self.app.view_functions

        for legacy, canonical in LEGACY_ENDPOINT_MAP.items():
            if legacy in view_functions or canonical not in view_functions:
                continue
            if any(legacy == leg for _, _, leg in LEGACY_ROUTE_ALIASES):
                continue
            for rule in list(self.app.url_map.iter_rules()):
                if rule.endpoint != canonical:
                    continue
                try:
                    self.app.add_url_rule(
                        rule.rule,
                        endpoint=legacy,
                        view_func=view_functions[canonical],
                        methods=rule.methods,
                    )
                    bound += 1
                except Exception as exc:
                    logger.debug("Skip alias %s -> %s: %s", legacy, canonical, exc)
                break

        self._rebuild_index()
        return bound

    def bind_route_aliases(self) -> int:
        """Register legacy URL paths pointing at canonical view functions."""
        bound = 0
        view_functions = self.app.view_functions

        for rule, canonical, legacy in LEGACY_ROUTE_ALIASES:
            if legacy in view_functions or canonical not in view_functions:
                continue
            try:
                self.app.add_url_rule(
                    rule,
                    endpoint=legacy,
                    view_func=view_functions[canonical],
                    methods=["GET", "POST"],
                )
                bound += 1
            except Exception as exc:
                logger.debug("Skip route alias %s: %s", legacy, exc)

        self._rebuild_index()
        return bound

    def audit_templates(self, template_roots: Optional[List[str]] = None) -> Dict[str, Any]:
        """Report template endpoints that still cannot be resolved."""
        import re
        from pathlib import Path

        roots = template_roots or ["templates", "routes"]
        pat = re.compile(r"""url_for\(\s*['\"]([a-zA-Z0-9_\.]+)""")
        missing: Dict[str, int] = {}

        for root in roots:
            base = Path(root)
            if not base.exists():
                continue
            for path in base.rglob("*.html"):
                for m in pat.finditer(path.read_text(errors="ignore")):
                    ep = m.group(1)
                    if ep == "static":
                        continue
                    try:
                        self.url_for(ep, username="_", track_id=0, track_title="_")
                    except BuildError:
                        missing[ep] = missing.get(ep, 0) + 1
                    except Exception:
                        pass

        return {
            "unresolved_count": len(missing),
            "unresolved": dict(sorted(missing.items(), key=lambda x: -x[1])),
        }


_registry: Optional[LegacyEndpointRegistry] = None


def get_registry(app=None):
    global _registry
    if app is not None:
        _registry = LegacyEndpointRegistry(app)
    return _registry


def legacy_url_for(endpoint: str, **values: Any) -> str:
    from flask import current_app, has_request_context, url_for as flask_url_for

    reg = _registry
    if reg is None and has_request_context():
        reg = LegacyEndpointRegistry(current_app._get_current_object())
    try:
        if reg is not None:
            return reg.url_for(endpoint, **values)
        return flask_url_for(endpoint, **values)
    except Exception as exc:
        logger.warning("legacy_url_for fallback #: %s (%s)", endpoint, exc)
        if str(endpoint).startswith("userchain."):
            return "/userchain/"
        return "#"


def safe_legacy_url_for(endpoint: str, **values: Any) -> str:
    """Like monolith ``safe_url_for`` — never raises; returns ``#`` when unresolved."""
    try:
        return legacy_url_for(endpoint, **values)
    except BuildError as exc:
        logger.warning(
            "safe_legacy_url_for could not build endpoint '%s': %s",
            endpoint,
            exc,
        )
        return "#"
    except Exception as exc:
        logger.warning(
            "safe_legacy_url_for failed for '%s': %s",
            endpoint,
            exc,
        )
        return "#"


def _register_deferred_blueprints(app) -> None:
    from importlib import import_module

    for module_path, var_name, url_prefix in DEFERRED_BLUEPRINTS:
        try:
            module = import_module(module_path)
            bp = getattr(module, var_name)
            if bp.name in app.blueprints:
                continue
            if url_prefix is not None:
                app.register_blueprint(bp, url_prefix=url_prefix)
            else:
                app.register_blueprint(bp)
            logger.info("Legacy routing: registered deferred blueprint %s", bp.name)
        except Exception as exc:
            logger.warning("Legacy routing: deferred blueprint %s unavailable: %s", var_name, exc)


def _bind_legacy_alias(app, legacy_name: str, canonical_name: Optional[str] = None) -> int:
    """Register a bare legacy endpoint alias for an existing canonical view."""
    view_functions = app.view_functions
    if legacy_name in view_functions:
        return 0

    canonical = canonical_name or LEGACY_ENDPOINT_MAP.get(legacy_name)
    if not canonical or canonical not in view_functions:
        logger.warning(
            "Legacy routing: cannot bind %s alias — %s is not registered",
            legacy_name,
            canonical,
        )
        return 0

    view_func = view_functions[canonical]
    for rule in list(app.url_map.iter_rules()):
        if rule.endpoint != canonical:
            continue
        try:
            app.add_url_rule(
                rule.rule,
                endpoint=legacy_name,
                view_func=view_func,
                methods=rule.methods,
            )
            logger.info(
                "Legacy routing: bound %s -> %s (%s)",
                legacy_name,
                canonical,
                rule.rule,
            )
            return 1
        except Exception as exc:
            logger.warning(
                "Legacy routing: failed to bind %s -> %s: %s",
                legacy_name,
                canonical,
                exc,
            )
            return 0
    return 0


def ensure_membership_endpoint(app) -> int:
    """Register bare ``membership`` endpoint so templates' url_for('membership') resolves."""
    return _bind_legacy_alias(app, "membership", "membership.membership_page")


def ensure_membership_trailing_slash(app) -> int:
    """Monolith exposes ``/membership`` only — nav links use ``/membership/``."""
    view_functions = app.view_functions
    view = None
    for ep in ("membership.membership_page", "membership", "membership_legacy_path"):
        if ep in view_functions:
            view = view_functions[ep]
            break
    if view is None:
        return 0
    for rule in app.url_map.iter_rules():
        if rule.rule == "/membership/":
            return 0
    try:
        app.add_url_rule(
            "/membership/",
            endpoint="membership_trailing_slash",
            view_func=view,
            methods=["GET", "POST"],
        )
        logger.info("Legacy routing: registered /membership/ alias")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /membership/ alias failed: %s", exc)
        return 0


def ensure_library_route(app) -> int:
    """Keep the public ``/library`` path working when the monolith route is absent.

    The modular track blueprint only exposes ``/tracks/library`` because its
    blueprint prefix is ``/tracks``. The monolith additionally owns ``/library``.
    Bind that legacy path to ``track.library`` when it is missing so navigation
    links do not fall through to a 404 after a partial/modular startup.
    """
    if any(rule.rule in ("/library", "/library/") for rule in app.url_map.iter_rules()):
        return 0

    view = app.view_functions.get("track.library")
    if view is None:
        logger.warning("Legacy routing: /library alias skipped — track.library missing")
        return 0

    try:
        app.add_url_rule(
            "/library",
            endpoint="library_legacy_path",
            view_func=view,
            methods=["GET", "POST"],
        )
        logger.info("Legacy routing: registered /library alias -> track.library")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /library alias failed: %s", exc)
        return 0


def ensure_trackblockchain_routes(app) -> int:
    try:
        from routes.trackblockchain.trackblockchain import register_trackblockchain_routes

        register_trackblockchain_routes(app)
        return 1 if "trackblockchain" in app.blueprints else 0
    except Exception as exc:
        logger.warning("Legacy routing: trackblockchain unavailable: %s", exc)
        return 0


def ensure_live_313_routes(app) -> int:
    if "live_313" in app.blueprints:
        return 0
    try:
        from routes.terminal.live_313_routes import live_313_bp

        app.register_blueprint(live_313_bp)
        logger.info("Legacy routing: registered live_313 blueprint")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: live_313 unavailable: %s", exc)
        return 0


def ensure_scoreboard_aliases(app) -> int:
    """Nav and older links use /scoreboard and underscore paths.

    The monolith view renders the current template without ``window_totals``,
    and that missing value is turned into the 404 page. Use the view that
    supplies the 31-day totals.
    """
    view = None
    try:
        from routes.main.main_routes import in_depth_score_board as modern_scoreboard

        view = modern_scoreboard
        if "in_depth_score_board" in app.view_functions:
            app.view_functions["in_depth_score_board"] = modern_scoreboard
            logger.info("Legacy routing: scoreboard page supplies the 31-day totals")
    except Exception as exc:
        logger.warning("Legacy routing: modern scoreboard unavailable: %s", exc)

    if view is None:
        for ep in ("in_depth_score_board", "main.in_depth_score_board"):
            if ep in app.view_functions:
                view = app.view_functions[ep]
                break
    if view is None:
        logger.warning("Legacy routing: scoreboard aliases skipped — view missing")
        return 0

    existing = {rule.rule for rule in app.url_map.iter_rules()}
    bound = 0
    for rule in (
        "/scoreboard",
        "/scoreboard/",
        "/score-board",
        "/score-board/",
        "/in-depth-score-board/",
        "/in_depth_scoreboard",
        "/in_depth_score_board",
    ):
        if rule in existing:
            continue
        try:
            app.add_url_rule(
                rule,
                endpoint=f"scoreboard_alias_{bound}",
                view_func=view,
                methods=["GET", "HEAD"],
            )
            bound += 1
        except Exception as exc:
            logger.warning("Legacy routing: scoreboard alias %s failed: %s", rule, exc)
    if bound:
        logger.info("Legacy routing: registered %d scoreboard alias(es)", bound)
    return bound


def ensure_musicchain_totals_route(app) -> int:
    """Bind the resource dashboard URL to the route that supplies its full data."""
    try:
        from routes.main.main_routes import musicchainiThree as modern_totals
        if "musicchainiThree" in app.view_functions:
            app.view_functions["musicchainiThree"] = modern_totals
            logger.info("Legacy routing: resource dashboard uses canonical system totals")
            return 1
    except Exception as exc:
        logger.warning("Legacy routing: modern resource dashboard unavailable: %s", exc)
    return 0


def ensure_analytics_entry(app) -> int:
    """Bare /analytics opens the signed-in user's analytics, or the guest page."""
    if any(rule.rule in ("/analytics", "/analytics/") for rule in app.url_map.iter_rules()):
        return 0

    def analytics_entry():
        from flask import redirect
        from flask_login import current_user

        username = "guest"
        if getattr(current_user, "is_authenticated", False):
            username = getattr(current_user, "username", None) or "guest"
        return redirect(f"/user/{username}/analytics")

    try:
        app.add_url_rule(
            "/analytics",
            endpoint="analytics_entry",
            view_func=analytics_entry,
            methods=["GET", "HEAD"],
        )
        app.add_url_rule(
            "/analytics/",
            endpoint="analytics_entry_slash",
            view_func=analytics_entry,
            methods=["GET", "HEAD"],
        )
        logger.info("Legacy routing: registered /analytics entry")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /analytics entry failed: %s", exc)
        return 0


def ensure_profile_shortcut(app) -> int:
    """``/profile`` opens the signed-in user's ``/user/<username>`` page."""
    if any(rule.rule in ("/profile", "/profile/") for rule in app.url_map.iter_rules()):
        return 0

    def profile_shortcut():
        from flask import redirect
        from flask_login import current_user

        username = getattr(current_user, "username", None)
        if getattr(current_user, "is_authenticated", False) and username:
            return redirect(f"/user/{username}")
        return redirect("/login?next=/profile")

    try:
        app.add_url_rule(
            "/profile",
            endpoint="profile_shortcut",
            view_func=profile_shortcut,
            methods=["GET", "HEAD"],
        )
        app.add_url_rule(
            "/profile/",
            endpoint="profile_shortcut_slash",
            view_func=profile_shortcut,
            methods=["GET", "HEAD"],
        )
        logger.info("Legacy routing: registered /profile shortcut")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /profile shortcut failed: %s", exc)
        return 0


def ensure_mobile_user_profile(app) -> int:
    """Mobile profile screen reads GET /api/user/profile."""
    if any(rule.rule == "/api/user/profile" for rule in app.url_map.iter_rules()):
        return 0

    try:
        from flask import jsonify
        from flask_login import current_user
        from routes.api.api_routes import user_profile as _user_profile
    except Exception as exc:
        logger.warning("Legacy routing: mobile profile import failed: %s", exc)
        return 0

    def mobile_user_profile():
        if not getattr(current_user, "is_authenticated", False):
            return jsonify({"error": "Authentication required"}), 401
        return _user_profile()

    try:
        app.add_url_rule(
            "/api/user/profile",
            endpoint="mobile_user_profile",
            view_func=mobile_user_profile,
            methods=["GET", "HEAD"],
        )
        logger.info("Legacy routing: registered /api/user/profile")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /api/user/profile failed: %s", exc)
        return 0


def ensure_track_blockchain_charts(app) -> int:
    """Serve chart JSON from listen_summary rows, not upload-day track length."""
    try:
        from flask import jsonify

        from routes.trackblockchain.blockchain_ui_helpers import build_listen_chart_payload
    except Exception as exc:
        logger.warning("Legacy routing: track chart import failed: %s", exc)
        return 0

    def track_blockchain_chart_data():
        try:
            return jsonify(build_listen_chart_payload())
        except Exception as exc:
            logger.exception("track-blockchain chart data failed")
            return jsonify({"error": str(exc)}), 500

    if "track_blockchain_data" in app.view_functions:
        app.view_functions["track_blockchain_data"] = track_blockchain_chart_data
        logger.info("Legacy routing: track-blockchain charts read listen_summary")
        return 1
    try:
        app.add_url_rule(
            "/track-blockchain-data",
            endpoint="track_blockchain_data",
            view_func=track_blockchain_chart_data,
            methods=["GET", "HEAD"],
        )
        logger.info("Legacy routing: registered /track-blockchain-data")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /track-blockchain-data failed: %s", exc)
        return 0


def ensure_track_charts_api(app) -> int:
    """Mobile and analytics clients read GET /api/track/<id>/charts."""
    rule = "/api/track/<int:track_id>/charts"
    if any(existing.rule == rule for existing in app.url_map.iter_rules()):
        return 0
    try:
        from routes.api.triad_routes import track_charts_api
    except Exception as exc:
        logger.warning("Legacy routing: track charts import failed: %s", exc)
        return 0
    try:
        app.add_url_rule(
            rule,
            endpoint="triad_api.track_charts_api",
            view_func=track_charts_api,
            methods=["GET", "HEAD"],
        )
        logger.info("Legacy routing: registered /api/track/<id>/charts")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /api/track/<id>/charts failed: %s", exc)
        return 0


def ensure_track_history_api(app) -> int:
    """Ensure both /api/track/<id>/history and /api/track/<id>/analytics/history exist."""
    existing_rules = {existing.rule for existing in app.url_map.iter_rules()}
    rules = (
        "/api/track/<int:track_id>/history",
        "/api/track/<int:track_id>/analytics/history",
    )
    missing = [rule for rule in rules if rule not in existing_rules]
    if not missing:
        return 0
    try:
        from routes.api.triad_routes import track_analytics_history
    except Exception as exc:
        logger.warning("Legacy routing: track history import failed: %s", exc)
        return 0
    registered = 0
    for rule in missing:
        try:
            app.add_url_rule(
                rule,
                endpoint="triad_api.track_analytics_history",
                view_func=track_analytics_history,
                methods=["GET", "HEAD"],
            )
            logger.info("Legacy routing: registered %s", rule)
            registered += 1
        except Exception as exc:
            logger.warning("Legacy routing: %s failed: %s", rule, exc)
    return registered


def harden_database_pool(app) -> int:
    """Return checked-out sessions, and fail a checkout in 8s instead of hanging the site."""
    if getattr(app, "_mc_db_pool_hardened", False):
        return 0
    try:
        from extensions import db

        with app.app_context():
            pool = db.engine.pool
            if hasattr(pool, "_timeout"):
                pool._timeout = 8
            if hasattr(pool, "_recycle"):
                pool._recycle = 280
            if hasattr(pool, "_pre_ping"):
                pool._pre_ping = True
    except Exception as exc:
        logger.warning("Legacy routing: database pool harden failed: %s", exc)
        return 0

    @app.teardown_appcontext
    def _mc_release_db(_exc):
        try:
            from extensions import db

            db.session.remove()
        except Exception:
            pass

    app._mc_db_pool_hardened = True
    logger.info("Legacy routing: database pool waits 8s and releases the session")
    return 1


def ensure_i3lockchain_blocks_api(app) -> int:
    """Mobile I3lockchain reads GET /api/i3lockchain/blocks."""
    if any(rule.rule == "/api/i3lockchain/blocks" for rule in app.url_map.iter_rules()):
        return 0
    try:
        from routes.blockchain.i3lockchain_routes import api_i3lockchain_blocks
    except Exception as exc:
        logger.warning("Legacy routing: i3lockchain blocks import failed: %s", exc)
        return 0
    try:
        app.add_url_rule(
            "/api/i3lockchain/blocks",
            endpoint="i3lockchain.api_i3lockchain_blocks",
            view_func=api_i3lockchain_blocks,
            methods=["GET", "HEAD"],
        )
        logger.info("Legacy routing: registered /api/i3lockchain/blocks")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: /api/i3lockchain/blocks failed: %s", exc)
        return 0


def ensure_modern_cash_claim(app) -> int:
    """Use the claim handler that pays rewards from the MusicChain treasury user."""
    try:
        from routes.cash.claim_3day_generation import (
            cash_claim as modern_cash_claim,
            cash_claim_bp,
            register_cash_claim_routes,
            _register_cash_csrf_exempt,
        )
        register_cash_claim_routes(app)
        _register_cash_csrf_exempt(app)
        try:
            from extensions import csrf
            if csrf:
                csrf.exempt(cash_claim_bp)
                csrf.exempt(modern_cash_claim)
                csrf.exempt("cash_claim")
                csrf.exempt("cash_claim.cash_claim")
        except Exception:
            pass
        if "cash_claim" in app.view_functions:
            app.view_functions["cash_claim"] = modern_cash_claim
        logger.info("Legacy routing: cash claim pays from the MusicChain treasury user")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: modern cash claim import failed: %s", exc)
        return 0


def ensure_modern_seed_node(app) -> int:
    """Replace the stub seed-a-node page with the network dashboard."""
    try:
        from routes.network.seed_node_routes import referral_grants_page, seed_a_node_page
    except Exception as exc:
        logger.warning("Legacy routing: modern seed node unavailable: %s", exc)
        return 0

    replaced = 0
    for endpoint, view in (
        ("seed_node.seed_a_node_page", seed_a_node_page),
        ("seed_a_node_page", seed_a_node_page),
        ("seed_node.referral_grants_page", referral_grants_page),
        ("referral_grants_page", referral_grants_page),
    ):
        if endpoint not in app.view_functions:
            continue
        app.view_functions[endpoint] = view
        replaced += 1
    if replaced:
        logger.info("Legacy routing: replaced %d seed-node handler(s)", replaced)
    return replaced


def ensure_i3ank_routes(app) -> int:
    if "i3ank" in app.blueprints:
        return 0
    try:
        from routes.i3ank.i3ank_routes import i3ank_bp

        app.register_blueprint(i3ank_bp)
        logger.info("Legacy routing: registered i3ank blueprint")
        return 1
    except Exception as exc:
        logger.warning("Legacy routing: i3ank unavailable: %s", exc)
        return 0


def install_legacy_jinja_url_for(app) -> int:
    """Monolith app.py has no inject_legacy_url_for — templates need legacy resolver."""
    if getattr(app, "_mc_legacy_jinja_url_for", False):
        return 0
    from application.legacy_routing import legacy_url_for, safe_legacy_url_for

    @app.context_processor
    def _inject_legacy_url_for():
        profile_user_id = None
        profile_username = None
        try:
            from flask_login import current_user

            if getattr(current_user, "is_authenticated", False):
                profile_user_id = getattr(current_user, "id", None)
                profile_username = getattr(current_user, "username", None)
        except Exception:
            pass
        return {
            "url_for": legacy_url_for,
            "safe_url_for": safe_legacy_url_for,
            "legacy_url_for": legacy_url_for,
            "active_profile_user_id": profile_user_id,
            "active_profile_username": profile_username,
        }

    # Override template url_for only; keep monolith @template_global safe_url_for unless
    # context processor wins (safe_legacy_url_for degrades to "#").
    app.jinja_env.globals["url_for"] = legacy_url_for
    app.jinja_env.globals["legacy_url_for"] = legacy_url_for

    app._mc_legacy_jinja_url_for = True
    logger.info("Legacy routing: installed template url_for resolver")
    return 1


def ensure_settings_endpoint(app) -> int:
    """Register bare ``settings`` endpoint so settings links and redirects resolve cleanly."""
    return _bind_legacy_alias(app, "settings", "settings.settings")


def ensure_test_pilot_endpoint(app) -> int:
    """Register bare ``test_pilot`` endpoint so templates' url_for('test_pilot') resolves."""
    return _bind_legacy_alias(app, "test_pilot", "test_pilot.test_pilot_page")


def ensure_more_endpoint(app) -> int:
    """Register bare ``more`` endpoint so the More menu links resolve without stale fallback redirects."""
    return _bind_legacy_alias(app, "more", "more.more")


def ensure_monolith_index_endpoint(app) -> int:
    """Register bare ``index`` endpoint so templates' url_for('index') resolves."""
    view_functions = app.view_functions
    if "index" in view_functions:
        return 0

    for canonical in INDEX_CANONICAL_CANDIDATES:
        if canonical not in view_functions:
            continue
        view_func = view_functions[canonical]
        for rule in list(app.url_map.iter_rules()):
            if rule.endpoint != canonical:
                continue
            try:
                app.add_url_rule(
                    rule.rule,
                    endpoint="index",
                    view_func=view_func,
                    methods=rule.methods,
                )
                logger.info(
                    "Legacy routing: bound index -> %s (%s)",
                    canonical,
                    rule.rule,
                )
                return 1
            except Exception as exc:
                logger.warning(
                    "Legacy routing: failed to bind index -> %s: %s",
                    canonical,
                    exc,
                )
                break

    logger.warning(
        "Legacy routing: cannot bind index alias — none of %s registered",
        ", ".join(INDEX_CANONICAL_CANDIDATES),
    )
    return 0


def ensure_dashboard_surface_routes(app) -> int:
    """Register live dashboard + network terminal APIs when main blueprint is stale."""
    try:
        from routes.main.dashboard_surface import apply_dashboard_surface_patches
    except Exception as exc:
        logger.warning("Dashboard surface routes unavailable: %s", exc)
        return 0

    patched = apply_dashboard_surface_patches(app)
    if patched and "dashboard_live" not in app.view_functions:
        _bind_legacy_alias(app, "dashboard_live", "main.dashboard_live")
    if patched and "dashboard" in app.view_functions and "main.dashboard" not in app.view_functions:
        _bind_legacy_alias(app, "dashboard", "main.dashboard")
    return patched


def ensure_public_content_routes(app) -> int:
    """Register whitepaper routes when main blueprint is missing or stale on production."""
    from flask import render_template

    if "main.iThree" in app.view_functions:
        return 0

    def _render_whitepaper():
        return render_template("iThree.html", title="iThree")

    registered = 0
    for rule, endpoint in (("/iThree", "iThree"), ("/whitepaper", "whitepaper")):
        if endpoint in app.view_functions:
            continue
        try:
            app.add_url_rule(
                rule,
                endpoint=endpoint,
                view_func=_render_whitepaper,
                methods=["GET"],
            )
            registered += 1
        except Exception as exc:
            logger.warning("Could not register public route %s: %s", rule, exc)

    if registered:
        logger.info("Registered %d public whitepaper route(s) (main.iThree was missing)", registered)
    return registered


def wire_legacy_routing(app) -> LegacyEndpointRegistry:
    """
    Wire Layer 3 UI contract reconciliation:
    1. Register deferred route blueprints
    2. Bind endpoint + path aliases
    3. Install universal template url_for resolver
    """
    _register_deferred_blueprints(app)
    ensure_library_route(app)
    ensure_public_content_routes(app)
    ensure_dashboard_surface_routes(app)
    registry = get_registry(app)
    routes = registry.bind_route_aliases()
    aliases = registry.bind_endpoint_aliases()
    membership_bound = ensure_membership_endpoint(app)
    membership_slash = ensure_membership_trailing_slash(app)
    trackblockchain_bound = ensure_trackblockchain_routes(app)
    live_313_bound = ensure_live_313_routes(app)
    i3ank_bound = ensure_i3ank_routes(app)
    scoreboard_aliases = ensure_scoreboard_aliases(app)
    musicchain_totals_bound = ensure_musicchain_totals_route(app)
    analytics_entry = ensure_analytics_entry(app)
    profile_shortcut = ensure_profile_shortcut(app)
    mobile_profile = ensure_mobile_user_profile(app)
    i3_blocks_api = ensure_i3lockchain_blocks_api(app)
    track_charts = ensure_track_blockchain_charts(app)
    track_detail_charts = ensure_track_charts_api(app)
    track_detail_history = ensure_track_history_api(app)
    db_pool = harden_database_pool(app)
    seed_node_modern = ensure_modern_seed_node(app)
    cash_claim_modern = ensure_modern_cash_claim(app)
    settings_bound = ensure_settings_endpoint(app)
    test_pilot_bound = ensure_test_pilot_endpoint(app)
    more_bound = ensure_more_endpoint(app)
    index_bound = ensure_monolith_index_endpoint(app)
    install_legacy_jinja_url_for(app)
    if membership_bound or membership_slash or settings_bound or more_bound or index_bound or test_pilot_bound:
        registry._rebuild_index()
    logger.info(
        "Legacy routing wired: %d endpoint aliases, %d path aliases, membership=%s, settings=%s, more=%s, index=%s, track_charts=%s, db_pool=%s, musicchain_totals=%s",
        aliases,
        routes,
        "bound" if membership_bound or "membership" in app.view_functions else "missing",
        "bound" if settings_bound or "settings" in app.view_functions else "missing",
        "bound" if more_bound or "more" in app.view_functions else "missing",
        "bound" if index_bound or "index" in app.view_functions else "missing",
        "on" if track_detail_charts else "off",
        "on" if db_pool else "off",
        "bound" if musicchain_totals_bound else "unchanged",
    )
    return registry
