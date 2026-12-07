#!/usr/bin/env python3
"""
Fix ActionBlock Creation Logic
Updates the ActionBlock factory to ensure proper previous hash linking and chain effects
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

def fix_actionblock_previous_hash_logic():
    """Fix the _get_previous_hash method in ActionBlock model"""
    file_path = "/home/i3lackout/Documents/musicchaini3_backup_extracted/blockchain_models.py"
    
    # Read the current ActionBlock _get_previous_hash method
    with open(file_path, 'r') as f:
        content = f.read()
    
    # Find the ActionBlock _get_previous_hash method and replace it
    old_method = '''    def _get_previous_hash(self):
        """Get previous hash from actionblocks or trackblocks confirmation hashes, or most frequent last block from main blockchain"""
        # First, try to get previous confirmation hash from actionblocks
        prev_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
        if prev_actionblock and prev_actionblock.confirmation_hash:
            # Use the previous actionblock's confirmation hash
            return prev_actionblock.confirmation_hash
        
        # Second, try to get previous confirmation hash from trackblocks (upload blocks)
        prev_trackblock = TrackBlock.query.order_by(TrackBlock.id.desc()).first()
        if prev_trackblock and prev_trackblock.confirmation_hash:
            # Use the previous trackblock's confirmation hash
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
        """Get previous hash for ActionBlock - ensures proper sequential linking"""
        # For ActionBlocks, we need sequential linking based on block_number
        
        # Get the highest block_number to determine what this should be
        last_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
        
        if not last_actionblock:
            # This is the first ActionBlock - link to the most recent BlockModel
            last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
            if last_blockmodel:
                return last_blockmodel.hash
            else:
                # Fallback to genesis block
                genesis_block = BlockModel.query.filter_by(index=2).first()
                return genesis_block.hash if genesis_block else None
        else:
            # This is not the first ActionBlock - link to previous ActionBlock's confirmation_hash
            if last_actionblock.confirmation_hash:
                return last_actionblock.confirmation_hash
            else:
                # Fallback: try to get confirmation hash from trackblocks
                prev_trackblock = TrackBlock.query.order_by(TrackBlock.id.desc()).first()
                if prev_trackblock and prev_trackblock.confirmation_hash:
                    return prev_trackblock.confirmation_hash
                
                # Final fallback to BlockModel
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                return last_blockmodel.hash if last_blockmodel else None'''
    
    if old_method in content:
        content = content.replace(old_method, new_method)
        
        with open(file_path, 'w') as f:
            f.write(content)
        
        print("✅ Fixed ActionBlock _get_previous_hash method")
        return True
    else:
        print("⚠️ Could not find ActionBlock _get_previous_hash method to fix")
        return False

def fix_actionblock_factory_logic():
    """Ensure ActionBlock factory creates proper confirmation hashes"""
    file_path = "/home/i3lackout/Documents/musicchaini3_backup_extracted/action_block_factory.py"
    
    with open(file_path, 'r') as f:
        content = f.read()
    
    # Find the create_action_block method and ensure it generates confirmation hash
    create_action_block_start = content.find("def create_action_block(")
    if create_action_block_start == -1:
        print("⚠️ Could not find create_action_block method")
        return False
    
    # Find the end of the method (next method or class)
    method_end = content.find("\n    @", create_action_block_start + 1)
    if method_end == -1:
        method_end = content.find("\ndef ", create_action_block_start + 1)
    if method_end == -1:
        method_end = len(content)
    
    method_content = content[create_action_block_start:method_end]
    
    # Check if confirmation hash generation is included
    if "generate_confirmation_hash" not in method_content:
        # Add confirmation hash generation before return
        return_statement = content.find("return action_block", create_action_block_start, method_end)
        if return_statement != -1:
            # Insert confirmation hash generation before return
            insertion_point = return_statement
            confirmation_code = """        # Generate confirmation hash for linking
        action_block.generate_confirmation_hash()
        
        """
            
            content = content[:insertion_point] + confirmation_code + content[insertion_point:]
            
            with open(file_path, 'w') as f:
                f.write(content)
            
            print("✅ Added confirmation hash generation to ActionBlock factory")
            return True
        else:
            print("⚠️ Could not find return statement in create_action_block")
            return False
    else:
        print("✅ ActionBlock factory already has confirmation hash generation")
        return True

def main():
    """Execute ActionBlock creation logic fixes"""
    print("🚀 Fixing ActionBlock Creation Logic")
    print("=" * 80)
    
    success = True
    
    # Fix ActionBlock previous hash logic
    success &= fix_actionblock_previous_hash_logic()
    
    # Fix ActionBlock factory logic
    success &= fix_actionblock_factory_logic()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 ACTIONBLOCK CREATION LOGIC FIXED!")
        print("🔄 Future ActionBlocks will have proper previous hashes and chain effects!")
    else:
        print("⚠️ Some issues encountered during fix")
    print("=" * 80)

if __name__ == "__main__":
    main()
