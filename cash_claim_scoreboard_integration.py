#!/usr/bin/env python3
"""
Enhance Cash Claim Integration with Scoreboard System
Add specific tracking for 3 cash claim block types:
1. Daily claims (1 day)
2. Generation claims (3 day) 
3. Combined claims (both as one)
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import BlockModel as _BlockModel
from sqlalchemy import text
import json
from datetime import datetime, timedelta, timezone

def enhance_cash_claim_scoreboard_tracking():
    """
    Enhance the scoreboard system to properly track cash claim blocks
    """
    
    print("Enhancing cash claim scoreboard integration...")
    
    # Check if scoreboard history table has cash claim columns
    with app.app_context():
        try:
            inspector = db.inspect(db.engine)
            table_name = 'scoreboard_history_new'
            
            if table_name in inspector.get_table_names():
                columns = {col['name'] for col in inspector.get_columns(table_name)}
                print(f"Existing columns: {columns}")
                
                # Add missing cash claim tracking columns
                missing_columns = {
                    'claims_daily': 'INTEGER DEFAULT 0',
                    'claims_generation': 'INTEGER DEFAULT 0', 
                    'claims_combined': 'INTEGER DEFAULT 0',
                    'claims_mccc_daily': 'FLOAT DEFAULT 0.0',
                    'claims_mccc_generation': 'FLOAT DEFAULT 0.0',
                    'claims_mccc_combined': 'FLOAT DEFAULT 0.0',
                    'claims_fuel_daily': 'FLOAT DEFAULT 0.0',
                    'claims_fuel_generation': 'FLOAT DEFAULT 0.0',
                    'claims_fuel_combined': 'FLOAT DEFAULT 0.0',
                    'claims_gas_daily': 'FLOAT DEFAULT 0.0',
                    'claims_gas_generation': 'FLOAT DEFAULT 0.0',
                    'claims_gas_combined': 'FLOAT DEFAULT 0.0'
                }
                
                for column_name, column_def in missing_columns.items():
                    if column_name not in columns:
                        with db.engine.connect() as conn:
                            conn.execute(text(f"""
                                ALTER TABLE {table_name} 
                                ADD COLUMN {column_name} {column_def}
                            """))
                        print(f"Added {column_name} column to {table_name}")
                    else:
                        print(f"{column_name} column already exists in {table_name}")
                        
        except Exception as e:
            print(f"Error checking/adding columns: {e}")

def create_cash_claim_aggregation_function():
    """
    Create a function to aggregate cash claim data from blockchain blocks
    """
    
    function_code = '''
def aggregate_cash_claim_data(start_time, end_time):
    """
    Aggregate cash claim data from blockchain blocks for a given time period
    Returns totals for each claim type
    """
    from sqlalchemy import text
    import json
    
    totals = {
        'claims_daily': 0,
        'claims_generation': 0,
        'claims_combined': 0,
        'claims_mccc_daily': 0.0,
        'claims_mccc_generation': 0.0,
        'claims_mccc_combined': 0.0,
        'claims_fuel_daily': 0.0,
        'claims_fuel_generation': 0.0,
        'claims_fuel_combined': 0.0,
        'claims_gas_daily': 0.0,
        'claims_gas_generation': 0.0,
        'claims_gas_combined': 0.0,
    }
    
    # Get all cash claim blocks in the time period
    query = text("""
        SELECT id, block_type, data, timestamp 
        FROM blocks 
        WHERE timestamp >= :start_time AND timestamp < :end_time
        AND block_type IN ('daily', 'generation', 'daily_and_generation')
        ORDER BY timestamp
    """)
    
    blocks = db.session.execute(query, {
        'start_time': start_time,
        'end_time': end_time
    }).fetchall()
    
    for block in blocks:
        try:
            data = json.loads(block.data) if isinstance(block.data, str) else block.data
            
            if isinstance(data, dict) and 'rewards' in data:
                rewards = data.get('rewards', {})
                daily_rewards = rewards.get('daily', {})
                generation_rewards = rewards.get('generation', {})
                total_rewards = rewards.get('total', {})
                
                if block.block_type == 'daily':
                    totals['claims_daily'] += 1
                    totals['claims_mccc_daily'] += float(daily_rewards.get('McCC', 0))
                    totals['claims_fuel_daily'] += float(daily_rewards.get('FUEL', 0))
                    totals['claims_gas_daily'] += float(daily_rewards.get('GAS', 0))
                    
                elif block.block_type == 'generation':
                    totals['claims_generation'] += 1
                    totals['claims_mccc_generation'] += float(generation_rewards.get('McCC', 0))
                    totals['claims_fuel_generation'] += float(generation_rewards.get('FUEL', 0))
                    totals['claims_gas_generation'] += float(generation_rewards.get('GAS', 0))
                    
                elif block.block_type == 'daily_and_generation':
                    totals['claims_combined'] += 1
                    totals['claims_mccc_combined'] += float(total_rewards.get('McCC', 0))
                    totals['claims_fuel_combined'] += float(total_rewards.get('FUEL', 0))
                    totals['claims_gas_combined'] += float(total_rewards.get('GAS', 0))
                    
        except Exception as e:
            print(f"Error processing cash claim block {block.id}: {e}")
            continue
    
    return totals

def update_scoreboard_with_cash_claims(target_date):
    """
    Update scoreboard history entry with cash claim data
    """
    from app import _upsert_scoreboard_history_entry
    
    start_time = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_time = start_time + timedelta(days=1)
    
    # Get cash claim totals
    cash_totals = aggregate_cash_claim_data(start_time, end_time)
    
    # Get existing totals from other sources
    existing_totals = aggregate_daily_data(start_time, end_time)
    
    # Merge cash claim totals
    existing_totals.update(cash_totals)
    
    # Update scoreboard history
    entry, created = _upsert_scoreboard_history_entry(target_date, existing_totals)
    
    print(f"Updated scoreboard for {target_date}:")
    print(f"  Daily claims: {cash_totals['claims_daily']} ({cash_totals['claims_mccc_daily']:.6f} McCC)")
    print(f"  Generation claims: {cash_totals['claims_generation']} ({cash_totals['claims_mccc_generation']:.6f} McCC)")
    print(f"  Combined claims: {cash_totals['claims_combined']} ({cash_totals['claims_mccc_combined']:.6f} McCC)")
    
    return entry, created
'''
    
    # Write the function to a file for manual integration
    with open('cash_claim_scoreboard_functions.py', 'w') as f:
        f.write(function_code)
    
    print("Created cash claim aggregation functions")
    return function_code

def create_daily_cash_claim_job():
    """
    Create a scheduled job to run daily and aggregate cash claim data
    """
    
    job_code = '''
# Add to app.py - daily job to aggregate cash claim data
from apscheduler.schedulers.background import BackgroundScheduler
import atexit

def daily_cash_claim_aggregation():
    """Daily job to aggregate cash claim data for scoreboard"""
    try:
        from app import app, update_scoreboard_with_cash_claims
        from datetime import datetime, timezone, timedelta
        
        with app.app_context():
            # Process yesterday's data (today's data might not be complete)
            yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)
            
            entry, created = update_scoreboard_with_cash_claims(yesterday)
            
            if created:
                print(f"Created new scoreboard entry for {yesterday}")
            else:
                print(f"Updated existing scoreboard entry for {yesterday}")
                
    except Exception as e:
        print(f"Error in daily cash claim aggregation: {e}")

# Schedule the job to run daily at 2 AM UTC
scheduler = BackgroundScheduler()
scheduler.add_job(
    func=daily_cash_claim_aggregation,
    trigger='cron',
    hour=2,
    minute=0,
    id='daily_cash_claim_aggregation'
)
scheduler.start()

# Shut down the scheduler when the app exits
atexit.register(lambda: scheduler.shutdown())
'''
    
    with open('daily_cash_claim_job.py', 'w') as f:
        f.write(job_code)
    
    print("Created daily cash claim aggregation job")
    return job_code

def test_cash_claim_integration():
    """
    Test the cash claim integration with current blockchain data
    """
    
    print("Testing cash claim integration...")
    
    with app.app_context():
        # Test with today's data
        today = datetime.now(timezone.utc).date()
        start_time = datetime.combine(today, datetime.min.time()).replace(tzinfo=timezone.utc)
        end_time = start_time + timedelta(days=1)
        
        # Get cash claim blocks
        query = text("""
            SELECT id, block_type, data, timestamp 
            FROM blocks 
            WHERE timestamp >= :start_time AND timestamp < :end_time
            AND block_type IN ('daily', 'generation', 'daily_and_generation')
            ORDER BY timestamp
        """)
        
        blocks = db.session.execute(query, {
            'start_time': start_time,
            'end_time': end_time
        }).fetchall()
        
        print(f"Found {len(blocks)} cash claim blocks for today")
        
        for block in blocks:
            try:
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                rewards = data.get('rewards', {})
                total = rewards.get('total', {})
                
                print(f"Block #{block.id} ({block.block_type}): McCC={total.get('McCC', 0):.6f}")
                
            except Exception as e:
                print(f"Error processing block {block.id}: {e}")

def main():
    """Main implementation function"""
    
    print("Enhancing Cash Claim Scoreboard Integration...")
    print("=" * 50)
    
    # Step 1: Add database columns
    enhance_cash_claim_scoreboard_tracking()
    
    # Step 2: Create aggregation functions
    create_cash_claim_aggregation_function()
    
    # Step 3: Create daily job
    create_daily_cash_claim_job()
    
    # Step 4: Test integration
    test_cash_claim_integration()
    
    print("\nCash Claim Scoreboard Integration Complete!")
    print("\nNext steps:")
    print("1. Manually integrate the functions from cash_claim_scoreboard_functions.py into app.py")
    print("2. Add the daily job from daily_cash_claim_job.py to app.py")
    print("3. Test with real cash claim transactions")
    print("4. Verify scoreboard displays cash claim data correctly")

if __name__ == "__main__":
    main()
