#!/usr/bin/env python3
"""
Fix ActionBlock Freebie Transfer
Fixes previous hash logic and ensures proper chain effects for FREEBIE_TRANSFER action blocks
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from blockchain_models import ActionBlock, BlockModel
from sqlalchemy import text
from datetime import datetime, timezone

def fix_actionblock_previous_hashes():
    """Fix ActionBlock previous_hash logic to link correctly"""
    with app.app_context():
        print("🔧 Fixing ActionBlock Previous Hashes...")
        
        # Get all ActionBlocks ordered by block_number
        actionblocks = ActionBlock.query.order_by(ActionBlock.block_number.asc()).all()
        
        if not actionblocks:
            print("ℹ️ No ActionBlocks found")
            return True
        
        fixed_count = 0
        for block in actionblocks:
            # Calculate correct previous hash
            if block.block_number == 1:
                # First ActionBlock should link to the last BlockModel
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                if last_blockmodel and block.prev_hash != last_blockmodel.hash:
                    old_hash = block.prev_hash[:16] + "..." if block.prev_hash and len(block.prev_hash) > 16 else block.prev_hash
                    new_hash = last_blockmodel.hash[:16] + "..." if last_blockmodel.hash and len(last_blockmodel.hash) > 16 else last_blockmodel.hash
                    
                    block.prev_hash = last_blockmodel.hash
                    fixed_count += 1
                    print(f"🔧 Fixed ActionBlock #{block.block_number}: {old_hash} → {new_hash}")
            else:
                # Subsequent ActionBlocks should link to previous ActionBlock's confirmation_hash
                prev_actionblock = ActionBlock.query.filter_by(block_number=block.block_number - 1).first()
                if prev_actionblock and prev_actionblock.confirmation_hash:
                    if block.prev_hash != prev_actionblock.confirmation_hash:
                        old_hash = block.prev_hash[:16] + "..." if block.prev_hash and len(block.prev_hash) > 16 else block.prev_hash
                        new_hash = prev_actionblock.confirmation_hash[:16] + "..." if prev_actionblock.confirmation_hash and len(prev_actionblock.confirmation_hash) > 16 else prev_actionblock.confirmation_hash
                        
                        block.prev_hash = prev_actionblock.confirmation_hash
                        fixed_count += 1
                        print(f"🔧 Fixed ActionBlock #{block.block_number}: {old_hash} → {new_hash}")
        
        if fixed_count > 0:
            db.session.commit()
            print(f"✅ Fixed {fixed_count} ActionBlock previous_hash values")
        else:
            print("✅ All ActionBlock previous_hash values already correct")
        
        return True

def fix_actionblock_chain_effects():
    """Fix ActionBlock chain effects - ensure they're properly saved"""
    with app.app_context():
        print("\n🔧 Fixing ActionBlock Chain Effects...")
        
        # Get FREEBIE_TRANSFER blocks that might have missing chain effects
        freebie_blocks = ActionBlock.query.filter_by(action_type='FREEBIE_TRANSFER').all()
        
        if not freebie_blocks:
            print("ℹ️ No FREEBIE_TRANSFER ActionBlocks found")
            return True
        
        fixed_count = 0
        for block in freebie_blocks:
            # Check if chain_effects_json is empty or missing
            if not block.chain_effects_json or 'effects' not in block.chain_effects_json:
                print(f"🔧 Adding chain effects to ActionBlock #{block.block_number}")
                
                # Reconstruct chain effects from payload if available
                if block.payload_json and 'freebie_transfers' in block.payload_json:
                    freebie_transfers = block.payload_json['freebie_transfers']
                    
                    # Initialize chain_effects_json
                    if not block.chain_effects_json:
                        block.chain_effects_json = {}
                    
                    if 'effects' not in block.chain_effects_json:
                        block.chain_effects_json['effects'] = []
                    
                    # Add FREEBIE_TRANSFER effect
                    block.chain_effects_json['effects'].append({
                        'type': 'FREEBIE_TRANSFER',
                        'details': {
                            'user_id': block.actor_user_id,
                            'transfers': freebie_transfers,
                            'total_transferred': sum(freebie_transfers.values()) if freebie_transfers else 0,
                            'permanent': True
                        },
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    })
                    
                    # Add ECONOMIC_EVENT effect
                    block.chain_effects_json['effects'].append({
                        'type': 'ECONOMIC_EVENT',
                        'details': {
                            'event_type': 'freebie_transfer',
                            'resource_transfers': freebie_transfers,
                            'delta_ledger_balanced': True
                        },
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    })
                    
                    fixed_count += 1
                else:
                    print(f"⚠️ ActionBlock #{block.block_number} has no payload data")
        
        if fixed_count > 0:
            db.session.commit()
            print(f"✅ Fixed {fixed_count} ActionBlock chain effects")
        else:
            print("✅ All ActionBlock chain effects already correct")
        
        return True

def verify_actionblock_fixes():
    """Verify ActionBlock fixes"""
    with app.app_context():
        print("\n🔍 Verifying ActionBlock Fixes...")
        
        # Show all ActionBlocks with their status
        actionblocks = ActionBlock.query.order_by(ActionBlock.block_number.asc()).all()
        
        print("📊 ActionBlock Status:")
        print("-" * 80)
        
        for block in actionblocks:
            prev_display = block.prev_hash[:16] + "..." if block.prev_hash and len(block.prev_hash) > 16 else block.prev_hash
            hash_display = block.block_hash[:16] + "..." if block.block_hash and len(block.block_hash) > 16 else block.block_hash
            
            print(f"ActionBlock #{block.block_number} ({block.action_type})")
            print(f"  Hash: {hash_display}")
            print(f"  Previous: {prev_display}")
            print(f"  Chain Effects: {len(block.chain_effects_json.get('effects', [])) if block.chain_effects_json else 0}")
            
            # Check previous hash correctness
            if block.block_number == 1:
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                expected_hash = last_blockmodel.hash if last_blockmodel else None
                status = "✅" if expected_hash and block.prev_hash == expected_hash else "❌"
            else:
                prev_actionblock = ActionBlock.query.filter_by(block_number=block.block_number - 1).first()
                expected_hash = prev_actionblock.confirmation_hash if prev_actionblock else None
                status = "✅" if expected_hash and block.prev_hash == expected_hash else "❌"
            
            print(f"  Status: {status}")
            print("-" * 40)

def main():
    """Execute ActionBlock fixes"""
    print("🚀 ActionBlock Freebie Transfer Fix")
    print("=" * 80)
    
    success = True
    
    # Fix previous hashes
    success &= fix_actionblock_previous_hashes()
    
    # Fix chain effects
    success &= fix_actionblock_chain_effects()
    
    # Verify fixes
    verify_actionblock_fixes()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 ACTIONBLOCK FREEBIE TRANSFER FIX COMPLETE!")
        print("🔄 Previous hashes and chain effects are now fixed!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 80)

if __name__ == "__main__":
    main()
