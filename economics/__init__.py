"""MusicChain-iThree Economics V1.

Additive order + payment + fulfillment layer. It does not replace the existing
resource balances and does not hold customer fiat itself; V1 records manual
Revolut Pro payment links and confirmed payments, then fulfills exactly once.

Imports are lazy so the package can be imported without the full Flask app
(e.g. by isolated tests or CLI helpers).
"""

from __future__ import annotations


def register_economics(app) -> None:
    """Register the Economics blueprint, CSRF exemption and CLI commands."""
    from extensions import csrf

    from .cli import register_economics_cli
    from .routes import economics_bp

    csrf.exempt(economics_bp)
    app.register_blueprint(economics_bp)
    register_economics_cli(app)


def __getattr__(name: str):
    if name == "economics_bp":
        from .routes import economics_bp

        return economics_bp
    if name in (
        "get_user_economics_summary",
        "get_platform_economics_summary",
        "get_user_economics_ledger",
        "simulate_economic_scenario",
        "analytics_cache",
    ):
        from . import analytics

        return getattr(analytics, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "economics_bp",
    "register_economics",
    "get_user_economics_summary",
    "get_platform_economics_summary",
    "get_user_economics_ledger",
    "simulate_economic_scenario",
    "analytics_cache",
]
