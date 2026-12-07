#!/usr/bin/env python3
"""
Test external connectivity to MusicChain
"""
import requests
import json

def test_external_connectivity():
    """Test if MusicChain is accessible externally"""
    
    print("🌐 Testing external connectivity...")
    
    # Test from server itself (should work)
    try:
        response = requests.get('http://localhost:5000/api/I3lockchain', timeout=10)
        print(f"  ✅ Local Flask API: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"    📊 Overview keys: {list(data.get('overview', {}).keys())}")
    except Exception as e:
        print(f"  ❌ Local Flask API failed: {e}")
    
    # Test HTTPS from server (should work)
    try:
        response = requests.get('https://musicchaini3.com/api/I3lockchain', timeout=10, verify=False)
        print(f"  ✅ HTTPS API: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"    📊 Overview keys: {list(data.get('overview', {}).keys())}")
    except Exception as e:
        print(f"  ❌ HTTPS API failed: {e}")
    
    # Test basic HTTPS
    try:
        response = requests.get('https://musicchaini3.com/', timeout=10, verify=False)
        print(f"  ✅ HTTPS Homepage: {response.status_code}")
    except Exception as e:
        print(f"  ❌ HTTPS Homepage failed: {e}")

def main():
    """Main test function"""
    
    print("🚀 External Connectivity Test")
    print("=" * 30)
    
    test_external_connectivity()
    
    print(f"\n🎯 If HTTPS tests work from server but not externally:")
    print(f"  🔥 Check firewall rules: ufw status")
    print(f"  🔥 Check if port 443 is open: netstat -tlnp | grep :443")
    print(f"  🔥 Test from external device: curl https://musicchaini3.com/api/I3lockchain")

if __name__ == "__main__":
    main()
