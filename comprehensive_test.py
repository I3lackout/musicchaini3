#!/usr/bin/env python3
"""
Comprehensive test of all MusicChain functionality
Test each route to identify what's still not working
"""
import sys
import os
import requests
import json

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def test_server_connectivity():
    """Test if server is responding"""
    
    print("🔍 Testing server connectivity...")
    
    try:
        # Test basic connectivity
        response = requests.get('https://musicchaini3.com/', timeout=10)
        print(f"  ✅ Server responding: {response.status_code}")
        return True
    except Exception as e:
        print(f"  ❌ Server not responding: {e}")
        return False

def test_blockchain_api():
    """Test blockchain API endpoint"""
    
    print("\n🔍 Testing blockchain API...")
    
    try:
        response = requests.get('https://musicchaini3.com/api/I3lockchain', timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"  ✅ Blockchain API working: {response.status_code}")
            print(f"  📊 Overview keys: {list(data.get('overview', {}).keys())}")
            print(f"  🧱 Blocks count: {len(data.get('blocks', []))}")
            return True
        else:
            print(f"  ❌ Blockchain API error: {response.status_code}")
            return False
    except Exception as e:
        print(f"  ❌ Blockchain API failed: {e}")
        return False

def test_cash_routes():
    """Test cash claim and exchange routes"""
    
    print("\n🔍 Testing cash routes...")
    
    # Test cash claim
    try:
        response = requests.post('https://musicchaini3.com/cash/claim', timeout=10)
        print(f"  📅 Cash claim: {response.status_code}")
        if response.status_code == 200:
            print(f"  ✅ Cash claim working")
        else:
            print(f"  ⚠️  Cash claim response: {response.text[:100]}")
    except Exception as e:
        print(f"  ❌ Cash claim failed: {e}")
    
    # Test cash exchange
    try:
        exchange_data = {
            "from_currency": "mccc",
            "to_currency": "fuel",
            "amount": "0.1"
        }
        response = requests.post('https://musicchaini3.com/cash/exchange', 
                               json=exchange_data, timeout=10)
        print(f"  💱 Cash exchange: {response.status_code}")
        if response.status_code == 200:
            print(f"  ✅ Cash exchange working")
        else:
            print(f"  ⚠️  Cash exchange response: {response.text[:100]}")
    except Exception as e:
        print(f"  ❌ Cash exchange failed: {e}")

def test_track_routes():
    """Test track interaction routes"""
    
    print("\n🔍 Testing track routes...")
    
    # Test like route (will need authentication, but check if route exists)
    try:
        response = requests.post('https://musicchaini3.com/like/1', timeout=10)
        print(f"  ❤️  Like route: {response.status_code}")
        if response.status_code == 302:  # Redirect to login
            print(f"  ✅ Like route exists (redirecting to login)")
        elif response.status_code == 401:
            print(f"  ✅ Like route exists (auth required)")
        else:
            print(f"  ⚠️  Like route response: {response.text[:100]}")
    except Exception as e:
        print(f"  ❌ Like route failed: {e}")
    
    # Test download route
    try:
        response = requests.get('https://musicchaini3.com/download/1', timeout=10)
        print(f"  ⬇️  Download route: {response.status_code}")
        if response.status_code == 302:  # Redirect to login
            print(f"  ✅ Download route exists (redirecting to login)")
        elif response.status_code == 401:
            print(f"  ✅ Download route exists (auth required)")
        else:
            print(f"  ⚠️  Download route response: {response.text[:100]}")
    except Exception as e:
        print(f"  ❌ Download route failed: {e}")

def test_trading_market():
    """Test trading market route"""
    
    print("\n🔍 Testing trading market...")
    
    try:
        response = requests.get('https://musicchaini3.com/trading-market', timeout=10)
        print(f"  🏪 Trading market: {response.status_code}")
        if response.status_code == 302:  # Redirect to login
            print(f"  ✅ Trading market exists (redirecting to login)")
        elif response.status_code == 401:
            print(f"  ✅ Trading market exists (auth required)")
        else:
            print(f"  ⚠️  Trading market response: {response.text[:100]}")
    except Exception as e:
        print(f"  ❌ Trading market failed: {e}")

def check_database_status():
    """Check database connectivity"""
    
    print("\n🔍 Checking database status...")
    
    with app.app_context():
        try:
            # Test basic database connection
            result = db.session.execute(text("SELECT COUNT(*) FROM user"))
            user_count = result.fetchone()[0]
            print(f"  👥 Users in database: {user_count}")
            
            # Test MusicChainLog table
            result = db.session.execute(text("SELECT COUNT(*) FROM music_chain_log"))
            log_count = result.fetchone()[0]
            print(f"  📊 MusicChainLog entries: {log_count}")
            
            # Test transactions table
            result = db.session.execute(text("SELECT COUNT(*) FROM transactions"))
            tx_count = result.fetchone()[0]
            print(f"  💱 Transactions: {tx_count}")
            
            print(f"  ✅ Database connectivity working")
            return True
            
        except Exception as e:
            print(f"  ❌ Database error: {e}")
            return False

def main():
    """Main comprehensive test"""
    
    print("🚀 Comprehensive MusicChain Functionality Test")
    print("=" * 50)
    
    # Test server connectivity
    server_ok = test_server_connectivity()
    
    if not server_ok:
        print("\n❌ Server not responding - check if server is running")
        return
    
    # Test blockchain API
    blockchain_ok = test_blockchain_api()
    
    # Test cash routes
    test_cash_routes()
    
    # Test track routes
    test_track_routes()
    
    # Test trading market
    test_trading_market()
    
    # Check database
    db_ok = check_database_status()
    
    print("\n" + "=" * 50)
    print("🎯 Test Summary:")
    print(f"  🌐 Server: {'✅ Working' if server_ok else '❌ Not responding'}")
    print(f"  🧱 Blockchain API: {'✅ Working' if blockchain_ok else '❌ Not working'}")
    print(f"  💾 Database: {'✅ Working' if db_ok else '❌ Not working'}")
    
    print("\n📝 If routes show 302/401, they exist but require authentication")
    print("📝 If routes show 500/404, there may be issues with those specific routes")

if __name__ == "__main__":
    main()
