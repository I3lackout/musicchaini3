#!/usr/bin/env python3
import os
import sys
from waitress import serve

# Add current directory to Python path
sys.path.insert(0, '/root/MusicChain-iThree')
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

try:
    from musicchaini3.app import app
except ImportError:
    # Try alternative import
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    from app import app

HOST = os.environ.get('HOST', '0.0.0.0')
PORT = int(os.environ.get('PORT', 5001))  # Use different port

if __name__ == "__main__":
    print(f"🚀 Starting MusicChain Desktop Server")
    print(f"📍 Host: {HOST}")
    print(f"🔌 Port: {PORT}")
    print(f"🔗 Server will be available at: http://{HOST}:{PORT}")
    
    try:
        serve(
            app,
            host=HOST,
            port=PORT,
            threads=4,
            connection_limit=100,
        )
    except Exception as e:
        print(f"❌ Error starting server: {e}")
        import traceback
        traceback.print_exc()
