#!/usr/bin/env python3
"""
Production startup script for MusicChain iThree
Uses eventlet for WebSocket support instead of Waitress
"""
import os
import sys

# Set production environment variables
os.environ['FLASK_ENV'] = 'production'
os.environ['MUSICCHAIN_PROD'] = '1'

# Try to install eventlet if not available
try:
    import eventlet
except ImportError:
    print("Installing eventlet for WebSocket support...")
    import subprocess
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'eventlet'])
    import eventlet

# Monkey patch for WebSocket support
eventlet.monkey_patch()

# Import and run the app
from app import app, socketio

if __name__ == "__main__":
    print("🚀 Starting MusicChain iThree in Production Mode with WebSocket support...")
    print("📡 Using eventlet for WebSocket handling")
    
    # Run with eventlet server
    socketio.run(
        app, 
        host='0.0.0.0', 
        port=5000, 
        debug=False,
        use_reloader=False,  # Disable reloader in production
        log_output=True
    )
