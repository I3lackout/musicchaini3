#!/usr/bin/env python3
"""
Test Cash Claim Integration with Scoreboard
This script tests the cash claim blockchain integration and scoreboard aggregation
"""

import requests
import json
from datetime import datetime, timezone, timedelta

def test_cash_claim_api_endpoints():
    """Test the cash claim API endpoints"""
    
    base_url = "http://localhost:5000"
    
    print("Testing Cash Claim API Endpoints...")
    print("=" * 50)
    
    # Test 1: Daily cash claims
    print("\n1. Testing /api/cash-claims/daily")
    try:
        response = requests.get(f"{base_url}/api/cash-claims/daily", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"   Status: OK")
            print(f"   Date: {data.get('date')}")
            claims = data.get('cash_claims', {})
            print(f"   Daily Claims: {claims.get('daily', {}).get('count', 0)}")
            print(f"   Generation Claims: {claims.get('generation', {}).get('count', 0)}")
            print(f"   Combined Claims: {claims.get('combined', {}).get('count', 0)}")
        else:
            print(f"   Status: {response.status_code}")
            print(f"   Error: {response.text}")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 2: Scoreboard cash claims
    print("\n2. Testing /api/cash-claims/scoreboard")
    try:
        response = requests.get(f"{base_url}/api/cash-claims/scoreboard?days=3", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"   Status: OK")
            print(f"   Period: {data.get('period')}")
            print(f"   Days returned: {len(data.get('data', []))}")
            
            # Show summary for each day
            for day_data in data.get('data', []):
                date = day_data.get('date')
                total_claims = day_data.get('total_claims', 0)
                total_mccc = day_data.get('total_mccc', 0)
                print(f"   {date}: {total_claims} claims, {total_mccc:.6f} McCC")
        else:
            print(f"   Status: {response.status_code}")
            print(f"   Error: {response.text}")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 3: Test with specific date
    print("\n3. Testing with specific date")
    test_date = (datetime.now(timezone.utc) - timedelta(days=1)).strftime('%Y-%m-%d')
    try:
        response = requests.get(f"{base_url}/api/cash-claims/daily?date={test_date}", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"   Status: OK")
            print(f"   Date: {data.get('date')}")
            claims = data.get('cash_claims', {})
            totals = claims.get('totals', {})
            print(f"   Total Claims: {totals.get('total_claims', 0)}")
            print(f"   Total McCC: {totals.get('total_mccc', 0):.6f}")
        else:
            print(f"   Status: {response.status_code}")
            print(f"   Error: {response.text}")
    except Exception as e:
        print(f"   Error: {e}")

def test_cash_claim_aggregation_function():
    """Test the aggregate_cash_claim_data function directly"""
    
    print("\n\nTesting Cash Claim Aggregation Function...")
    print("=" * 50)
    
    try:
        # Import the function
        import sys
        sys.path.append('/home/i3lackout/Documents/musicchaini3_backup_extracted')
        
        from app import aggregate_cash_claim_data
        from datetime import datetime, timezone, timedelta
        
        # Test aggregation for last 24 hours
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(days=1)
        
        print(f"\nTesting aggregation from {start_time} to {end_time}")
        
        totals = aggregate_cash_claim_data(start_time, end_time)
        
        print(f"Results:")
        print(f"  Daily Claims: {totals.get('claims_daily', 0)}")
        print(f"  Generation Claims: {totals.get('claims_generation', 0)}")
        print(f"  Combined Claims: {totals.get('claims_combined', 0)}")
        print(f"  Daily McCC: {totals.get('claims_mccc_daily', 0):.6f}")
        print(f"  Generation McCC: {totals.get('claims_mccc_generation', 0):.6f}")
        print(f"  Combined McCC: {totals.get('claims_mccc_combined', 0):.6f}")
        
    except Exception as e:
        print(f"Error testing aggregation function: {e}")
        import traceback
        traceback.print_exc()

