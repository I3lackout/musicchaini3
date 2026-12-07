#!/usr/bin/env python3
"""
BlockModel Previous Hash Fix Script
Fixes only BlockModel previous_hash chain - the main blockchain display
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from blockchain_models import BlockModel

def fix_blockmodel_chain():
    """Fix BlockModel previous_hash chain - index N should point to hash of index N-1"""
    with app.app_context():
        print("🔧 Fixing BlockModel previous_hash chain...")
        
        # Get all blocks ordered by index
        blocks = BlockModel.query.order_by(BlockModel.index.asc()).all()
        
        if not blocks:
            print("❌ No blocks found in database")
            return False
        
        print(f"📊 Found {len(blocks)} blocks")
        
        fixed_count = 0
        for block in blocks:
            if block.index == 0:
                # Genesis block should have previous_hash = "0"
                if block.previous_hash != "0":
                    block.previous_hash = "0"
                    fixed_count += 1
                    print(f"🔧 Fixed genesis block (index 0) previous_hash to '0'")
                else:
                    print(f"✅ Genesis block (index 0) previous_hash already correct")
            else:
                # Find previous block
                prev_block = BlockModel.query.filter_by(index=block.index - 1).first()
                if prev_block:
                    expected_prev_hash = prev_block.hash
                    if block.previous_hash != expected_prev_hash:
                        old_hash = block.previous_hash[:16] + "..." if block.previous_hash and len(block.previous_hash) > 16 else block.previous_hash
                        new_hash = expected_prev_hash[:16] + "..." if expected_prev_hash and len(expected_prev_hash) > 16 else expected_prev_hash
                        block.previous_hash = expected_prev_hash
                        fixed_count += 1
                        print(f"🔧 Fixed block #{block.index}: {old_hash} → {new_hash}")
                    else:
                        print(f"✅ Block #{block.index} previous_hash already correct")
                else:
                    print(f"❌ Block #{block.index} missing previous block #{block.index - 1}")
        
        if fixed_count > 0:
            try:
                db.session.commit()
                print(f"✅ Fixed {fixed_count} BlockModel previous_hash values")
            except Exception as e:
                print(f"❌ Failed to commit changes: {e}")
                db.session.rollback()
                return False
        else:
            print("✅ All BlockModel previous_hash values are already correct")
        
        return True

def verify_chain():
    """Verify the BlockModel chain is properly linked"""
    with app.app_context():
        print("\n🔍 Verifying BlockModel chain integrity...")
        
        blocks = BlockModel.query.order_by(BlockModel.index.asc()).all()
        errors = []
        
        for block in blocks:
            if block.index == 0:
                if block.previous_hash != "0":
                    errors.append(f"Genesis block #{block.index} has wrong previous_hash: {block.previous_hash}")
            else:
                prev_block = BlockModel.query.filter_by(index=block.index - 1).first()
                if not prev_block:
                    errors.append(f"Block #{block.index} missing previous block #{block.index - 1}")
                elif block.previous_hash != prev_block.hash:
                    errors.append(f"Block #{block.index} previous_hash doesn't match block #{block.index - 1} hash")
        
        if errors:
            print("❌ Chain integrity issues found:")
            for error in errors:
                print(f"   - {error}")
            return False
        else:
            print("✅ BlockModel chain integrity verified")
            print(f"✅ Chain: {len(blocks)} blocks properly linked")
            return True

def show_chain_status():
    """Show current chain status"""
    with app.app_context():
        print("\n📊 Current Blockchain Status:")
        print("-" * 60)
        
        blocks = BlockModel.query.order_by(BlockModel.index.asc()).all()
        
        for block in blocks:
            prev_display = block.previous_hash[:16] + "..." if block.previous_hash and len(block.previous_hash) > 16 else block.previous_hash
            hash_display = block.hash[:16] + "..." if block.hash and len(block.hash) > 16 else block.hash
            
            print(f"Block #{block.index}: {hash_display}")
            print(f"  Previous: {prev_display}")
            print(f"  Type: {block.block_type}")
            print(f"  Timestamp: {block.timestamp}")
            print("-" * 40)

def main():
    """Execute BlockModel previous hash fix"""
    print("🚀 BlockModel Previous Hash Fix")
    print("=" * 60)
    
    # Show current status
    show_chain_status()
    
    # Fix the chain
    success = fix_blockmodel_chain()
    
    if success:
        # Verify the fixes
        verify_chain()
        
        print("\n" + "=" * 60)
        print("🎉 BLOCKMODEL PREVIOUS HASHES FIXED!")
        print("🔄 Your blockchain display should now show correct links!")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("⚠️ Issues encountered during fix")
        print("=" * 60)

if __name__ == "__main__":
    main()
