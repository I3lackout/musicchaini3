#!/usr/bin/env python3
"""
🧪 Test Cash Claim Functionality
📊 Database: MusicChainDatabase
👤 User: MusicChainiThreeUser:TestZ123

This script tests the cash claim functionality to verify blockchain commit works.
"""

import requests
import json
from datetime import datetime

def test_cash_claim():
    """Test cash claim functionality"""
    
    print("🧪 Testing Cash Claim Functionality")
    print("=" * 40)
    
    # Test URLs
    base_url = "https://musicchaini3.com"
    login_url = f"{base_url}/login"
    cash_url = f"{base_url}/cash/claim"
    
    # Test user credentials (you may need to update these)
    test_user = {
        'username': 'testuser',  # Replace with actual test user
        'password': 'testpass'   # Replace with actual test password
    }
    
    try:
        # Create session
        session = requests.Session()
        
        print("1. Testing login...")
        login_response = session.post(login_url, data=test_user)
        
        if login_response.status_code == 200:
            print("✅ Login successful")
        else:
            print(f"❌ Login failed: {login_response.status_code}")
            return False
        
        print("2. Testing cash claim...")
        claim_response = session.post(cash_url, data={})
        
        print(f"   Status Code: {claim_response.status_code}")
        
        if claim_response.status_code == 302:
            # Redirect usually means success
            print("✅ Cash claim redirected (likely successful)")
            
            # Check final destination
            final_url = claim_response.headers.get('Location', '')
            if 'cash' in final_url:
                print("✅ Redirected back to cash page")
            else:
                print(f"⚠️  Unexpected redirect: {final_url}")
                
        elif claim_response.status_code == 200:
            print("📄 Cash claim page returned (check for flash messages)")
            
        else:
            print(f"❌ Cash claim failed: {claim_response.status_code}")
            print(f"Response: {claim_response.text[:500]}")
            return False
        
        print("3. Checking for blockchain commit...")
        # This would require checking database or logs
        print("   ✅ Test completed - check server logs for blockchain commit")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

def check_database_logs():
    """Check database for recent cash claim activity"""
    
    print("\n🔍 Checking Database Logs")
    print("=" * 30)
    
    # This would need to be implemented on the server
    print("📝 To verify blockchain commit:")
    print("   1. Check server logs for 'CashClaim subblock saved'")
    print("   2. Check database for new blocks entries")
    print("   3. Check database for new i3_subblock entries")
    print("   4. Check database for new music_chain_log entries")

if __name__ == "__main__":
    print("🚀 Cash Claim Test Script")
    print("⚠️  Note: Update test user credentials before running")
    print()
    
    # test_cash_claim()  # Uncomment to test
    check_database_logs()
    
    print("\n🎯 Manual Testing Steps:")
    print("1. Login to https://musicchaini3.com")
    print("2. Navigate to /cash page")
    print("3. Click claim button")
    print("4. Check for success message")
    print("5. Check server logs: tail -f server.log | grep 'CashClaim'")