def test_blockchain_scoreboard_data():
    """Test the get_blockchain_scoreboard_data function"""
    
    print("\n\nTesting Blockchain Scoreboard Data Function...")
    print("=" * 50)
    
    try:
        # Import the function
        import sys
        sys.path.append('/home/i3lackout/Documents/musicchaini3_backup_extracted')
        
        from app import get_blockchain_scoreboard_data
        from datetime import datetime, timezone, timedelta
        
        # Test for last 24 hours
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(days=1)
        
        print(f"\nTesting scoreboard data from {start_time} to {end_time}")
        
        totals = get_blockchain_scoreboard_data(start_time, end_time)
        
        print(f"Results:")
        print(f"  Total Claims: {totals.get('claims', 0)}")
        print(f"  Daily Claims: {totals.get('claims_daily', 0)}")
        print(f"  Generation Claims: {totals.get('claims_generation', 0)}")
        print(f"  Combined Claims: {totals.get('claims_combined', 0)}")
        print(f"  Total McCC: {totals.get('mccc', 0):.6f}")
        print(f"  Total FUEL: {totals.get('fuel', 0):.6f}")
        print(f"  Total GAS: {totals.get('gas', 0):.6f}")
        
    except Exception as e:
        print(f"Error testing scoreboard data function: {e}")
        import traceback
        traceback.print_exc()

def test_database_cash_claim_blocks():
    """Test direct database query for cash claim blocks"""
    
    print("\n\nTesting Database Cash Claim Blocks...")
    print("=" * 50)
    
    try:
        # Import database models
        import sys
        sys.path.append('/home/i3lackout/Documents/musicchaini3_backup_extracted')
        
        from app import app, db
        from sqlalchemy import text
        from datetime import datetime, timezone, timedelta
        
        with app.app_context():
            # Query for cash claim blocks in last 7 days
            start_time = datetime.now(timezone.utc) - timedelta(days=7)
            
            query = text("""
                SELECT id, block_type, creator_id, timestamp, data
                FROM blocks 
                WHERE timestamp >= :start_time
                AND block_type IN ('daily', 'generation', 'daily_and_generation')
                ORDER BY timestamp DESC
                LIMIT 10
            """)
            
            result = db.session.execute(query, {'start_time': start_time})
            blocks = result.fetchall()
            
            print(f"\nFound {len(blocks)} cash claim blocks in last 7 days:")
            
            for block in blocks:
                print(f"  Block #{block.id}: {block.block_type} by User {block.creator_id} at {block.timestamp}")
                
                # Try to parse the data
                try:
                    data = json.loads(block.data) if isinstance(block.data, str) else block.data
                    if isinstance(data, dict) and 'rewards' in data:
                        rewards = data.get('rewards', {})
                        total_rewards = rewards.get('total', {})
                        print(f"    Rewards: McCC={total_rewards.get('McCC', 0):.6f}, FUEL={total_rewards.get('FUEL', 0):.6f}, GAS={total_rewards.get('GAS', 0):.6f}")
                except Exception as e:
                    print(f"    Error parsing data: {e}")
            
    except Exception as e:
        print(f"Error querying database: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Main test function"""
    
    print("Cash Claim Integration Test Suite")
    print("=" * 60)
    print("This test suite verifies that cash claim data is properly")
    print("integrated with the scoreboard system.")
    print()
    
    # Test 1: Database blocks
    test_database_cash_claim_blocks()
    
    # Test 2: Aggregation function
    test_cash_claim_aggregation_function()
    
    # Test 3: Scoreboard data function
    test_blockchain_scoreboard_data()
    
    # Test 4: API endpoints (if server is running)
    test_cash_claim_api_endpoints()
    
    print("\n" + "=" * 60)
    print("Test suite completed!")
    print("\nNext steps:")
    print("1. If tests pass, the cash claim integration is working correctly")
    print("2. If tests fail, check the error messages and fix accordingly")
    print("3. Test the actual cash claim functionality in the web interface")
    print("4. Verify that scoreboard history entries are being created correctly")

if __name__ == "__main__":
    main()
