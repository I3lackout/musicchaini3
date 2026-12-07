"""WSGI entry for Flask CLI, gunicorn, and legacy deploy hooks."""

from __future__ import annotations

import os
import sys

# eventlet must patch before Flask/werkzeug locals are imported
os.environ.setdefault("FLASK_RUN_RELOAD", "false")
os.environ.setdefault("WERKZEUG_RUN_RELOAD", "false")

if os.environ.get("FLASK_RUN_FROM_CLI") == "true":
    sys.stderr.write(
        "WARNING: `flask run` is not supported for MusicChain (eventlet + Socket.IO).\n"
        "Use:  venv3/bin/python start_app.py   or   bash run_dev.sh\n"
        "Production:  systemctl restart musicchaini3\n"
    )

try:
    import eventlet

    eventlet.monkey_patch(thread=False)
except ImportError:
    pass

from app import app, socketio

SOCKETIO_AVAILABLE = socketio is not None

__all__ = ["app", "socketio", "SOCKETIO_AVAILABLE"]

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
