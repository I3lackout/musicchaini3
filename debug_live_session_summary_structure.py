#!/usr/bin/env python3
"""
Debug script to examine the actual data structure of LIVE_SESSION_SUMMARY blocks
"""

import json
import sys
import os

# Add the project directory to the path
sys.path.insert(0, '/home/i3lackout/Documents/musicchaini3_backup_extracted')

from app import app, db, LiveSession, _BlockModel

def debug_live_session_summary_blocks():
    """Examine the data structure of LIVE_SESSION_SUMMARY blocks"""
    
    with app.app_context():
        print("🔍 Debugging LIVE_SESSION_SUMMARY blocks...")
        
        # Get the latest LIVE_SESSION_SUMMARY blocks
        summary_blocks = db.session.query(_BlockModel).filter(
            _BlockModel.block_type == 'LIVE_SESSION_SUMMARY'
        ).order_by(_BlockModel.index.desc()).limit(5).all()
        
        print(f"📊 Found {len(summary_blocks)} LIVE_SESSION_SUMMARY blocks")
        
        for block in summary_blocks:
            print(f"\n🎥 Block #{block.index}")
            print(f"Type: {block.block_type}")
            print(f"Timestamp: {block.timestamp}")
            print(f"Data length: {len(block.data) if block.data else 0}")
            
            if block.data:
                try:
                    block_data = json.loads(block.data)
                    print(f"Data type: {type(block_data)}")
                    
                    if isinstance(block_data, list):
                        print(f"Data is a list with {len(block_data)} items")
                        
                        # Find the summary transaction
                        summary_tx = None
                        for i, tx in enumerate(block_data):
                            print(f"  Item {i}: {tx.get('tx_type', 'unknown')}")
                            if tx.get('tx_type') == 'live_session_host_summary':
                                summary_tx = tx
                                print(f"  📝 Found summary transaction at index {i}")
                        
                        if summary_tx:
                            print(f"\n📋 Summary Transaction Structure:")
                            print(f"  tx_type: {summary_tx.get('tx_type')}")
                            print(f"  amount: {summary_tx.get('amount')}")
                            print(f"  session_id: {summary_tx.get('session_id')}")
                            print(f"  session_title: {summary_tx.get('session_title')}")
                            
                            # Check for rewards structure
                            if 'rewards' in summary_tx:
                                print(f"  ✅ Has rewards structure")
                                rewards = summary_tx['rewards']
                                print(f"    rewards type: {type(rewards)}")
                                
                                if isinstance(rewards, dict):
                                    print(f"    rewards keys: {list(rewards.keys())}")
                                    for key, value in rewards.items():
                                        print(f"      {key}: {value}")
                            else:
                                print(f"  ❌ No rewards structure found")
                                print(f"  Available keys: {list(summary_tx.keys())}")
                            
                            # Check for other important fields
                            important_fields = ['sia_points', 'session_duration_seconds', 'total_viewers', 'total_watch_time']
                            for field in important_fields:
                                if field in summary_tx:
                                    print(f"  {field}: {summary_tx[field]}")
                                else:
                                    print(f"  ❌ Missing {field}")
                        else:
                            print(f"  ❌ No summary transaction found")
                    
                    elif isinstance(block_data, dict):
                        print(f"Data is a dict with keys: {list(block_data.keys())}")
                    else:
                        print(f"Data is unexpected type: {type(block_data)}")
                        
                except json.JSONDecodeError as e:
                    print(f"❌ Failed to parse JSON: {e}")
                    print(f"Raw data: {block.data[:200]}...")
            else:
                print("❌ No data found")

if __name__ == "__main__":
    debug_live_session_summary_blocks()
