#!/usr/bin/env python3
"""
Test script to verify SIA interactions work correctly for MCCC, FUEL, and GAS
"""
import requests
import json

# Configuration
BASE_URL = "http://152.53.122.73:5000"
LOGIN_URL = f"{BASE_URL}/login"
SIA_URL = f"{BASE_URL}/live_session_economics/interact"

# Test credentials (you may need to update these)
TEST_USER = {
    "username": "testuser",  # Replace with actual username
    "password": "testpass"   # Replace with actual password
}

def login():
    """Login and get session cookie"""
    session = requests.Session()
    
    # Get login page first (may be needed for CSRF)
    response = session.get(LOGIN_URL)
    if response.status_code != 200:
        print(f"Failed to get login page: {response.status_code}")
        return None
    
    # Login
    login_data = {
        "username": TEST_USER["username"],
        "password": TEST_USER["password"],
        "remember": False
    }
    
    response = session.post(LOGIN_URL, data=login_data, allow_redirects=False)
    
    # Check if login successful (redirect to dashboard or other page)
    if response.status_code in [302, 303]:
        print("✅ Login successful")
        return session
    else:
        print(f"❌ Login failed with status {response.status_code}")
        print(f"Response: {response.text[:500]}")
        return None

def test_sia_interaction(session, resource_type, session_id=1):
    """Test SIA interaction with specified resource type"""
    sia_data = {
        "interaction_type": "send",
        "resource_type": resource_type,
        "amount": 10,
        "message": f"Test {resource_type} interaction"
    }
    
    response = session.post(f"{SIA_URL}/{session_id}", 
                           json=sia_data,
                           headers={"Content-Type": "application/json"})
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ {resource_type} SIA successful: {result}")
        return True
    else:
        print(f"❌ {resource_type} SIA failed with status {response.status_code}")
        print(f"Response: {response.text}")
        return False

def main():
    print("🧪 Testing SIA interactions for MCCC, FUEL, and GAS")
    print("=" * 50)
    
    # Login
    session = login()
    if not session:
        print("❌ Cannot proceed without login")
        return
    
    # Test each resource type
    resources = ["MCCC", "FUEL", "GAS"]
    results = {}
    
    for resource in resources:
        print(f"\n🔍 Testing {resource} interaction...")
        results[resource] = test_sia_interaction(session, resource)
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Results:")
    for resource, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"  {resource}: {status}")
    
    if all(results.values()):
        print("\n🎉 All tests passed!")
    else:
        print("\n⚠️ Some tests failed")

if __name__ == "__main__":
    main()
