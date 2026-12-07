#!/usr/bin/env python3
"""
Minimal Cash Claim Test - Focus on core functionality
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/musicchaini3_backup_extracted')

# Set environment variables
os.environ['FLASK_ENV'] = 'development'

from app import app, db
from sqlalchemy import text
from datetime import datetime, timezone, timedelta
import json

def test_database_cash_claim_blocks():
    """Test direct database query for cash claim blocks"""
    
    print("Testing Database Cash Claim Blocks...")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Query for cash claim blocks in last 30 days
            start_time = datetime.now(timezone.utc) - timedelta(days=30)
            
            query = text("""
                SELECT id, block_type, creator_id, timestamp, data
                FROM blocks 
                WHERE timestamp >= :start_time
                AND block_type IN ('daily', 'generation', 'daily_and_generation')
                ORDER BY timestamp DESC
                LIMIT 20
            """)
            
            result = db.session.execute(query, {'start_time': start_time})
            blocks = result.fetchall()
            
            print(f"\nFound {len(blocks)} cash claim blocks in last 30 days:")
            
            if len(blocks) == 0:
                print("  No cash claim blocks found.")
                print("  This is expected if no users have claimed cash recently.")
                return False
            
            for block in blocks:
                print(f"  Block #{block.id}: {block.block_type} by User {block.creator_id} at {block.timestamp}")
                
                # Try to parse the data
                try:
                    data = json.loads(block.data) if isinstance(block.data, str) else block.data
                    if isinstance(data, dict) and 'rewards' in data:
                        rewards = data.get('rewards', {})
                        total_rewards = rewards.get('total', {})
                        print(f"    Rewards: McCC={total_rewards.get('McCC', 0):.6f}, FUEL={total_rewards.get('FUEL', 0):.6f}, GAS={total_rewards.get('GAS', 0):.6f}")
                        
                        # Show tier information
                        tier = data.get('tier', 'Unknown')
                        print(f"    Tier: {tier}")
                except Exception as e:
                    print(f"    Error parsing data: {e}")
            
            return True
            
        except Exception as e:
            print(f"Error querying database: {e}")
            import traceback
            traceback.print_exc()
            return False

def test_aggregate_cash_claim_data():
    """Test the aggregate_cash_claim_data function"""
    
    print("\n\nTesting Cash Claim Aggregation Function...")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Import the function
            from app import aggregate_cash_claim_data
            
            # Test aggregation for last 7 days
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(days=7)
            
            print(f"\nTesting aggregation from {start_time} to {end_time}")
            
            totals = aggregate_cash_claim_data(start_time, end_time)
            
            print(f"Results:")
            print(f"  Daily Claims: {totals.get('claims_daily', 0)}")
            print(f"  Generation Claims: {totals.get('claims_generation', 0)}")
            print(f"  Combined Claims: {totals.get('claims_combined', 0)}")
            print(f"  Daily McCC: {totals.get('claims_mccc_daily', 0):.6f}")
            print(f"  Generation McCC: {totals.get('claims_mccc_generation', 0):.6f}")
            print(f"  Combined McCC: {totals.get('claims_mccc_combined', 0):.6f}")
            
            total_claims = totals.get('claims_daily', 0) + totals.get('claims_generation', 0) + totals.get('claims_combined', 0)
            
            if total_claims == 0:
                print("\n  No cash claims found in the last 7 days.")
                print("  This is normal if no users have claimed cash recently.")
                return False
            else:
                print(f"\n  Found {total_claims} cash claims in the last 7 days!")
                return True
            
        except Exception as e:
            print(f"Error testing aggregation function: {e}")
            import traceback
            traceback.print_exc()
            return False

def test_blockchain_scoreboard_data():
    """Test the get_blockchain_scoreboard_data function"""
    
    print("\n\nTesting Blockchain Scoreboard Data Function...")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Import the function
            from app import get_blockchain_scoreboard_data
            
            # Test for last 7 days
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(days=7)
            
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
            
            total_claims = (totals.get('claims_daily', 0) + 
                          totals.get('claims_generation', 0) + 
                          totals.get('claims_combined', 0))
            
            if total_claims == 0:
                print("\n  No claims found in scoreboard data.")
                print("  This is normal if no users have claimed cash recently.")
                return False
            else:
                print(f"\n  Found {total_claims} cash claims in scoreboard data!")
                return True
            
        except Exception as e:
            print(f"Error testing scoreboard data function: {e}")
            import traceback
            traceback.print_exc()
            return False

def test_scoreboard_history_direct():
    """Test scoreboard history entries with direct SQL"""
    
    print("\n\nTesting Scoreboard History (Direct SQL)...")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Use direct SQL to avoid model issues
            query = text("""
                SELECT date, claims_1day, claims_3day, mccc, fuel, gas
                FROM scoreboard_history_new 
                ORDER BY date DESC 
                LIMIT 7
            """)
            
            result = db.session.execute(query)
            entries = result.fetchall()
            
            print(f"\nFound {len(entries)} recent scoreboard history entries:")
            
            if len(entries) == 0:
                print("  No scoreboard history entries found.")
                return False
            
            for entry in entries:
                print(f"  Date: {entry.date}")
                print(f"    Claims 1Day: {entry.claims_1day}")
                print(f"    Claims 3Day: {entry.claims_3day}")
                print(f"    McCC: {entry.mccc:.6f}")
                print(f"    FUEL: {entry.fuel:.6f}")
                print(f"    GAS: {entry.gas:.6f}")
                print()
            
            return True
            
        except Exception as e:
            print(f"Error testing scoreboard history: {e}")
            import traceback
            traceback.print_exc()
            return False

def main():
    """Main test function"""
    
    print("Cash Claim Integration Test (Minimal Version)")
    print("=" * 60)
    print("This test verifies the core cash claim integration functionality")
    print()
    
    results = []
    
    # Test 1: Database blocks
    results.append(("Database Cash Claim Blocks", test_database_cash_claim_blocks()))
    
    # Test 2: Aggregation function
    results.append(("Cash Claim Aggregation Function", test_aggregate_cash_claim_data()))
    
    # Test 3: Scoreboard data function
    results.append(("Blockchain Scoreboard Data Function", test_blockchain_scoreboard_data()))
    
    # Test 4: Scoreboard history
    results.append(("Scoreboard History (Direct SQL)", test_scoreboard_history_direct()))
    
    print("\n" + "=" * 60)
    print("Test Results Summary:")
    print("=" * 60)
    
    for test_name, result in results:
        status = "PASS" if result else "FAIL (no data)"
        print(f"{test_name}: {status}")
    
    print("\nSummary:")
    print("- If tests show 'FAIL (no data)', that's normal if no users have claimed recently")
    print("- The integration is working if the functions run without SQL errors")
    print("- To test with actual data, have a user claim cash through the web interface")
    print("- Then run this test again to see the cash claim data in action")

if __name__ == "__main__":
    main()
