"""
Temporary compatibility layer for the legacy monolith and thermodynamic globals.

Redirects module-level singleton access through the application registry when
the bootstrap kernel is active.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

_active_registry: Optional[Any] = None


def set_active_registry(registry: Any) -> None:
    global _active_registry
    _active_registry = registry


def get_active_registry() -> Optional[Any]:
    return _active_registry


def get_thermodynamic_engine() -> Any:
    """Registry-backed thermodynamic engine (replaces import-time singleton)."""
    if _active_registry is not None:
        return _active_registry.get("thermodynamic_engine")
    from musicchain.core.thermodynamic_integration import get_thermodynamic_integration_layer

    logger.debug("Thermodynamic engine fallback: module singleton")
    return get_thermodynamic_integration_layer()


def mount_legacy_monolith(app: Any) -> Optional[Any]:
    """
    Optionally merge legacy monolith routes into the bootstrap app.

    Used when ``MUSICCHAIN_LEGACY_MONOLITH=1`` — full ``app_monolith`` WSGI stack.
  """
    try:
        import app_monolith

        legacy_app = app_monolith.app
        logger.warning(
            "Legacy monolith mounted — prefer bootstrap-only mode for production"
        )
        return legacy_app
    except ImportError as exc:
        logger.error("Legacy monolith unavailable: %s", exc)
        return None


def patch_thermodynamic_globals() -> None:
    """
    Route ``get_thermodynamic_integration_layer`` through registry when bootstrapped.
    """
    if _active_registry is None:
        return
    try:
        import musicchain.core.thermodynamic_integration as ti

        ti.get_thermodynamic_integration_layer = get_thermodynamic_engine
        logger.info("Thermodynamic integration layer patched to registry")
    except Exception as exc:
        logger.warning("Could not patch thermodynamic globals: %s", exc)
