#!/usr/bin/env python3
"""
Check Newest Blocks Script
Identifies the newest blocks and their previous hash relationships
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from blockchain_models import BlockModel

def check_newest_blocks():
    """Check the newest blocks and their previous hashes"""
    with app.app_context():
        print("🔍 Checking newest blocks...")
        
        # Get all blocks ordered by index (newest last)
        blocks = BlockModel.query.order_by(BlockModel.index.asc()).all()
        
        if not blocks:
            print("❌ No blocks found")
            return
        
        print(f"📊 Total blocks: {len(blocks)}")
        print("=" * 80)
        
        # Show all blocks with their relationships
        for i, block in enumerate(blocks):
            prev_hash_display = block.previous_hash[:16] + "..." if block.previous_hash and len(block.previous_hash) > 16 else block.previous_hash
            hash_display = block.hash[:16] + "..." if block.hash and len(block.hash) > 16 else block.hash
            
            print(f"Block #{block.index} ({block.block_type})")
            print(f"  Hash: {hash_display}")
            print(f"  Previous Hash: {prev_hash_display}")
            
            # Check if previous hash is correct
            if block.index == 0:
                if block.previous_hash == "0":
                    print(f"  ✅ Previous hash correct (genesis)")
                else:
                    print(f"  ❌ Previous hash wrong (should be '0')")
            else:
                # Find what the previous hash should be
                prev_block = BlockModel.query.filter_by(index=block.index - 1).first()
                if prev_block:
                    expected_hash = prev_block.hash
                    if block.previous_hash == expected_hash:
                        print(f"  ✅ Previous hash correct (points to block #{block.index - 1})")
                    else:
                        expected_display = expected_hash[:16] + "..." if expected_hash and len(expected_hash) > 16 else expected_hash
                        print(f"  ❌ Previous hash WRONG!")
                        print(f"     Expected: {expected_display} (block #{block.index - 1})")
                        print(f"     Actual: {prev_hash_display}")
                else:
                    print(f"  ❌ Missing previous block #{block.index - 1}")
            
            print("-" * 80)
        
        # Show the 2 newest blocks specifically
        print("\n🎯 FOCUS: 2 Newest Blocks")
        print("=" * 80)
        
        if len(blocks) >= 2:
            newest_blocks = blocks[-2:]
            for block in newest_blocks:
                prev_hash_display = block.previous_hash[:16] + "..." if block.previous_hash and len(block.previous_hash) > 16 else block.previous_hash
                hash_display = block.hash[:16] + "..." if block.hash and len(block.hash) > 16 else block.hash
                
                print(f"Block #{block.index} ({block.block_type})")
                print(f"  Hash: {hash_display}")
                print(f"  Previous Hash: {prev_hash_display}")
                
                # Check correctness
                if block.index == 0:
                    status = "✅" if block.previous_hash == "0" else "❌"
                else:
                    prev_block = BlockModel.query.filter_by(index=block.index - 1).first()
                    if prev_block and block.previous_hash == prev_block.hash:
                        status = "✅"
                    else:
                        status = "❌"
                
                print(f"  Status: {status}")
                print("-" * 40)

if __name__ == "__main__":
    check_newest_blocks()
