#!/usr/bin/env python3
"""
Socket.IO Production Server for MusicChain
This server supports both HTTP and WebSocket connections for live sessions
"""

import os
import sys

# Set production environment FIRST
os.environ['FLASK_ENV'] = 'production'
os.environ['MUSICCHAIN_PROD'] = '1'

# Try to import and use eventlet for WebSocket support BEFORE importing app
try:
    import eventlet
    eventlet.monkey_patch()
    print("🔧 Using eventlet for WebSocket support")
except ImportError:
    print("⚠️ eventlet not available, installing...")
    import subprocess
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'eventlet'])
    import eventlet
    eventlet.monkey_patch()
    print("🔧 eventlet installed and patched")

# Now import app after eventlet is patched
from app import app, socketio, SOCKETIO_AVAILABLE

if __name__ == '__main__':
    if not SOCKETIO_AVAILABLE:
        print("❌ Socket.IO not available. Please install flask-socketio:")
        print("pip install flask-socketio")
        sys.exit(1)
    
    # Get configuration from environment
    host = os.environ.get('HOST', '0.0.0.0')
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('DEBUG', 'False').lower() == 'true'
    
    print(f"🚀 Starting MusicChain with Socket.IO support...")
    print(f"📍 Host: {host}")
    print(f"🔌 Port: {port}")
    print(f"🐛 Debug: {debug}")
    print(f"🌐 Production Mode: {os.environ.get('FLASK_ENV')}")
    
    # Use socketio.run with eventlet for proper WebSocket support
    try:
        print(f"🚀 Starting Socket.IO server with eventlet on {host}:{port}")
        
        # This will automatically use eventlet if available and monkey patched
        socketio.run(
            app, 
            host=host, 
            port=port, 
            debug=debug,
            allow_unsafe_wsgi_multithread=True,
            log_output=True
        )
        
    except Exception as e:
        print(f"❌ Failed to start server: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
