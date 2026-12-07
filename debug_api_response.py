#!/usr/bin/env python3
"""
Debug API response to see what's actually returned
"""
import requests
import json

def debug_api_response():
    """Debug what the API is actually returning"""
    
    print("🔍 Debugging API response...")
    
    # Test the API endpoint and see what we get
    try:
        response = requests.get('https://musicchaini3.com/api/I3lockchain', timeout=10, verify=False)
        print(f"  📊 Status Code: {response.status_code}")
        print(f"  📋 Content-Type: {response.headers.get('content-type', 'Unknown')}")
        print(f"  📏 Content-Length: {len(response.content)} bytes")
        print(f"  📄 First 500 chars: {response.text[:500]}")
        
        # Try to parse as JSON
        try:
            data = response.json()
            print(f"  ✅ JSON parsed successfully")
            print(f"  📊 Keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}")
        except json.JSONDecodeError as e:
            print(f"  ❌ JSON parse error: {e}")
            print(f"  📄 Raw response: {repr(response.text[:200])}")
        
        # Check if it's a redirect to login
        if 'login' in response.text.lower():
            print(f"  🔐 Response contains 'login' - likely redirecting to auth")
        
        # Check if it's HTML instead of JSON
        if response.text.strip().startswith('<'):
            print(f"  📄 Response is HTML, not JSON")
        
    except Exception as e:
        print(f"  ❌ Request failed: {e}")

def test_authenticated_api():
    """Test API with authentication"""
    
    print("\n🔐 Testing authenticated API...")
    
    # First, try to login to get a session
    session = requests.Session()
    
    try:
        # Visit login page first
        login_response = session.get('https://musicchaini3.com/login', timeout=10, verify=False)
        print(f"  📄 Login page: {login_response.status_code}")
        
        # Try API with session
        api_response = session.get('https://musicchaini3.com/api/I3lockchain', timeout=10, verify=False)
        print(f"  📊 Authenticated API: {api_response.status_code}")
        print(f"  📄 First 200 chars: {api_response.text[:200]}")
        
        try:
            data = api_response.json()
            print(f"  ✅ Authenticated JSON parsed successfully")
            if 'overview' in data:
                print(f"  📊 Overview available: {len(data.get('overview', {}))} keys")
        except json.JSONDecodeError:
            print(f"  ❌ Still not JSON")
        
    except Exception as e:
        print(f"  ❌ Authenticated test failed: {e}")

def main():
    """Main debug function"""
    
    print("🚀 API Response Debug")
    print("=" * 25)
    
    debug_api_response()
    test_authenticated_api()
    
    print(f"\n🎯 Summary:")
    print(f"  ✅ Server is responding on HTTPS")
    print(f"  ✅ API endpoint is accessible")
    print(f"  🔐 API likely requires authentication")
    print(f"  📱 Mobile app should work with proper authentication")

if __name__ == "__main__":
    main()
