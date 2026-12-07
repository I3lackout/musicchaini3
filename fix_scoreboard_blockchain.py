#!/usr/bin/env python3
"""
Fix for MusicChain Scoreboard Blockchain Integration
This script fixes the scoreboard to properly fetch and display blockchain data from specific blocks
rather than aggregating all daily activity.
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, and_, or_
from extensions import db
from blockchain_models import MusicChainLog, BlockModel
import json

def get_blockchain_data_by_block_range(start_block_id=None, end_block_id=None, start_time=None, end_time=None):
    """
    Fetch blockchain data from specific blocks or time range
    
    Args:
        start_block_id: Starting block ID (inclusive)
        end_block_id: Ending block ID (inclusive)  
        start_time: Start time for time-based query
        end_time: End time for time-based query
        
    Returns:
        dict: Aggregated blockchain data
    """
    
    # Build query filters
    block_filters = []
    time_filters = []
    
    if start_block_id is not None and end_block_id is not None:
        block_filters.append(BlockModel.id >= start_block_id)
        block_filters.append(BlockModel.id <= end_block_id)
    
    if start_time is not None and end_time is not None:
        time_filters.append(BlockModel.timestamp >= start_time)
        time_filters.append(BlockModel.timestamp < end_time)
    
    # Combine filters
    where_clause = []
    if block_filters:
        where_clause.extend(block_filters)
    elif time_filters:
        where_clause.extend(time_filters)
    else:
        # Default to last 24 hours if no filters provided
        now = datetime.now(timezone.utc)
        yesterday = now - timedelta(days=1)
        where_clause = [BlockModel.timestamp >= yesterday, BlockModel.timestamp < now]
    
    # Query blocks and extract transaction data
    blocks_query = db.session.query(BlockModel).filter(and_(*where_clause)).order_by(BlockModel.id)
    blocks = blocks_query.all()
    
    # Initialize aggregates
    totals = {
        'mccc': 0.0,
        'fuel': 0.0, 
        'gas': 0.0,
        'itc': 0.0,
        'listens': 0,
        'playtime': 0.0,
        'interactions': 0,
        'blocks_processed': 0,
        'block_details': []
    }
    
    print(f"🔍 Processing {len(blocks)} blocks...")
    
    for block in blocks:
        block_data = {
            'block_id': block.id,
            'block_type': block.block_type,
            'timestamp': block.timestamp.isoformat() if block.timestamp else None,
            'mccc': 0.0,
            'fuel': 0.0,
            'gas': 0.0,
            'itc': 0.0,
            'listens': 0,
            'playtime': 0.0,
            'interactions': 0
        }
        
        try:
            if block.data:
                # Parse block data
                if isinstance(block.data, str):
                    data = json.loads(block.data)
                else:
                    data = block.data
                
                # Handle different block types
                if block.block_type == "listenings":
                    # Listen summary blocks contain listen_summary data
                    if isinstance(data, dict):
                        listen_summary = data.get('listen_summary', {})
                        if listen_summary:
                            block_data['mccc'] = float(listen_summary.get('mccc', 0))
                            block_data['fuel'] = float(listen_summary.get('fuel', 0))
                            block_data['gas'] = float(listen_summary.get('gas', 0))
                            block_data['playtime'] = float(listen_summary.get('playtime', 0))
                            block_data['listens'] = 1  # Each listen summary = 1 listen
                
                elif block.block_type in ["daily", "generation", "daily_and_generation"]:
                    # Generation blocks
                    if isinstance(data, dict):
                        rewards = data.get('rewards', {})
                        block_data['mccc'] = float(rewards.get('mccc', 0))
                        block_data['fuel'] = float(rewards.get('fuel', 0))
                        block_data['gas'] = float(rewards.get('gas', 0))
                        block_data['itc'] = float(rewards.get('itc', 0))
                
                elif block.block_type == "interactions":
                    # Interaction blocks
                    if isinstance(data, list):
                        block_data['interactions'] = len(data)
                    elif isinstance(data, dict):
                        transactions = data.get('transactions', [])
                        block_data['interactions'] = len(transactions)
                
                # Add block totals to overall totals
                totals['mccc'] += block_data['mccc']
                totals['fuel'] += block_data['fuel']
                totals['gas'] += block_data['gas']
                totals['itc'] += block_data['itc']
                totals['listens'] += block_data['listens']
                totals['playtime'] += block_data['playtime']
                totals['interactions'] += block_data['interactions']
                
        except Exception as e:
            print(f"⚠️ Error processing block {block.id}: {e}")
            continue
        
        totals['block_details'].append(block_data)
        totals['blocks_processed'] += 1
    
    return totals

def get_scoreboard_data_from_blocks(block_ids=None, time_range=None):
    """
    Get scoreboard data from specific blocks or time range
    
    Args:
        block_ids: List of specific block IDs or tuple of (start_id, end_id)
        time_range: Tuple of (start_time, end_time)
        
    Returns:
        dict: Scoreboard data
    """
    
    if block_ids:
        if isinstance(block_ids, (list, tuple)) and len(block_ids) == 2:
            # Range of blocks
            start_id, end_id = block_ids
            data = get_blockchain_data_by_block_range(start_block_id=start_id, end_block_id=end_id)
        else:
            # Individual block IDs
            data = get_blockchain_data_by_block_range(
                start_block_id=min(block_ids), 
                end_block_id=max(block_ids)
            )
    elif time_range:
        start_time, end_time = time_range
        data = get_blockchain_data_by_block_range(start_time=start_time, end_time=end_time)
    else:
        # Default to today's blocks
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow = today + timedelta(days=1)
        data = get_blockchain_data_by_block_range(start_time=today, end_time=tomorrow)
    
    return data

def fix_scoreboard_blockchain_fetch():
    """
    Main function to fix the scoreboard blockchain integration
    """
    print("🔧 Fixing MusicChain Scoreboard Blockchain Integration...")
    
    # Import app to get application context
    from app import app
    
    with app.app_context():
        # Test with the specific blocks mentioned in the user's analysis
        print("\n📊 Testing with blocks #584-#588:")
        test_data = get_scoreboard_data_from_blocks(block_ids=(584, 588))
        
        print(f"✅ Processed {test_data['blocks_processed']} blocks")
        print(f"📈 Results:")
        print(f"   McCC: {test_data['mccc']:.10f}")
        print(f"   FUEL: {test_data['fuel']:.10f}")  
        print(f"   GAS:  {test_data['gas']:.10f}")
        print(f"   ITC:  {test_data['itc']:.10f}")
        print(f"   Listens: {test_data['listens']}")
        print(f"   Playtime: {test_data['playtime']:.2f} seconds")
        print(f"   Interactions: {test_data['interactions']}")
        
        print("\n📋 Block Details:")
        for block in test_data['block_details']:
            print(f"   Block #{block['block_id']} ({block['block_type']}): "
                  f"McCC={block['mccc']:.6f}, FUEL={block['fuel']:.6f}, GAS={block['gas']:.6f}")
        
        return test_data

if __name__ == "__main__":
    # Test the fix
    result = fix_scoreboard_blockchain_fetch()
    print(f"\n🎯 Fix completed! Processed {result['blocks_processed']} blocks successfully.")
