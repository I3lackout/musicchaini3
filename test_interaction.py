#!/usr/bin/env python3
"""
Test script for live session interaction API
"""

import requests
import json

# Test the interaction endpoint
def test_interaction():
    url = "http://localhost:5000/api/live_session/1/interact"
    
    # Test data for a love interaction
    test_data = {
        "interaction_type": "love",
        "resource_type": "MCCC",
        "amount": 1.0,
        "message": "Test interaction"
    }
    
    try:
        # First try without authentication (should fail)
        response = requests.post(url, json=test_data)
        print(f"Without auth - Status: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 401:
            print("✅ Authentication required (expected)")
        
    except requests.exceptions.ConnectionError:
        print("❌ Server not accessible")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_interaction()
