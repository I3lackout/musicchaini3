#!/usr/bin/env python3
"""
Fix TrackBlock Previous Hash Logic
Fixes TrackBlock _get_previous_hash method for proper sequential linking
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

def fix_trackblock_previous_hash_logic():
    """Fix the TrackBlock _get_previous_hash method"""
    file_path = "/home/i3lackout/Documents/musicchaini3_backup_extracted/blockchain_models.py"
    
    # Read the current content
    with open(file_path, 'r') as f:
        content = f.read()
    
    # Find the TrackBlock _get_previous_hash method
    old_method = '''    def _get_previous_hash(self):
        """Get previous hash from action blocks confirmation hashes or most recent block from main blockchain"""
        # First, try to get previous confirmation hash from action blocks
        prev_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
        if prev_actionblock and prev_actionblock.confirmation_hash:
            # Use the previous action block's confirmation hash
            return prev_actionblock.confirmation_hash
        
        # Second, try to get previous confirmation hash from track blocks
        prev_trackblock = TrackBlock.query.order_by(TrackBlock.id.desc()).first()
        if prev_trackblock and prev_trackblock.confirmation_hash:
            # Use the previous track block's confirmation hash
            return prev_trackblock.confirmation_hash
        
        # Fall back to most recent block from main blockchain (BlockModel)
        last_block = BlockModel.query.order_by(BlockModel.index.desc()).first()
        if last_block:
            # Link to the most recent block's hash (not its previous_hash)
            return last_block.hash
        
        # Final fallback to main BlockModel genesis block hash (index 2 - itc-genesis)
        genesis_block = BlockModel.query.filter_by(index=2).first()
        return genesis_block.hash if genesis_block else None'''
    
    new_method = '''    def _get_previous_hash(self):
        """Get previous hash for TrackBlock - ensures proper sequential linking"""
        # For TrackBlocks, we need to find the immediate predecessor in the chain
        
        # Get the highest TrackBlock ID to determine what this should be
        last_trackblock = TrackBlock.query.order_by(TrackBlock.id.desc()).first()
        
        if not last_trackblock:
            # This is the first TrackBlock - check for ActionBlocks first
            prev_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
            if prev_actionblock and prev_actionblock.confirmation_hash:
                return prev_actionblock.confirmation_hash
            
            # No ActionBlocks, fall back to BlockModel
            last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
            if last_blockmodel:
                return last_blockmodel.hash
            else:
                # Final fallback to genesis block
                genesis_block = BlockModel.query.filter_by(index=2).first()
                return genesis_block.hash if genesis_block else None
        else:
            # This is not the first TrackBlock - link to previous TrackBlock's confirmation_hash
            if last_trackblock.confirmation_hash:
                return last_trackblock.confirmation_hash
            else:
                # Fallback: try ActionBlocks
                prev_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
                if prev_actionblock and prev_actionblock.confirmation_hash:
                    return prev_actionblock.confirmation_hash
                
                # Final fallback to BlockModel
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                return last_blockmodel.hash if last_blockmodel else None'''
    
    if old_method in content:
        content = content.replace(old_method, new_method)
        
        with open(file_path, 'w') as f:
            f.write(content)
        
        print("✅ Fixed TrackBlock _get_previous_hash method")
        return True
    else:
        print("⚠️ Could not find TrackBlock _get_previous_hash method to fix")
        return False

def main():
    """Execute TrackBlock previous hash fix"""
    print("🚀 Fixing TrackBlock Previous Hash Logic")
    print("=" * 80)
    
    success = fix_trackblock_previous_hash_logic()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 TRACKBLOCK PREVIOUS HASH LOGIC FIXED!")
        print("🔄 Future TrackBlocks will have proper sequential linking!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 80)

if __name__ == "__main__":
    main()
