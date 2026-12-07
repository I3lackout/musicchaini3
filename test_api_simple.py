#!/usr/bin/env python3
"""
Simple test to check live session API endpoints
"""
import requests
import json

BASE_URL = "http://localhost:5000"

def test_api_endpoints():
    """Test if API endpoints are accessible"""
    
    # Check if we can access the live session list
    print("Testing live sessions list...")
    try:
        response = requests.get(f"{BASE_URL}/api/live_sessions")
        print(f"Live sessions list status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Active sessions: {len(data.get('sessions', []))}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Check if we can create a session (might require auth)
    print("\nTesting session creation endpoint...")
    try:
        session_data = {
            "title": "Test Session",
            "description": "Test",
            "session_type": "music"
        }
        response = requests.post(f"{BASE_URL}/api/live_session/create", 
                               json=session_data,
                               headers={"Content-Type": "application/json"})
        print(f"Create session status: {response.status_code}")
        if response.status_code != 200:
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Check the logs for any watchtime updates
    print("\nChecking recent logs...")
    try:
        with open("watchtime_fixed.log", "r") as f:
            lines = f.readlines()
            # Show last 10 lines
            for line in lines[-10:]:
                if "📊" in line or "Updated resources" in line or "watch" in line.lower():
                    print(f"Log: {line.strip()}")
    except Exception as e:
        print(f"Could not read logs: {e}")

if __name__ == "__main__":
    test_api_endpoints()
