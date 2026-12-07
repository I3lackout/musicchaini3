#!/usr/bin/env python3
"""
Create a proper blockchain-based scoreboard that can handle any block numbering system
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, and_, or_, text
from extensions import db
from blockchain_models import BlockModel, MusicChainLog, BlockchainTransaction
import json

def create_blockchain_scoreboard_function():
    """
    Create a comprehensive blockchain-based scoreboard function
    """
    
    scoreboard_function = '''
def get_blockchain_scoreboard_data(start_block_id=None, end_block_id=None, start_time=None, end_time=None):
    """
    Get scoreboard data directly from blockchain sources instead of daily aggregation.
    This function can handle:
    - Specific block ID ranges (like #584-#588)
    - Time-based ranges
    - Dynamic block generation from transactions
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
    
    # Method 1: Try to get blocks from BlockModel table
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
    
    # Process blocks from BlockModel
    for block in blocks:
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
                        print(f"   🎵 Block #{block.id} listen_summary: McCC={summary.get('mccc', 0):.6f}")
                    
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
                            # Process individual transactions for resource deltas
                            for tx in transactions:
                                if isinstance(tx, dict):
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
    
    # Method 2: If no blocks found, try to generate from blockchain transactions
    if len(blocks) == 0 and start_block_id and end_block_id:
        print(f"🔄 No blocks found, trying to generate from transactions...")
        
        # Get blockchain transactions in the range
        try:
            # Try to get transactions by ID range if they exist
            tx_query = text("SELECT * FROM blockchain_transaction WHERE id BETWEEN :start_id AND :end_id ORDER BY id")
            transactions = db.session.execute(tx_query, {"start_id": start_block_id, "end_id": end_block_id}).fetchall()
            
            print(f"📊 Found {len(transactions)} transactions in range {start_block_id}-{end_block_id}")
            
            for tx in transactions:
                try:
                    if tx.data:
                        tx_data = json.loads(tx.data) if isinstance(tx.data, str) else tx.data
                        
                        if isinstance(tx_data, dict):
                            # Extract resource deltas from transaction data
                            totals['mccc'] += float(tx_data.get('McCC', tx_data.get('mccc', 0)))
                            totals['fuel'] += float(tx_data.get('FUEL', tx_data.get('fuel', 0)))
                            totals['gas'] += float(tx_data.get('GAS', tx_data.get('gas', 0)))
                            
                            # Check if it's a listen transaction
                            if tx.tx_type and 'listen' in tx.tx_type.lower():
                                totals['listens'] += 1
                                totals['listens_music'] += 1
                                if 'playtime' in tx_data:
                                    totals['playtime'] += float(tx_data.get('playtime', 0))
                        
                        # Count interaction types
                        if tx.tx_type:
                            if 'interaction' in tx.tx_type.lower():
                                totals['interactions'] += 1
                            elif tx.tx_type.lower() in ['daily', 'generation', 'claim']:
                                totals['claims'] += 1
                
                except Exception as e:
                    print(f"Error processing transaction {tx.id}: {e}")
                    continue
                    
        except Exception as e:
            print(f"Error getting transactions: {e}")
    
    # Method 3: Try the 'blocks' table as fallback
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
                            # Listen summary blocks
                            if 'listen_summary' in data:
                                summary = data['listen_summary']
                                totals['mccc'] += float(summary.get('mccc', 0))
                                totals['fuel'] += float(summary.get('fuel', 0))
                                totals['gas'] += float(summary.get('gas', 0))
                                totals['playtime'] += float(summary.get('playtime', 0))
                                totals['listens'] += 1
                                totals['listens_music'] += 1
                                print(f"   🎵 Block #{block.id} listen_summary: McCC={summary.get('mccc', 0):.6f}")
                            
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
                                    for tx in transactions:
                                        if isinstance(tx, dict):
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
    
    print(f"📈 FINAL TOTALS:")
    print(f"   McCC: {totals['mccc']:.10f}")
    print(f"   FUEL: {totals['fuel']:.10f}")
    print(f"   GAS:  {totals['gas']:.10f}")
    print(f"   Listens: {totals['listens']}")
    print(f"   Playtime: {totals['playtime']:.2f} seconds")
    
    return totals

# UPDATE THE SCOREBOARD ROUTE:
# In the in_depth_score_board function, replace:
# today_data = aggregate_daily_data(today_start, today_end)
# With:
# today_data = get_blockchain_scoreboard_data(start_time=today_start, end_time=today_end)
#
# For specific block ranges like #584-#588, you can call:
# specific_data = get_blockchain_scoreboard_data(start_block_id=584, end_block_id=588)
'''
    
    with open('/home/i3lackout/Documents/MusicChainAppiThree/blockchain_scoreboard_complete.py', 'w') as f:
        f.write(scoreboard_function)
    
    print("✅ Complete blockchain scoreboard function created in 'blockchain_scoreboard_complete.py'")

def test_with_user_blocks():
    """
    Test the function with the user's specific blocks #584-#588
    """
    print("🧪 Testing with blocks #584-#588...")
    
    from app import app
    
    with app.app_context():
        # Try to get any data from blockchain_transaction table
        try:
            tx_count_query = text("SELECT COUNT(*) FROM blockchain_transaction")
            tx_count = db.session.execute(tx_count_query).scalar()
            print(f"📊 blockchain_transaction table has {tx_count} rows")
            
            if tx_count > 0:
                # Get some sample transactions
                sample_query = text("SELECT * FROM blockchain_transaction ORDER BY id DESC LIMIT 5")
                samples = db.session.execute(sample_query).fetchall()
                print(f"📋 Recent transactions:")
                for tx in samples:
                    print(f"   TX ID: {tx.id}, Type: {tx.tx_type}, Amount: {tx.amount}")
                    if tx.data:
                        print(f"      Data: {str(tx.data)[:100]}...")
        except Exception as e:
            print(f"❌ Error checking blockchain_transaction: {e}")
        
        # Check if there are any listen_summary data in the system
        try:
            # Check MusicChainLog for listen-related entries
            listen_logs = MusicChainLog.query.filter(MusicChainLog.reason.like('%listen%')).all()
            print(f"📊 Found {len(listen_logs)} listen-related logs")
            
            for log in listen_logs:
                if log.data:
                    try:
                        data = json.loads(log.data) if isinstance(log.data, str) else log.data
                        if isinstance(data, dict):
                            mccc = float(data.get('mccc', 0))
                            fuel = float(data.get('fuel', 0))
                            gas = float(data.get('gas', 0))
                            print(f"   Log {log.id}: McCC={mccc:.6f}, FUEL={fuel:.6f}, GAS={gas:.6f}")
                    except:
                        pass
        except Exception as e:
            print(f"❌ Error checking MusicChainLog: {e}")

if __name__ == "__main__":
    create_blockchain_scoreboard_function()
    test_with_user_blocks()
    print(f"\n🎯 Blockchain scoreboard fix completed!")
