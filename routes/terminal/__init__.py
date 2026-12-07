"""Live-313 terminal route registration."""

import logging

from .live_313_routes import register_live_313_routes
from .neural_economy_routes import register_neural_economy_routes


logger = logging.getLogger(__name__)


def register_all_terminal_routes(app):
    try:
        register_live_313_routes(app)
        register_neural_economy_routes(app)
        logger.info('✅ Terminal + Neural Economy routes registered')
        return True
    except Exception as exc:
        logger.error('Failed to register terminal routes: %s', exc)
        return False


__all__ = ['register_all_terminal_routes']
