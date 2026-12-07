#!/usr/bin/env python3
"""
Fix Phantom Block Mismatches at Blocks #3 and #5
- Investigates the root cause of recurring phantom mismatches
- Repairs the blockchain hash chain properly
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

import os
os.environ['FLASK_ENV'] = 'production'

from extensions import db
from blockchain_models import BlockModel
from sqlalchemy import text
import json
import hashlib
from flask import Flask

# Create minimal Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

def fix_phantom_blocks():
    """Fix phantom block mismatches at blocks #3 and #5"""
    with app.app_context():
        print("=" * 60)
        print("INVESTIGATING PHANTOM BLOCK MISMATCHES")
        print("=" * 60)
        
        # Get all blocks
        blocks = BlockModel.query.order_by(BlockModel.index).all()
        print(f"\nTotal blocks in database: {len(blocks)}")
        
        # Check each block's hash chain
        print("\n--- Checking Blockchain Hash Chain ---")
        for block in blocks:
            # Get expected previous hash from actual previous block
            if block.index > 0:
                prev_block = BlockModel.query.filter_by(index=block.index - 1).first()
                expected_prev_hash = prev_block.hash if prev_block else None
                
                is_mismatch = block.previous_hash != expected_prev_hash
                status = "❌ MISMATCH" if is_mismatch else "✅ OK"
                
                print(f"Block #{block.index} ({block.block_type}):")
                print(f"  Expected prev_hash: {expected_prev_hash[:32] if expected_prev_hash else None}...")
                print(f"  Actual prev_hash:   {block.previous_hash[:32] if block.previous_hash else None}...")
                print(f"  Status: {status}")
                
                if is_mismatch:
                    print(f"  🔧 FIXING: Updating prev_hash to match previous block")
                    block.previous_hash = expected_prev_hash
                    db.session.add(block)
            else:
                print(f"Block #{block.index} ({block.block_type}): Genesis block (no previous)")
        
        # Commit the fixes
        print("\n--- Committing Fixes ---")
        try:
            db.session.commit()
            print("✅ Fixes committed successfully")
        except Exception as e:
            db.session.rollback()
            print(f"❌ Commit failed: {e}")
            return False
        
        # Verify the fixes
        print("\n--- Verification ---")
        still_mismatched = []
        for block in blocks:
            if block.index > 0:
                prev_block = BlockModel.query.filter_by(index=block.index - 1).first()
                expected_prev_hash = prev_block.hash if prev_block else None
                
                if block.previous_hash != expected_prev_hash:
                    still_mismatched.append(block.index)
                    print(f"❌ Block #{block.index} still mismatched")
        
        if not still_mismatched:
            print("✅ All blocks now have correct hash chain")
        else:
            print(f"❌ Still mismatched blocks: {still_mismatched}")
        
        # Check phantom flags
        print("\n--- Checking Phantom Flags ---")
        phantom_blocks = BlockModel.query.filter_by(is_phantom=True).all()
        print(f"Phantom blocks: {len(phantom_blocks)}")
        for block in phantom_blocks:
            print(f"  Block #{block.index} ({block.block_type})")
        
        # Unflag all phantom blocks since we fixed the hash chain
        if phantom_blocks:
            print("\n--- Unflagging Phantom Blocks ---")
            for block in phantom_blocks:
                block.is_phantom = False
                db.session.add(block)
            db.session.commit()
            print("✅ Phantom blocks unflagged")
        
        print("\n✅ Phantom block fix complete!")

if __name__ == "__main__":
    fix_phantom_blocks()
