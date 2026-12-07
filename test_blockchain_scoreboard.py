#!/usr/bin/env python3
"""
Test the new blockchain scoreboard functionality
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timezone
import requests
import json

def test_blockchain_scoreboard():
    """
    Test the new blockchain scoreboard endpoints
    """
    print("🧪 Testing new blockchain scoreboard functionality...")
    
    # Test 1: Test specific block range #584-#588
    print("\n📊 Test 1: Fetching blocks #584-#588")
    try:
        response = requests.get('http://localhost:5000/blockchain_scoreboard?start_block_id=584&end_block_id=588')
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Success! Response:")
            print(f"   Params: {data['params']}")
            scoreboard = data['scoreboard_data']
            print(f"   McCC: {scoreboard['mccc']:.10f}")
            print(f"   FUEL: {scoreboard['fuel']:.10f}")
            print(f"   GAS:  {scoreboard['gas']:.10f}")
            print(f"   Listens: {scoreboard['listens']}")
            print(f"   Playtime: {scoreboard['playtime']:.2f}s")
        else:
            print(f"❌ Failed with status {response.status_code}: {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 2: Test today's blockchain data
    print("\n📊 Test 2: Fetching today's blockchain data")
    try:
        response = requests.get('http://localhost:5000/blockchain_scoreboard')
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Success! Today's blockchain data:")
            scoreboard = data['scoreboard_data']
            print(f"   McCC: {scoreboard['mccc']:.10f}")
            print(f"   FUEL: {scoreboard['fuel']:.10f}")
            print(f"   GAS:  {scoreboard['gas']:.10f}")
            print(f"   Listens: {scoreboard['listens']}")
            print(f"   Playtime: {scoreboard['playtime']:.2f}s")
        else:
            print(f"❌ Failed with status {response.status_code}: {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 3: Test POST request with JSON
    print("\n📊 Test 3: POST request with JSON")
    try:
        payload = {
            "start_block_id": 584,
            "end_block_id": 588
        }
        response = requests.post('http://localhost:5000/blockchain_scoreboard', json=payload)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ POST Success! Response:")
            scoreboard = data['scoreboard_data']
            print(f"   McCC: {scoreboard['mccc']:.10f}")
            print(f"   FUEL: {scoreboard['fuel']:.10f}")
            print(f"   GAS:  {scoreboard['gas']:.10f}")
        else:
            print(f"❌ POST Failed with status {response.status_code}: {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_scoreboard_page():
    """
    Test the main scoreboard page to see if it loads with blockchain data
    """
    print("\n📄 Test 4: Testing main scoreboard page")
    try:
        response = requests.get('http://localhost:5000/in-depth-score-board')
        if response.status_code == 200:
            print("✅ Scoreboard page loads successfully!")
            # Check if it contains blockchain data indicators
            if "📊 Found" in response.text:
                print("✅ Blockchain data processing indicators found in page!")
            else:
                print("⚠️ No blockchain data indicators found in page response")
        else:
            print(f"❌ Scoreboard page failed with status {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing scoreboard page: {e}")

if __name__ == "__main__":
    print("🚀 Starting blockchain scoreboard tests...")
    print("📝 Make sure the Flask app is running on localhost:5000")
    
    test_blockchain_scoreboard()
    test_scoreboard_page()
    
    print(f"\n🎯 Testing completed!")
    print(f"📋 Summary:")
    print(f"   - Added get_blockchain_scoreboard_data() function to app.py")
    print(f"   - Updated in_depth_score_board route to use blockchain data")
    print(f"   - Added /blockchain_scoreboard endpoint for specific block ranges")
    print(f"   - Can now fetch blocks #584-#588 or any other range")
    print(f"   - Scoreboard now uses real blockchain data instead of daily aggregation")
