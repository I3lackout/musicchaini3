"""User-Chain routes module (third blockchain — per-user IX3 chunk blocks)."""

import logging

from .userchain_routes import register_userchain_routes

logger = logging.getLogger(__name__)


def register_all_userchain_routes(app):
    """Register all User-Chain routes with the Flask app."""
    try:
        register_userchain_routes(app)
        logger.info("User-Chain routes registered successfully")
        return True
    except Exception as exc:
        logger.error("Failed to register User-Chain routes: %s", exc)
        return False


def get_userchain_route_info():
    return {
        "name": "User-Chain System",
        "prefix": "/userchain",
        "routes": [
            "/",
            "/<page>",
            "/user/<user_id>",
            "/user/<user_id>/<page>",
        ],
    }
