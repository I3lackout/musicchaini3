#!/usr/bin/env python3
"""
MusicChain iThree Startup Script
This script ensures eventlet is monkey patched before any other imports
"""
import os
import sys

# --- Eventlet Monkey Patching (must be the very first thing) ---
os.environ.setdefault("FLASK_RUN_RELOAD", "false")
os.environ.setdefault("WERKZEUG_RUN_RELOAD", "false")

try:
    import eventlet
    # thread=False keeps real OS threads for pymysql/SQLAlchemy (avoids ECONNRESET)
    eventlet.monkey_patch(thread=False)
    print("🔧 Eventlet monkey patching applied for WebSocket support (thread=False for MySQL)")
except ImportError:
    print("⚠️ Eventlet not available, WebSocket support may be limited")

# Now import the app (app_clean + kernel by default; legacy via MUSICCHAIN_LEGACY_MONOLITH=1)
from app import app, socketio

try:
    from application.legacy_routing import wire_legacy_routing

    wire_legacy_routing(app)
    print("✅ Legacy routing wired (url_for aliases, economy paths, dashboard surface)")
except Exception as _legacy_exc:
    print(f"⚠️ Legacy routing skipped: {_legacy_exc}")

try:
    from routes.main.dashboard_surface import apply_dashboard_surface_patches

    _patched = apply_dashboard_surface_patches(app)
    if _patched:
        print(f"✅ Dashboard surface patches applied ({_patched} handler bindings)")
except Exception as _patch_exc:
    print(f"⚠️ Dashboard surface patches skipped: {_patch_exc}")

try:
    from application.blockchain_surface import apply_blockchain_surface_patches

    _bc = apply_blockchain_surface_patches(app)
    if _bc:
        print(f"✅ Blockchain surface patches applied ({_bc} handler bindings)")
except Exception as _bc_exc:
    print(f"⚠️ Blockchain surface patches skipped: {_bc_exc}")

if __name__ == "__main__":
    production_mode = os.environ.get('FLASK_ENV') == 'production' or os.environ.get('MUSICCHAIN_PROD') == '1'
    
    if socketio:
        print("🚀 Using Socket.IO server with eventlet for WebSocket support")
        # Important: disable reloader when using eventlet to avoid monkey patching issues
        socketio.run(app, host='0.0.0.0', port=5000, debug=not production_mode, use_reloader=False)
    else:
        print("❌ Socket.IO not available - WebSocket features will not work")
        app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)
