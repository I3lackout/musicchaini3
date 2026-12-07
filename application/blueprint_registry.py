"""
Blueprint registration — canonical implementation lives in ``app_clean``.

This module re-exports ``app_clean`` wiring so bootstrap code does not duplicate it.
"""

from __future__ import annotations

from typing import Any

from app_clean import register_blueprint_safely, register_blueprints, wire_kernel_routes


def register_all_blueprints(app: Any) -> None:
    """Delegate to app_clean (includes kernel routes via wire_kernel_routes)."""
    register_blueprints(app)
    try:
        from routes import register_all_routes

        register_all_routes(app)
    except Exception as exc:
        app.logger.error("register_all_routes failed: %s", exc)


__all__ = [
    "register_blueprint_safely",
    "register_blueprints",
    "wire_kernel_routes",
    "register_all_blueprints",
]
