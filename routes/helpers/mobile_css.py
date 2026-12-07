"""
Per-page mobile CSS resolution for templates extending base.html.

Templates declare ``{% block mobile_page_css %}library{% endblock %}`` which
takes precedence. When the block is empty, ``mobile_css_page`` from the
context processor supplies a fallback derived from ``request.endpoint``.
"""

from __future__ import annotations

from typing import Optional

# Flask endpoint -> static/css/mobile/<name>.css (without .css)
MOBILE_CSS_BY_ENDPOINT: dict[str, str] = {
    "track.library": "library",
    "library": "library",
    "user.user_profile": "user",
    "main.dashboard": "dashboard_new",
    "main.dashboard_live": "dashboardlive",
    "live.dashboard_live": "dashboardlive",
    "main.membership": "membership",
    "main.frontpage": "frontpage",
    "main.welcome_panel_clean_new": "welcome",
    "main.cash": "cash",
    "main.upload_track": "upload_track",
    "main.I3lockchain_view": "I3lockchain_view",
    "i3lockchain.I3lockchain_view": "I3lockchain_view",
    "main.musicchain": "musicchain",
    "main.stream": "stream",
    "main.in_depth_score_board": "in_depth_score_board",
    "seed_node.seed_a_node_page": "seed_node",
    "test_pilot.test_pilot_page": "test_pilot",
    "main.user_blockchain": "user_blockchain",
    "main.track_blockchain": "track_blockchain",
    "main.user": "user",
    "main.shop": "shop",
    "main.charts": "charts",
    "main.index": "index",
    "main.login": "login",
    "auth.login": "login",
    "auth.signup": "signup",
    "main.signup": "signup",
    "analytics.analytics_dashboard": "analytics_dashboard",
    "analytics.general": "general",
    "live.live_313_terminal": "live_313_terminal",
    "live.live_313_matrix": "live_313_matrix",
    "live.neural_economy_terminal": "neural_economy_terminal",
    "track.track": "track",
    "track.tracks": "tracks",
    "main.library": "library",
    "main.profile_information": "profile_information",
    "main.feed": "feed",
    "main.trading_market": "trading_market",
    "main.personalized": "personalized",
    "main.artist_profile": "artist_profile",
    "live.live_session": "live_session",
    "live.live_session_view": "live_session_view",
    "live.live_session_manage": "live_session_manage",
    "live.live_session_discovery": "live_session_discovery",
    "main.proof_explorer_index": "index",
}


def resolve_mobile_css_page(endpoint: Optional[str]) -> str:
    """Return mobile CSS basename for the current request endpoint."""
    if not endpoint:
        return ""
    if endpoint in MOBILE_CSS_BY_ENDPOINT:
        return MOBILE_CSS_BY_ENDPOINT[endpoint]
    # Blueprint.function -> function name often matches template stem
    suffix = endpoint.rsplit(".", 1)[-1]
    return suffix.replace("-", "_")
