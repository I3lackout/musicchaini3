#!/usr/bin/env python3
"""Production WSGI entry (Waitress) for the upgraded split app."""

from __future__ import annotations

import os

# Safe production defaults before heavy app import (override via systemd .env)
os.environ.setdefault("MUSICCHAIN_LEGACY_MONOLITH", "0")
os.environ.setdefault("MUSICCHAIN_AUTOSTART_RUNTIME", "0")
os.environ.setdefault("MUSICCHAIN_AUDIT_AUTOSTART", "0")
os.environ.setdefault("MUSICCHAIN_SCHEDULER_AUTOSTART", "0")
os.environ.setdefault("MUSICCHAIN_REDIS_AUTOSTART", "0")
os.environ.setdefault("FLASK_ENV", "production")

from waitress import serve

from app import app

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "5000"))

if __name__ == "__main__":
    print(f"Starting MusicChain on http://{HOST}:{PORT}")
    serve(
        app,
        host=HOST,
        port=PORT,
        threads=int(os.environ.get("WAITRESS_THREADS", "8")),
        connection_limit=int(os.environ.get("WAITRESS_CONN_LIMIT", "1000")),
        cleanup_interval=10,
        channel_timeout=120,
        max_request_body_size=50 * 1024 * 1024,
    )
