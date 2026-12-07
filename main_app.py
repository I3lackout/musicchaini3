"""
MusicChain application entry point.

Default: ``app_clean`` (outsourced split system) + economic VM kernel attachment.
Legacy monolith: set ``MUSICCHAIN_LEGACY_MONOLITH=1``.
"""

from __future__ import annotations

import os

if os.environ.get("MUSICCHAIN_LEGACY_MONOLITH") == "1":
    from application.bootstrap import create_legacy_app

    app, socketio = create_legacy_app()
else:
    from application.bootstrap import create_app, socketio as _socketio

    app = create_app()
    socketio = _socketio

__all__ = ["app", "socketio"]
