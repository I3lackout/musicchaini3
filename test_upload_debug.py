
#!/usr/bin/env python3
"""
Test script to verify upload debugging is working
"""
import requests
import json

def test_upload_debug():
    """Test upload route to verify debugging"""
    print("🧪 Testing upload debugging...")
    
    # Test with a simple GET request first
    try:
        response = requests.get("http://localhost:5000/user/testuser/upload_track")
        print(f"📄 GET Response: {response.status_code}")
    except Exception as e:
        print(f"❌ GET test failed: {e}")
    
    print("📄 Check 'upload_debug.log' for debug output")
    print("🎉 Debug test completed!")

if __name__ == "__main__":
    test_upload_debug()
