#!/usr/bin/env python3
"""
Optimized blockchain scoreboard that calculates each block's totals only once
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import text
import json

def get_optimized_blockchain_scoreboard_data(start_block_id=None, end_block_id=None, start_time=None, end_time=None):
    """
    Get scoreboard data from blockchain without double-counting
    Each block's totals are calculated only once
    """
    from datetime import datetime, timezone
    from sqlalchemy import text
    import json
    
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
    
    # Method 1: Try BlockModel table
    if start_block_id and end_block_id:
        blocks = BlockModel.query.filter(BlockModel.id.between(start_block_id, end_block_id)).order_by(BlockModel.id).all()
        print(f"📊 Found {len(blocks)} blocks from BlockModel")
    elif start_time and end_time:
        blocks = BlockModel.query.filter(BlockModel.timestamp >= start_time, BlockModel.timestamp < end_time).order_by(BlockModel.id).all()
        print(f"📊 Found {len(blocks)} blocks from BlockModel by time")
    else:
        # Default to today's blocks
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        blocks = BlockModel.query.filter(BlockModel.timestamp >= today_start, BlockModel.timestamp < today_end).order_by(BlockModel.id).all()
        print(f"📊 Found {len(blocks)} blocks from BlockModel for today")
    
    # Process each block only ONCE
    for block in blocks:
        try:
            if block.data:
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                
                if isinstance(data, dict):
                    # PRIORITY 1: Check for listen_summary (already aggregated totals)
                    if 'listen_summary' in data:
                        summary = data['listen_summary']
                        totals['mccc'] += float(summary.get('mccc', 0))
                        totals['fuel'] += float(summary.get('fuel', 0))
                        totals['gas'] += float(summary.get('gas', 0))
                        totals['playtime'] += float(summary.get('playtime', 0))
                        totals['listens'] += 1
                        totals['listens_music'] += 1
                        print(f"   🎵 Block #{block.id} listen_summary: McCC={summary.get('mccc', 0):.6f}")
                        continue  # Skip processing other parts of this block
                    
                    # PRIORITY 2: Check for rewards (generation blocks)
                    if 'rewards' in data:
                        rewards = data['rewards']
                        totals['mccc'] += float(rewards.get('mccc', 0))
                        totals['fuel'] += float(rewards.get('fuel', 0))
                        totals['gas'] += float(rewards.get('gas', 0))
                        totals['itc'] += float(rewards.get('itc', 0))
                        if block.block_type in ['daily', 'generation', 'daily_and_generation']:
                            totals['claims'] += 1
                        print(f"   💰 Block #{block.id} rewards: McCC={rewards.get('mccc', 0):.6f}")
                        continue  # Skip processing transactions individually
                    
                    # PRIORITY 3: Process transactions ONLY if no summary exists
                    if 'transactions' in data:
                        transactions = data['transactions']
                        if isinstance(transactions, list):
                            totals['interactions'] += len(transactions)
                            
                            # Only process individual transactions if they contain resource deltas
                            # and we haven't already counted them in a summary
                            for tx in transactions:
                                if isinstance(tx, dict):
                                    # Check if this transaction has resource data
                                    if any(key in tx for key in ['McCC', 'mccc', 'FUEL', 'fuel', 'GAS', 'gas']):
                                        totals['mccc'] += float(tx.get('McCC', tx.get('mccc', 0)))
                                        totals['fuel'] += float(tx.get('FUEL', tx.get('fuel', 0)))
                                        totals['gas'] += float(tx.get('GAS', tx.get('gas', 0)))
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
    
    # Method 2: Fallback to 'blocks' table if no BlockModel data
    if len(blocks) == 0:
        try:
            if start_block_id and end_block_id:
                blocks_query = text("SELECT * FROM blocks WHERE id BETWEEN :start_id AND :end_id ORDER BY id")
                raw_blocks = db.session.execute(blocks_query, {"start_id": start_block_id, "end_id": end_block_id}).fetchall()
            elif start_time and end_time:
                blocks_query = text("SELECT * FROM blocks WHERE timestamp >= :start_time AND timestamp < :end_time ORDER BY id")
                raw_blocks = db.session.execute(blocks_query, {"start_time": start_time, "end_time": end_time}).fetchall()
            else:
                today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
                today_end = today_start + timedelta(days=1)
                blocks_query = text("SELECT * FROM blocks WHERE timestamp >= :start_time AND timestamp < :end_time ORDER BY id")
                raw_blocks = db.session.execute(blocks_query, {"start_time": today_start, "end_time": today_end}).fetchall()
            
            print(f"📊 Found {len(raw_blocks)} blocks from 'blocks' table")
            
            for block in raw_blocks:
                try:
                    if block.data:
                        data = json.loads(block.data) if isinstance(block.data, str) else block.data
                        
                        if isinstance(data, dict):
                            # PRIORITY 1: listen_summary (already aggregated)
                            if 'listen_summary' in data:
                                summary = data['listen_summary']
                                totals['mccc'] += float(summary.get('mccc', 0))
                                totals['fuel'] += float(summary.get('fuel', 0))
                                totals['gas'] += float(summary.get('gas', 0))
                                totals['playtime'] += float(summary.get('playtime', 0))
                                totals['listens'] += 1
                                totals['listens_music'] += 1
                                print(f"   🎵 Block #{block.id} listen_summary: McCC={summary.get('mccc', 0):.6f}")
                                continue
                            
                            # PRIORITY 2: rewards (generation blocks)
                            if 'rewards' in data:
                                rewards = data['rewards']
                                totals['mccc'] += float(rewards.get('mccc', 0))
                                totals['fuel'] += float(rewards.get('fuel', 0))
                                totals['gas'] += float(rewards.get('gas', 0))
                                totals['itc'] += float(rewards.get('itc', 0))
                                if block.block_type in ['daily', 'generation', 'daily_and_generation']:
                                    totals['claims'] += 1
                                print(f"   💰 Block #{block.id} rewards: McCC={rewards.get('mccc', 0):.6f}")
                                continue
                            
                            # PRIORITY 3: individual transactions (only if no summary)
                            if 'transactions' in data:
                                transactions = data['transactions']
                                if isinstance(transactions, list):
                                    totals['interactions'] += len(transactions)
                                    for tx in transactions:
                                        if isinstance(tx, dict) and any(key in tx for key in ['McCC', 'mccc', 'FUEL', 'fuel', 'GAS', 'gas']):
                                            totals['mccc'] += float(tx.get('McCC', tx.get('mccc', 0)))
                                            totals['fuel'] += float(tx.get('FUEL', tx.get('fuel', 0)))
                                            totals['gas'] += float(tx.get('GAS', tx.get('gas', 0)))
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
                    
        except Exception as e:
            print(f"Error accessing 'blocks' table: {e}")
    
    print(f"📈 FINAL TOTALS (calculated once per block):")
    print(f"   McCC: {totals['mccc']:.10f}")
    print(f"   FUEL: {totals['fuel']:.10f}")
    print(f"   GAS:  {totals['gas']:.10f}")
    print(f"   Listens: {totals['listens']}")
    print(f"   Playtime: {totals['playtime']:.2f} seconds")
    
    return totals

def test_optimized_function():
    """
    Test the optimized function
    """
    print("🧪 Testing optimized blockchain scoreboard function...")
    
    from app import app
    
    with app.app_context():
        # Test with blocks #584-#588 (if they exist)
        print(f"\n📊 Testing blocks #584-#588:")
        result = get_optimized_blockchain_scoreboard_data(start_block_id=584, end_block_id=588)
        
        print(f"\n🔍 Comparison with user's expected totals:")
        expected_mccc = 0.0001564987137964948
        expected_fuel = -0.0002914325463013861
        expected_gas = 0.00014177520597499999
        
        print(f"   Expected McCC: {expected_mccc:.10f}")
        print(f"   Calculated McCC: {result['mccc']:.10f}")
        print(f"   McCC Match: {abs(result['mccc'] - expected_mccc) < 0.0000000001}")
        
        print(f"   Expected FUEL: {expected_fuel:.10f}")
        print(f"   Calculated FUEL: {result['fuel']:.10f}")
        print(f"   FUEL Match: {abs(result['fuel'] - expected_fuel) < 0.0000000001}")
        
        print(f"   Expected GAS: {expected_gas:.10f}")
        print(f"   Calculated GAS: {result['gas']:.10f}")
        print(f"   GAS Match: {abs(result['gas'] - expected_gas) < 0.0000000001}")

if __name__ == "__main__":
    test_optimized_function()
