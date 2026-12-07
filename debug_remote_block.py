#!/usr/bin/env python3
"""
Remote debug script for live session summary blocks
Deploy this to the server and run it to examine the data structure
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import BlockModel as _BlockModel
import json

def debug_live_session_blocks():
    """Debug live session summary blocks on remote server"""
    with app.app_context():
        print("🔍 Finding LIVE_SESSION_SUMMARY blocks...")
        
        # Find all LIVE_SESSION_SUMMARY blocks
        summary_blocks = _BlockModel.query.filter(
            _BlockModel.block_type == 'LIVE_SESSION_SUMMARY'
        ).order_by(_BlockModel.index.desc()).limit(5).all()
        
        print(f"📊 Found {len(summary_blocks)} recent LIVE_SESSION_SUMMARY blocks")
        
        for i, block in enumerate(summary_blocks):
            print(f"\n{'='*60}")
            print(f"🔧 Block #{block.index} ({i+1}/{len(summary_blocks)})")
            print(f"🔍 Block type: {block.block_type}")
            print(f"🔍 Hash: {block.hash}")
            print(f"🔍 Timestamp: {block.timestamp}")
            
            # Parse block data
            if block.data:
                try:
                    block_data = json.loads(block.data)
                    print(f"\n📊 Block data structure:")
                    print(f"🔍 Data type: {type(block_data)}")
                    
                    if isinstance(block_data, list):
                        print(f"🔍 Data length: {len(block_data)}")
                        
                        # Look for live_session_host_summary transaction
                        summary_tx = None
                        for j, tx in enumerate(block_data):
                            if isinstance(tx, dict) and tx.get('tx_type') == 'live_session_host_summary':
                                summary_tx = tx
                                print(f"\n🎯 Found live_session_host_summary at index {j}")
                                break
                        
                        if summary_tx:
                            print(f"📄 Summary transaction structure:")
                            print(f"🔍 All keys: {list(summary_tx.keys())}")
                            
                            # Check for rewards field
                            if 'rewards' in summary_tx:
                                print(f"✅ Rewards field exists: {type(summary_tx['rewards'])}")
                                rewards = summary_tx['rewards']
                                if isinstance(rewards, dict):
                                    print(f"  🔍 Rewards keys: {list(rewards.keys())}")
                                    for category, values in rewards.items():
                                        print(f"    {category}: {values}")
                                else:
                                    print(f"  ❌ Rewards is not a dict: {rewards}")
                            else:
                                print(f"❌ No rewards field found")
                            
                            # Check other important fields
                            important_fields = ['session_id', 'host_username', 'sia_points', 'total_viewers', 'total_watch_time', 'session_duration_seconds', 'individual_blocks']
                            for field in important_fields:
                                value = summary_tx.get(field)
                                print(f"🔍 {field}: {value}")
                        else:
                            print(f"❌ No live_session_host_summary transaction found")
                            print(f"📄 Available transaction types:")
                            for j, tx in enumerate(block_data):
                                if isinstance(tx, dict):
                                    tx_type = tx.get('tx_type', 'unknown')
                                    print(f"  {j}: {tx_type}")
                                    if tx_type != 'unknown':
                                        print(f"    Keys: {list(tx.keys())}")
                                        
                    elif isinstance(block_data, dict):
                        print(f"🔍 Dict keys: {list(block_data.keys())}")
                    else:
                        print(f"🔍 Unexpected data type: {type(block_data)}")
                        
                except Exception as e:
                    print(f"❌ Error parsing block data: {e}")
                    import traceback
                    traceback.print_exc()
            else:
                print(f"⚠️ No block data found")
            
            # Check transactions_rel
            print(f"\n🔍 Checking transactions_rel...")
            if hasattr(block, 'transactions_rel') and block.transactions_rel:
                print(f"📊 Found {len(block.transactions_rel)} transactions in transactions_rel")
                for j, tx in enumerate(block.transactions_rel):
                    print(f"  📄 {j}: {tx.tx_type} from {tx.from_user} to {tx.to_user} - {tx.amount}")
            else:
                print(f"⚠️ No transactions_rel found")

if __name__ == '__main__':
    print("🚀 Starting remote live session summary debug...")
    debug_live_session_blocks()
    print("🏁 Debug completed")
