#!/usr/bin/env python3
"""
CSP Implementation Test Script
Tests that the CSP-safe template and headers are working correctly
"""

import requests
import json
import sys
from urllib.parse import urljoin

def test_csp_implementation(base_url="http://localhost:5000"):
    """Test CSP implementation"""
    
    print("🔍 Testing CSP Implementation")
    print("=" * 50)
    
    # Test 1: Check CSP status endpoint
    print("\n1. Testing CSP Status Endpoint...")
    try:
        response = requests.get(f"{base_url}/csp-status", timeout=10)
        if response.status_code == 200:
            csp_status = response.json()
            print("✅ CSP Status Endpoint Working")
            print(f"   - CSP Enabled: {csp_status.get('csp_enabled')}")
            print(f"   - Template Version: {csp_status.get('template_version')}")
            print(f"   - Inline Scripts: {csp_status.get('using_inline_scripts')}")
            print(f"   - Inline Styles: {csp_status.get('using_inline_styles')}")
        else:
            print(f"❌ CSP Status Endpoint Failed: {response.status_code}")
    except Exception as e:
        print(f"❌ CSP Status Endpoint Error: {e}")
    
    # Test 2: Check live session view CSP headers
    print("\n2. Testing Live Session View CSP Headers...")
    try:
        # This will likely fail without authentication, but we can check headers
        response = requests.get(f"{base_url}/live_session_test/1/view", timeout=10)
        csp_header = response.headers.get('Content-Security-Policy')
        
        if csp_header:
            print("✅ CSP Header Present")
            
            # Check for unsafe-inline (should NOT be present)
            if "'unsafe-inline'" in csp_header:
                print("❌ CSP contains 'unsafe-inline' - should be removed for CSP-safe template")
            else:
                print("✅ CSP does not contain 'unsafe-inline'")
            
            # Check for Socket.IO allowance
            if "cdn.socket.io" in csp_header:
                print("✅ Socket.IO CDN is allowed")
            else:
                print("❌ Socket.IO CDN not found in CSP")
            
            # Check for WebRTC support
            if "blob:" in csp_header and "mediastream:" in csp_header:
                print("✅ WebRTC (blob/mediastream) is allowed")
            else:
                print("❌ WebRTC support may be insufficient")
            
            print(f"\n   CSP Header: {csp_header[:100]}...")
        else:
            print("❌ No CSP Header Found")
            
    except Exception as e:
        print(f"❌ Live Session View Test Error: {e}")
    
    # Test 3: Check if CSP-safe template is being used
    print("\n3. Testing Template Content...")
    try:
        response = requests.get(f"{base_url}/live_session_test/1/view", timeout=10)
        content = response.text
        
        # Check for CSP-safe indicators
        if "CSP-safe version" in content:
            print("✅ CSP-safe template is being used")
        else:
            print("❌ CSP-safe template may not be active")
        
        # Check for meta tags instead of inline scripts
        if '<meta name="session-id"' in content:
            print("✅ Configuration moved to meta tags")
        else:
            print("❌ Configuration meta tags not found")
        
        # Check for absence of inline scripts with session data
        if "window.liveSession.id" not in content:
            print("✅ Inline session configuration removed")
        else:
            print("❌ Inline session configuration still present")
            
        # Check for new config script
        if "live_session_config.js" in content:
            print("✅ New configuration script included")
        else:
            print("❌ Configuration script missing")
            
    except Exception as e:
        print(f"❌ Template Content Test Error: {e}")
    
    print("\n" + "=" * 50)
    print("🎯 CSP Implementation Test Complete")
    
    # Recommendations
    print("\n📋 Recommendations:")
    print("1. Check browser console for CSP violations")
    print("2. Test live session functionality thoroughly")
    print("3. Verify WebRTC, chat, and tips work correctly")
    print("4. Monitor /csp-report endpoint for violations")

if __name__ == "__main__":
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5000"
    test_csp_implementation(base_url)
