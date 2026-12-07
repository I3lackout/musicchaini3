#!/usr/bin/env python3
"""
Debug script to examine block #149 data structure specifically
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import BlockModel as _BlockModel
import json

def debug_block_149():
    """Debug block #149 specifically"""
    with app.app_context():
        print("🔍 Finding block #149...")
        
        # Find block #149
        block = _BlockModel.query.filter(_BlockModel.index == 149).first()
        
        if block:
            print(f"✅ Found block #{block.index}")
            print(f"🔍 Block type: {block.block_type}")
            print(f"🔍 Hash: {block.hash}")
            print(f"🔍 Timestamp: {block.timestamp}")
            print(f"🔍 Data field: {block.data}")
            
            # Parse block data
            if block.data:
                try:
                    block_data = json.loads(block.data)
                    print(f"\n📊 Block data parsed successfully")
                    print(f"🔍 Data type: {type(block_data)}")
                    
                    if isinstance(block_data, list):
                        print(f"🔍 Data length: {len(block_data)}")
                        
                        # Show all transactions
                        for i, tx in enumerate(block_data):
                            print(f"\n📄 Transaction {i}:")
                            if isinstance(tx, dict):
                                print(f"  🔍 Type: {tx.get('tx_type', 'unknown')}")
                                print(f"  🔍 From: {tx.get('from_user', 'N/A')}")
                                print(f"  🔍 To: {tx.get('to_user', 'N/A')}")
                                print(f"  🔍 Amount: {tx.get('amount', 'N/A')}")
                                print(f"  🔍 Keys: {list(tx.keys())}")
                                
                                # If this is the summary transaction, show detailed structure
                                if tx.get('tx_type') == 'live_session_host_summary':
                                    print(f"  🎯 Found live_session_host_summary!")
                                    print(f"  🔍 All data:")
                                    for key, value in tx.items():
                                        if key == 'rewards':
                                            print(f"    {key}: {type(value)}")
                                            if isinstance(value, dict):
                                                for subkey, subvalue in value.items():
                                                    print(f"      {subkey}: {subvalue}")
                                        else:
                                            print(f"    {key}: {value}")
                            else:
                                print(f"  🔍 Raw data: {tx}")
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
                for i, tx in enumerate(block.transactions_rel):
                    print(f"  📄 Transaction {i}: {tx.tx_type} from {tx.from_user} to {tx.to_user} - {tx.amount}")
                    if tx.data:
                        print(f"    📎 Data: {tx.data}")
            else:
                print(f"⚠️ No transactions_rel found")
                
        else:
            print(f"❌ Block #149 not found")

if __name__ == '__main__':
    print("🚀 Starting block #149 debug...")
    debug_block_149()
    print("🏁 Debug completed")
