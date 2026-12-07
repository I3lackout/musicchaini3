#!/usr/bin/env python3
"""
Simple Cash Claim Test - Test database integration without API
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
                print("  No cash claim blocks found. This is expected if no users have claimed cash recently.")
                print("  To test the integration, you need to:")
                print("  1. Have a user claim cash through the web interface")
                print("  2. Or create test cash claim blocks manually")
            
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
                        
                        # Show breakdown
                        daily_rewards = rewards.get('daily', {})
                        generation_rewards = rewards.get('generation', {})
                        if daily_rewards:
                            print(f"    Daily: McCC={daily_rewards.get('McCC', 0):.6f}")
                        if generation_rewards:
                            print(f"    Generation: McCC={generation_rewards.get('McCC', 0):.6f}")
                except Exception as e:
                    print(f"    Error parsing data: {e}")
            
        except Exception as e:
            print(f"Error querying database: {e}")
            import traceback
            traceback.print_exc()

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
            print(f"  Daily FUEL: {totals.get('claims_fuel_daily', 0):.6f}")
            print(f"  Generation FUEL: {totals.get('claims_fuel_generation', 0):.6f}")
            print(f"  Combined FUEL: {totals.get('claims_fuel_combined', 0):.6f}")
            print(f"  Daily GAS: {totals.get('claims_gas_daily', 0):.6f}")
            print(f"  Generation GAS: {totals.get('claims_gas_generation', 0):.6f}")
            print(f"  Combined GAS: {totals.get('claims_gas_combined', 0):.6f}")
            
            if totals.get('claims_daily', 0) == 0 and totals.get('claims_generation', 0) == 0 and totals.get('claims_combined', 0) == 0:
                print("\n  No cash claims found in the last 7 days.")
                print("  This is normal if no users have claimed cash recently.")
            
        except Exception as e:
            print(f"Error testing aggregation function: {e}")
            import traceback
            traceback.print_exc()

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
            print(f"  Total ITC: {totals.get('itc', 0):.6f}")
            
            # Show other metrics
            print(f"  Tracks: {totals.get('tracks', 0)}")
            print(f"  Interactions: {totals.get('interactions', 0)}")
            print(f"  Trades: {totals.get('trades', 0)}")
            
            if totals.get('claims', 0) == 0:
                print("\n  No claims found in scoreboard data.")
                print("  This is normal if no users have claimed cash recently.")
            
        except Exception as e:
            print(f"Error testing scoreboard data function: {e}")
            import traceback
            traceback.print_exc()

def test_scoreboard_history():
    """Test scoreboard history entries"""
    
    print("\n\nTesting Scoreboard History...")
    print("=" * 50)
    
    with app.app_context():
        try:
            from app import ScoreBoardHistory
            
            # Get recent scoreboard history entries
            recent_entries = ScoreBoardHistory.query.order_by(ScoreBoardHistory.date.desc()).limit(7).all()
            
            print(f"\nFound {len(recent_entries)} recent scoreboard history entries:")
            
            for entry in recent_entries:
                print(f"  Date: {entry.date}")
                print(f"    Claims 1Day: {getattr(entry, 'claims_1day', 'N/A')}")
                print(f"    Claims 3Day: {getattr(entry, 'claims_3day', 'N/A')}")
                print(f"    Claims Daily: {getattr(entry, 'claims_daily', 'N/A')}")
                print(f"    Claims Generation: {getattr(entry, 'claims_generation', 'N/A')}")
                print(f"    Claims Combined: {getattr(entry, 'claims_combined', 'N/A')}")
                print(f"    McCC: {entry.mccc:.6f}")
                print(f"    FUEL: {entry.fuel:.6f}")
                print(f"    GAS: {entry.gas:.6f}")
                print()
            
            if len(recent_entries) == 0:
                print("  No scoreboard history entries found.")
                print("  This could mean:")
                print("  1. The scoreboard history system hasn't been running")
                print("  2. No blockchain activity has occurred")
                print("  3. The database is empty")
            
        except Exception as e:
            print(f"Error testing scoreboard history: {e}")
            import traceback
            traceback.print_exc()

def main():
    """Main test function"""
    
    print("Cash Claim Integration Test (Simple Version)")
    print("=" * 60)
    print("This test verifies cash claim integration without requiring API authentication")
    print()
    
    # Test 1: Database blocks
    test_database_cash_claim_blocks()
    
    # Test 2: Aggregation function
    test_aggregate_cash_claim_data()
    
    # Test 3: Scoreboard data function
    test_blockchain_scoreboard_data()
    
    # Test 4: Scoreboard history
    test_scoreboard_history()
    
    print("\n" + "=" * 60)
    print("Test suite completed!")
    print("\nSummary:")
    print("- If all tests show 0 cash claims, that's normal if no users have claimed recently")
    print("- The integration is working if the functions run without errors")
    print("- To test with actual data, have a user claim cash through the web interface")
    print("- Then run this test again to see the cash claim data")

if __name__ == "__main__":
    main()
