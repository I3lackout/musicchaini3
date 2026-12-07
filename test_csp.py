#!/usr/bin/env python3
"""
Minimal Flask app to test screen sharing CSP/Permissions Policy
"""

from flask import Flask, render_template, make_response

app = Flask(__name__)

@app.after_request
def apply_csp_permissions(response):
    """Apply the same CSP and Permissions Policy as the main app"""
    
    # CSP directives (simplified version matching main app)
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.socket.io blob: data:; "
        "connect-src 'self' ws: wss: stun: stuns: blob: data:; "
        "img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline' blob: data:; "
        "media-src 'self' blob: data:; "
        "frame-src 'self' blob:; "
        "object-src 'none'; "
        "frame-ancestors 'self'; "
        "worker-src 'self' blob: data:; "
        "child-src 'self' blob:; "
        "form-action 'self'; "
        "upgrade-insecure-requests;"
    )
    response.headers['Content-Security-Policy'] = csp
    
    # Permissions Policy for screen sharing
    permissions_policy = (
        "camera=(self), "
        "microphone=(self), "
        "display-capture=(self), "
        "geolocation=(self), "
        "fullscreen=(self), "
        "web-share=(self), "
        "encrypted-media=(self), "
        "autoplay=(self)"
    )
    response.headers['Permissions-Policy'] = permissions_policy
    
    return response

@app.route("/")
def index():
    return render_template("screen_share_test.html")

@app.route("/screen-share-test")
def screen_share_test():
    """Test page for screen sharing permissions"""
    return render_template("screen_share_test.html")

if __name__ == "__main__":
    print("🚀 Starting minimal CSP test server...")
    print("📱 Open http://localhost:5000/screen-share-test to test screen sharing")
    print("🔒 This server applies the same CSP/Permissions Policy as the main app")
    app.run(debug=True, host="0.0.0.0", port=5000)
