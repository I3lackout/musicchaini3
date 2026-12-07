"""Resolve SQLite database directory for blueprint modules (cross-platform)."""

from __future__ import annotations

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def get_database_directory() -> str:
    """Project-local database dir unless MUSICCHAIN_DATABASE_DIR is set."""
    configured = os.getenv("MUSICCHAIN_DATABASE_DIR")
    if configured:
        return configured
    return str(_PROJECT_ROOT / "database")
