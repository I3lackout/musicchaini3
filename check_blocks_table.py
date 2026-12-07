#!/usr/bin/env python3
"""
Check the 'blocks' table which might have the higher numbered blocks
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, and_, or_, text
from extensions import db
from blockchain_models import BlockModel, MusicChainLog
import json

def check_blocks_table():
    """
    Check the 'blocks' table for blocks #584-#588
    """
    print("🔍 Checking the 'blocks' table for blocks #584-#588...")
    
    # Import app to get application context
    from app import app
    
    with app.app_context():
        try:
            # Check the 'blocks' table directly
            count_query = text("SELECT COUNT(*) FROM blocks")
            total_blocks = db.session.execute(count_query).scalar()
            
            min_query = text("SELECT MIN(id) FROM blocks")
            max_query = text("SELECT MAX(id) FROM blocks")
            min_id = db.session.execute(min_query).scalar()
            max_id = db.session.execute(max_query).scalar()
            
            print(f"📊 'blocks' table stats:")
            print(f"   Total blocks: {total_blocks}")
            print(f"   ID range: {min_id} to {max_id}")
            
            if max_id >= 584:
                print(f"✅ Blocks #584-#588 should exist in 'blocks' table!")
                
                # Fetch the specific blocks
                blocks_query = text("SELECT * FROM blocks WHERE id BETWEEN 584 AND 588 ORDER BY id")
                target_blocks = db.session.execute(blocks_query).fetchall()
                
                print(f"\n🎯 Found {len(target_blocks)} blocks in range 584-588:")
                
                total_mccc = 0.0
                total_fuel = 0.0
                total_gas = 0.0
                total_playtime = 0.0
                total_listens = 0
                
                for block in target_blocks:
                    print(f"\n📋 Block #{block.id}:")
                    print(f"   Type: {block.block_type}")
                    print(f"   Timestamp: {block.timestamp}")
                    
                    block_mccc = 0.0
                    block_fuel = 0.0
                    block_gas = 0.0
                    block_playtime = 0.0
                    block_listens = 0
                    
                    try:
                        if block.data:
                            data = json.loads(block.data) if isinstance(block.data, str) else block.data
                            
                            if isinstance(data, dict):
                                # Check for listen_summary
                                if 'listen_summary' in data:
                                    summary = data['listen_summary']
                                    block_mccc = float(summary.get('mccc', 0))
                                    block_fuel = float(summary.get('fuel', 0))
                                    block_gas = float(summary.get('gas', 0))
                                    block_playtime = float(summary.get('playtime', 0))
                                    block_listens = 1
                                    
                                    print(f"   🎵 Listen Summary:")
                                    print(f"      McCC: {block_mccc:.10f}")
                                    print(f"      FUEL: {block_fuel:.10f}")
                                    print(f"      GAS:  {block_gas:.10f}")
                                    print(f"      Playtime: {block_playtime:.2f}s")
                                else:
                                    print(f"   📄 Data keys: {list(data.keys())}")
                                    # Show some data for debugging
                                    if 'rewards' in data:
                                        rewards = data['rewards']
                                        block_mccc = float(rewards.get('mccc', 0))
                                        block_fuel = float(rewards.get('fuel', 0))
                                        block_gas = float(rewards.get('gas', 0))
                                        print(f"   💰 Rewards: McCC={block_mccc:.6f}, FUEL={block_fuel:.6f}, GAS={block_gas:.6f}")
                            
                            elif isinstance(data, list):
                                print(f"   📄 List data with {len(data)} items")
                                # Check if any items contain listen_summary
                                for item in data:
                                    if isinstance(item, dict) and 'listen_summary' in item:
                                        summary = item['listen_summary']
                                        block_mccc += float(summary.get('mccc', 0))
                                        block_fuel += float(summary.get('fuel', 0))
                                        block_gas += float(summary.get('gas', 0))
                                        block_playtime += float(summary.get('playtime', 0))
                                        block_listens += 1
                                        print(f"      Found listen_summary in list item")
                    
                    except Exception as e:
                        print(f"   ❌ Error parsing data: {e}")
                        print(f"   📄 Raw data (first 200 chars): {str(block.data)[:200]}...")
                    
                    total_mccc += block_mccc
                    total_fuel += block_fuel
                    total_gas += block_gas
                    total_playtime += block_playtime
                    total_listens += block_listens
                
                print(f"\n📈 TOTALS for blocks #584-#588:")
                print(f"   McCC: {total_mccc:.10f}")
                print(f"   FUEL: {total_fuel:.10f}")
                print(f"   GAS:  {total_gas:.10f}")
                print(f"   Listens: {total_listens}")
                print(f"   Playtime: {total_playtime:.2f} seconds ({total_playtime/60:.2f} minutes)")
                
                # Compare with user's reported values
                print(f"\n🔍 COMPARISON with user's analysis:")
                print(f"   User reported McCC: 0.002793530")
                print(f"   Calculated McCC:    {total_mccc:.10f}")
                print(f"   Difference:         {abs(total_mccc - 0.002793530):.10f}")
                
                return {
                    'blocks': target_blocks,
                    'totals': {
                        'mccc': total_mccc,
                        'fuel': total_fuel,
                        'gas': total_gas,
                        'listens': total_listens,
                        'playtime': total_playtime
                    }
                }
                
            else:
                print(f"❌ 'blocks' table only goes up to {max_id}, blocks #584-#588 don't exist yet")
                return None
                
        except Exception as e:
            print(f"❌ Error checking 'blocks' table: {e}")
            return None

def create_blockchain_scoreboard_fix_for_blocks_table():
    """
    Create the fix for the scoreboard to use the 'blocks' table instead of BlockModel
    """
    print(f"\n🔧 Creating blockchain scoreboard fix for 'blocks' table...")
    
    fix_code = '''
# Add this function to app.py to replace the current aggregate_daily_data function
def get_blockchain_scoreboard_data_from_blocks_table(start_block_id=None, end_block_id=None, start_time=None, end_time=None):
    """
    Get scoreboard data directly from blockchain 'blocks' table instead of daily aggregation
    """
    from datetime import datetime, timezone
    from sqlalchemy import text
    import json
    
    # Build query
    if start_block_id and end_block_id:
        query = text("SELECT * FROM blocks WHERE id BETWEEN :start_id AND :end_id ORDER BY id")
        result = db.session.execute(query, {"start_id": start_block_id, "end_id": end_block_id}).fetchall()
    elif start_time and end_time:
        query = text("SELECT * FROM blocks WHERE timestamp >= :start_time AND timestamp < :end_time ORDER BY id")
        result = db.session.execute(query, {"start_time": start_time, "end_time": end_time}).fetchall()
    else:
        # Default to today's blocks
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        query = text("SELECT * FROM blocks WHERE timestamp >= :start_time AND timestamp < :end_time ORDER BY id")
        result = db.session.execute(query, {"start_time": today_start, "end_time": today_end}).fetchall()
    
    # Initialize aggregates
    totals = {
        "logins": 0,
        "tracks": 0,
        "interactions": 0,
        "playtime": 0.0,
        "playtime_tracks": 0.0,
        "playtime_ads": 0.0,
        "playtime_live": 0.0,
        "session_playtime": 0.0,
        "listens": 0,
        "listens_music": 0,
        "session_listens": 0,
        "listens_sessions": 0,
        "trades": 0,
        "claims": 0,
        "fuel": 0.0,
        "gas": 0.0,
        "mccc": 0.0,
        "itc": 0.0,
        "live_sessions": 0,
        "live_interactions": 0,
        "live_points": 0.0,
        "live_watch_seconds": 0.0,
        "live_watch_viewers": 0,
        "live_watchers": 0,
        "aia_exchanges": 0,
        "aia_views": 0,
        "aia_mccc": 0.0,
        "aia_fuel": 0.0,
        "aia_gas": 0.0,
    }
    
    for block in result:
        try:
            if block.data:
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                
                if isinstance(data, dict):
                    # Listen summary blocks
                    if 'listen_summary' in data:
                        summary = data['listen_summary']
                        totals['mccc'] += float(summary.get('mccc', 0))
                        totals['fuel'] += float(summary.get('fuel', 0))
                        totals['gas'] += float(summary.get('gas', 0))
                        totals['playtime'] += float(summary.get('playtime', 0))
                        totals['listens'] += 1
                        totals['listens_music'] += 1
                    
                    # Generation blocks
                    elif 'rewards' in data:
                        rewards = data['rewards']
                        totals['mccc'] += float(rewards.get('mccc', 0))
                        totals['fuel'] += float(rewards.get('fuel', 0))
                        totals['gas'] += float(rewards.get('gas', 0))
                        totals['itc'] += float(rewards.get('itc', 0))
                        if block.block_type in ['daily', 'generation', 'daily_and_generation']:
                            totals['claims'] += 1
                    
                    # Interaction blocks
                    elif 'transactions' in data:
                        transactions = data['transactions']
                        if isinstance(transactions, list):
                            totals['interactions'] += len(transactions)
                        else:
                            totals['interactions'] += 1
                    
                    # Track block types
                    if block.block_type == 'tracks':
                        totals['tracks'] += 1
                    elif block.block_type == 'trades':
                        totals['trades'] += 1
                    elif block.block_type == 'interactions':
                        totals['interactions'] += 1
                        
        except Exception as e:
            print(f"Error processing block {block.id}: {e}")
            continue
    
    return totals

# Replace the aggregate_daily_data call in the in_depth_score_board route:
# Change: today_data = aggregate_daily_data(today_start, today_end)
# To: today_data = get_blockchain_scoreboard_data_from_blocks_table(start_time=today_start, end_time=today_end)
'''
    
    with open('/home/i3lackout/Documents/MusicChainAppiThree/blockchain_scoreboard_fix_blocks_table.py', 'w') as f:
        f.write(fix_code)
    
    print("✅ Blockchain scoreboard fix for 'blocks' table created in 'blockchain_scoreboard_fix_blocks_table.py'")

if __name__ == "__main__":
    result = check_blocks_table()
    if result:
        create_blockchain_scoreboard_fix_for_blocks_table()
        print(f"\n🎯 SUCCESS: Found blocks in 'blocks' table and created fix!")
    else:
        print(f"\n❌ Could not find blocks #584-#588 in 'blocks' table")
