"""Logging helpers for interaction routes."""

import logging

logger = logging.getLogger(__name__)


def log_track_event(event_type: str, **kwargs) -> None:
    logger.info("track_event %s %s", event_type, kwargs)
