#!/usr/bin/env python3
"""
Debug script to check ActionBlock data in the database
"""

import sys
import os
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

def debug_actionblocks():
    """Debug ActionBlock data to see why fields are empty"""
    try:
        from app import app
        from extensions import db
        from blockchain_models import ActionBlock
        
        print("🔍 Debugging ActionBlock data...")
        
        with app.app_context():
            # Get all ActionBlocks
            action_blocks = ActionBlock.query.order_by(ActionBlock.created_at.asc()).all()
            
            print(f"Found {len(action_blocks)} ActionBlocks:")
            
            for ab in action_blocks:
                print(f"\n--- ActionBlock #{ab.id} ---")
                print(f"Block Number: {ab.block_number}")
                print(f"Block Hash: {ab.block_hash}")
                print(f"Action Type: {ab.action_type}")
                print(f"Actor User ID: {ab.actor_user_id}")
                print(f"Target User ID: {ab.target_user_id}")
                print(f"Previous Hash: {ab.prev_hash}")
                print(f"Created At: {ab.created_at}")
                print(f"Payload JSON: {ab.payload_json}")
                print(f"Chain Effects JSON: {ab.chain_effects_json}")
                print(f"Confirmation Hash: {ab.confirmation_hash}")
                
                # Check if any fields are None/empty
                empty_fields = []
                if not ab.action_type:
                    empty_fields.append("action_type")
                if not ab.actor_user_id:
                    empty_fields.append("actor_user_id")
                if not ab.block_number:
                    empty_fields.append("block_number")
                if not ab.prev_hash:
                    empty_fields.append("prev_hash")
                
                if empty_fields:
                    print(f"⚠️  Empty fields: {empty_fields}")
                else:
                    print("✅ All fields populated")
        
        return True
        
    except Exception as e:
        print(f"❌ Error debugging ActionBlocks: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = debug_actionblocks()
    sys.exit(0 if success else 1)
