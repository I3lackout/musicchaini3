#!/usr/bin/env python3
"""
Test script to verify CSP fixes are working
"""

import requests
import json
import sys

def test_csp_fixes(base_url="http://localhost:5000"):
    """Test that CSP issues are resolved"""
    
    print("🔧 Testing CSP Fixes")
    print("=" * 50)
    
    # Test 1: CSP Status
    print("\n1. Testing CSP Status...")
    try:
        response = requests.get(f"{base_url}/csp-status", timeout=10)
        if response.status_code == 200:
            status = response.json()
            print("✅ CSP Status Endpoint Working")
            print(f"   - CSP Enabled: {status.get('csp_enabled')}")
            print(f"   - Template Version: {status.get('template_version')}")
            print(f"   - Inline Scripts: {status.get('using_inline_scripts')}")
            print(f"   - Inline Styles: {status.get('using_inline_styles')}")
        else:
            print(f"❌ CSP Status Failed: {response.status_code}")
    except Exception as e:
        print(f"❌ CSP Status Error: {e}")
    
    # Test 2: Debug DB Endpoint
    print("\n2. Testing Debug DB Endpoint...")
    try:
        response = requests.get(f"{base_url}/api/live-session/debug-db", timeout=10)
        if response.status_code == 200:
            debug = response.json()
            print("✅ Debug DB Endpoint Working")
            print(f"   - Status: {debug.get('status')}")
            print(f"   - DB Connected: {debug.get('database_connected')}")
            print(f"   - Active Sessions: {debug.get('active_sessions')}")
        elif response.status_code == 401:
            print("⚠️ Debug DB requires authentication (expected)")
        else:
            print(f"❌ Debug DB Failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Debug DB Error: {e}")
    
    # Test 3: Automation Status
    print("\n3. Testing Automation Status...")
    try:
        response = requests.get(f"{base_url}/api/automation/status", timeout=10)
        if response.status_code == 200:
            status = response.json()
            print("✅ Automation Status Working")
            print(f"   - OBS Connected: {status.get('obs_connected')}")
            print(f"   - Automation Enabled: {status.get('automation_enabled')}")
            print(f"   - Active Sessions: {status.get('active_sessions')}")
        elif response.status_code == 401:
            print("⚠️ Automation Status requires authentication (expected)")
        else:
            print(f"❌ Automation Status Failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Automation Status Error: {e}")
    
    # Test 4: live_session_config.js MIME type
    print("\n4. Testing live_session_config.js MIME Type...")
    try:
        response = requests.get(f"{base_url}/static/js/live_session_config.js", timeout=10)
        content_type = response.headers.get('Content-Type', '')
        if 'application/javascript' in content_type:
            print("✅ Correct MIME type for JS file")
            print(f"   - Content-Type: {content_type}")
        elif 'application/json' in content_type:
            print("❌ Wrong MIME type - returning JSON instead of JS")
            print(f"   - Content-Type: {content_type}")
        else:
            print(f"⚠️ Unexpected MIME type: {content_type}")
        
        if response.status_code == 200:
            print("✅ JS file loads successfully")
        else:
            print(f"❌ JS file failed to load: {response.status_code}")
            
    except Exception as e:
        print(f"❌ JS file test error: {e}")
    
    # Test 5: Live Session View CSP Headers
    print("\n5. Testing Live Session View CSP...")
    try:
        response = requests.get(f"{base_url}/live_session_test/1/view", timeout=10)
        csp_header = response.headers.get('Content-Security-Policy', '')
        
        if csp_header:
            print("✅ CSP Header Present")
            
            # Check for unsafe-inline (should be present temporarily)
            if "'unsafe-inline'" in csp_header:
                print("✅ CSP allows 'unsafe-inline' (temporary)")
            else:
                print("⚠️ CSP does not allow 'unsafe-inline'")
            
            # Check for Socket.IO
            if "cdn.socket.io" in csp_header:
                print("✅ Socket.IO CDN allowed")
            else:
                print("❌ Socket.IO CDN not found")
            
            # Check for WebRTC
            if "blob:" in csp_header and "mediastream:" in csp_header:
                print("✅ WebRTC support present")
            else:
                print("❌ WebRTC support may be insufficient")
                
        else:
            print("❌ No CSP Header Found")
            
    except Exception as e:
        print(f"❌ Live Session View test error: {e}")
    
    print("\n" + "=" * 50)
    print("🎯 CSP Fix Testing Complete")
    
    print("\n📋 Next Steps:")
    print("1. Restart your Flask app to apply changes")
    print("2. Test live session functionality in browser")
    print("3. Check browser console for remaining CSP violations")
    print("4. Once working, consider tightening CSP gradually")

if __name__ == "__main__":
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5000"
    test_csp_fixes(base_url)
