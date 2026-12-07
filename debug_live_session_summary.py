#!/usr/bin/env python3
"""
Debug script to check live session summary block data structure
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import BlockModel as _BlockModel
import json

def debug_live_session_summary():
    """Debug live session summary blocks"""
    with app.app_context():
        print("🔍 Finding LIVE_SESSION_SUMMARY blocks...")
        
        # Find all LIVE_SESSION_SUMMARY blocks
        summary_blocks = _BlockModel.query.filter(
            _BlockModel.block_type == 'LIVE_SESSION_SUMMARY'
        ).all()
        
        print(f"📊 Found {len(summary_blocks)} LIVE_SESSION_SUMMARY blocks")
        
        for i, summary_block in enumerate(summary_blocks[-3:]):  # Check last 3 blocks
            print(f"\n🔧 Processing block #{summary_block.index}")
            
            try:
                # Parse block data
                block_data = json.loads(summary_block.data) if summary_block.data else []
                print(f"  🔍 Block data type: {type(block_data)}")
                
                if isinstance(block_data, list):
                    print(f"  🔍 Block data length: {len(block_data)}")
                    
                    # Look for live_session_host_summary transaction
                    summary_tx = None
                    for j, tx in enumerate(block_data):
                        if isinstance(tx, dict) and tx.get('tx_type') == 'live_session_host_summary':
                            summary_tx = tx
                            print(f"  🔍 Found live_session_host_summary at index {j}")
                            break
                    
                    if summary_tx:
                        print(f"  🔍 Summary transaction keys: {list(summary_tx.keys())}")
                        
                        # Check for rewards field
                        if 'rewards' in summary_tx:
                            print(f"  ✅ Rewards field found: {summary_tx['rewards']}")
                            rewards = summary_tx['rewards']
                            if isinstance(rewards, dict):
                                print(f"    - Host rewards: {rewards.get('host', 'N/A')}")
                                print(f"    - Viewer rewards: {rewards.get('viewer', 'N/A')}")
                                print(f"    - Chain rewards: {rewards.get('chain', 'N/A')}")
                            else:
                                print(f"    - Rewards is not a dict: {type(rewards)}")
                        else:
                            print(f"  ❌ No rewards field found")
                            print(f"  🔍 Available fields: {list(summary_tx.keys())}")
                        
                        # Check other important fields
                        important_fields = ['session_id', 'host_username', 'sia_points', 'total_viewers', 'total_watch_time']
                        for field in important_fields:
                            value = summary_tx.get(field)
                            print(f"  🔍 {field}: {value}")
                        
                    else:
                        print(f"  ❌ No live_session_host_summary transaction found")
                        print(f"  🔍 Transaction types found: {[tx.get('tx_type', 'unknown') for tx in block_data if isinstance(tx, dict)]}")
                        
                elif isinstance(block_data, dict):
                    print(f"  🔍 Dict keys: {list(block_data.keys())}")
                else:
                    print(f"  🔍 Unexpected data type: {type(block_data)}")
                    
            except Exception as e:
                print(f"  ❌ Error processing block #{summary_block.index}: {e}")
                import traceback
                traceback.print_exc()

if __name__ == '__main__':
    print("🚀 Starting live session summary debug...")
    debug_live_session_summary()
    print("🏁 Debug completed")
