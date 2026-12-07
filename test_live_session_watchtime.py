#!/usr/bin/env python3
"""
Test script to verify live session watchtime tracking
"""
import requests
import time
import json

BASE_URL = "http://localhost:5000"

def test_live_session_watchtime():
    """Test that watchtime is properly tracked for live sessions"""
    
    # Login as test user
    session = requests.Session()
    
    # First, login
    login_data = {
        "username": "testuser",
        "password": "testpass"
    }
    
    print("Testing login...")
    login_response = session.post(f"{BASE_URL}/login", data=login_data)
    print(f"Login status: {login_response.status_code}")
    
    if login_response.status_code != 200:
        print("Login failed, creating test user...")
        # Try to register first
        register_data = {
            "username": "testuser",
            "password": "testpass",
            "email": "test@example.com"
        }
        reg_response = session.post(f"{BASE_URL}/register", data=register_data)
        print(f"Register status: {reg_response.status_code}")
        
        # Try login again
        login_response = session.post(f"{BASE_URL}/login", data=login_data)
        print(f"Second login status: {login_response.status_code}")
        
        if login_response.status_code != 200:
            print("Could not login")
            return
    
    # Create a live session
    print("\nCreating live session...")
    session_data = {
        "title": "Test Live Session",
        "description": "Testing watchtime tracking",
        "session_type": "music"
    }
    
    create_response = session.post(f"{BASE_URL}/api/live_session/create", 
                                 json=session_data,
                                 headers={"Content-Type": "application/json"})
    
    if create_response.status_code != 200:
        print(f"Failed to create session: {create_response.text}")
        return
    
    session_info = create_response.json()
    session_id = session_info.get("session_id")
    print(f"Created session with ID: {session_id}")
    
    # Join the session
    print("\nJoining session...")
    join_response = session.post(f"{BASE_URL}/api/live_session/{session_id}/viewer/join")
    print(f"Join status: {join_response.status_code}")
    
    if join_response.status_code != 200:
        print(f"Failed to join session: {join_response.text}")
        return
    
    # Wait a bit to accumulate watch time
    print("\nWaiting 10 seconds to accumulate watch time...")
    time.sleep(10)
    
    # Check economics before leaving
    print("\nChecking economics before leaving...")
    econ_response = session.get(f"{BASE_URL}/api/live_session/{session_id}/economics")
    if econ_response.status_code == 200:
        econ_data = econ_response.json()
        user_resources = econ_data.get("user_resources", {})
        print(f"User resources before leaving: {user_resources}")
    
    # Leave the session
    print("\nLeaving session...")
    leave_response = session.post(f"{BASE_URL}/api/live_session/{session_id}/viewer/leave")
    print(f"Leave status: {leave_response.status_code}")
    
    # Check economics after leaving
    print("\nChecking economics after leaving...")
    econ_response2 = session.get(f"{BASE_URL}/api/live_session/{session_id}/economics")
    if econ_response2.status_code == 200:
        econ_data2 = econ_response2.json()
        user_resources2 = econ_data2.get("user_resources", {})
        print(f"User resources after leaving: {user_resources2}")
    
    print("\n✅ Test completed!")

if __name__ == "__main__":
    test_live_session_watchtime()
