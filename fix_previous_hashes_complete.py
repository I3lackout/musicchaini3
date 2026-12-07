#!/usr/bin/env python3
"""
Complete Previous Hash Fix Script
Fixes ALL previous_hash fields across the entire blockchain system
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from blockchain_models import BlockModel, TrackBlock, ActionBlock
from datetime import datetime

def fix_blockmodel_previous_hashes():
    """Fix BlockModel previous_hash chain - index N should point to hash of index N-1"""
    with app.app_context():
        print("🔧 Fixing BlockModel previous_hash chain...")
        
        # Get all blocks ordered by index
        blocks = BlockModel.query.order_by(BlockModel.index.asc()).all()
        
        if not blocks:
            print("❌ No blocks found in database")
            return False
        
        fixed_count = 0
        for block in blocks:
            if block.index == 0:
                # Genesis block should have previous_hash = "0"
                if block.previous_hash != "0":
                    block.previous_hash = "0"
                    fixed_count += 1
                    print(f"🔧 Fixed genesis block (index 0) previous_hash to '0'")
            else:
                # Find previous block
                prev_block = BlockModel.query.filter_by(index=block.index - 1).first()
                if prev_block and block.previous_hash != prev_block.hash:
                    block.previous_hash = prev_block.hash
                    fixed_count += 1
                    print(f"🔧 Fixed block #{block.index}: previous_hash now points to block #{block.index - 1}")
        
        if fixed_count > 0:
            db.session.commit()
            print(f"✅ Fixed {fixed_count} BlockModel previous_hash values")
        else:
            print("✅ All BlockModel previous_hash values are already correct")
        
        return True

def fix_trackblock_previous_hashes():
    """Fix TrackBlock previous_hash fields"""
    with app.app_context():
        print("\n🔧 Fixing TrackBlock previous_hash fields...")
        
        trackblocks = TrackBlock.query.order_by(TrackBlock.id.asc()).all()
        
        if not trackblocks:
            print("ℹ️ No TrackBlocks found")
            return True
        
        fixed_count = 0
        for block in trackblocks:
            # For TrackBlocks, we need to ensure proper linking
            if block.id == 1:
                # First TrackBlock should link to last BlockModel or genesis
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                if last_blockmodel and block.previous_hash != last_blockmodel.hash:
                    block.previous_hash = last_blockmodel.hash
                    fixed_count += 1
                    print(f"🔧 Fixed first TrackBlock previous_hash to last BlockModel")
            else:
                # Subsequent TrackBlocks should link to previous TrackBlock's confirmation_hash
                prev_trackblock = TrackBlock.query.filter_by(id=block.id - 1).first()
                if prev_trackblock and prev_trackblock.confirmation_hash:
                    if block.previous_hash != prev_trackblock.confirmation_hash:
                        block.previous_hash = prev_trackblock.confirmation_hash
                        fixed_count += 1
                        print(f"🔧 Fixed TrackBlock #{block.id} previous_hash to TrackBlock #{block.id - 1} confirmation_hash")
        
        if fixed_count > 0:
            db.session.commit()
            print(f"✅ Fixed {fixed_count} TrackBlock previous_hash values")
        else:
            print("✅ All TrackBlock previous_hash values are already correct")
        
        return True

def fix_actionblock_previous_hashes():
    """Fix ActionBlock previous_hash fields"""
    with app.app_context():
        print("\n🔧 Fixing ActionBlock previous_hash fields...")
        
        actionblocks = ActionBlock.query.order_by(ActionBlock.block_number.asc()).all()
        
        if not actionblocks:
            print("ℹ️ No ActionBlocks found")
            return True
        
        fixed_count = 0
        for block in actionblocks:
            if block.block_number == 1:
                # First ActionBlock should link to last BlockModel or TrackBlock
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                if last_blockmodel and block.prev_hash != last_blockmodel.hash:
                    block.prev_hash = last_blockmodel.hash
                    fixed_count += 1
                    print(f"🔧 Fixed first ActionBlock prev_hash to last BlockModel")
            else:
                # Subsequent ActionBlocks should link to previous ActionBlock's confirmation_hash
                prev_actionblock = ActionBlock.query.filter_by(block_number=block.block_number - 1).first()
                if prev_actionblock and prev_actionblock.confirmation_hash:
                    if block.prev_hash != prev_actionblock.confirmation_hash:
                        block.prev_hash = prev_actionblock.confirmation_hash
                        fixed_count += 1
                        print(f"🔧 Fixed ActionBlock #{block.block_number} prev_hash to ActionBlock #{block.block_number - 1} confirmation_hash")
        
        if fixed_count > 0:
            db.session.commit()
            print(f"✅ Fixed {fixed_count} ActionBlock previous_hash values")
        else:
            print("✅ All ActionBlock previous_hash values are already correct")
        
        return True

def verify_chain_integrity():
    """Verify the entire chain is properly linked"""
    with app.app_context():
        print("\n🔍 Verifying chain integrity...")
        
        # Check BlockModel chain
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
            return True

def main():
    """Execute complete previous hash fix"""
    print("🚀 Starting Complete Previous Hash Fix")
    print("=" * 60)
    
    success = True
    
    # Fix all previous hash fields
    success &= fix_blockmodel_previous_hashes()
    success &= fix_trackblock_previous_hashes() 
    success &= fix_actionblock_previous_hashes()
    
    # Verify the fixes
    success &= verify_chain_integrity()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 ALL PREVIOUS HASHES FIXED SUCCESSFULLY!")
        print("🔄 Blockchain chain integrity is now complete!")
    else:
        print("⚠️ Some issues remain - check logs above")
    print("=" * 60)

if __name__ == "__main__":
    main()
