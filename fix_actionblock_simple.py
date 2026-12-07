#!/usr/bin/env python3
"""
Simple ActionBlock Fix for FREEBIE_TRANSFER
Fixes previous hashes and chain effects using direct SQL
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
from datetime import datetime, timezone

def fix_actionblock_with_sql():
    """Fix ActionBlock using direct SQL to avoid model issues"""
    with app.app_context():
        print("🔧 Fixing ActionBlock Previous Hashes (Direct SQL)...")
        
        # Get all ActionBlocks ordered by block_number
        try:
            result = db.session.execute(text("""
                SELECT block_number, block_hash, prev_hash, action_type, payload_json, chain_effects_json
                FROM actionblock 
                ORDER BY block_number ASC
            """))
            actionblocks = result.fetchall()
            
            if not actionblocks:
                print("ℹ️ No ActionBlocks found")
                return True
            
            print(f"📊 Found {len(actionblocks)} ActionBlocks")
            
            # Get the last BlockModel hash for first ActionBlock
            result = db.session.execute(text("""
                SELECT hash FROM blocks ORDER BY `index` DESC LIMIT 1
            """))
            last_blockmodel = result.fetchone()
            last_blockmodel_hash = last_blockmodel[0] if last_blockmodel else None
            
            fixed_count = 0
            
            for block in actionblocks:
                block_number, block_hash, prev_hash, action_type, payload_json, chain_effects_json = block
                
                # Calculate correct previous hash
                if block_number == 1:
                    # First ActionBlock should link to last BlockModel
                    expected_prev_hash = last_blockmodel_hash
                else:
                    # Subsequent ActionBlocks should link to previous ActionBlock's confirmation_hash
                    result = db.session.execute(text("""
                        SELECT confirmation_hash FROM actionblock 
                        WHERE block_number = :prev_block_number
                    """), {"prev_block_number": block_number - 1})
                    prev_block = result.fetchone()
                    expected_prev_hash = prev_block[0] if prev_block else None
                
                if expected_prev_hash and prev_hash != expected_prev_hash:
                    # Update previous hash
                    db.session.execute(text("""
                        UPDATE actionblock SET prev_hash = :new_hash 
                        WHERE block_number = :block_number
                    """), {"new_hash": expected_prev_hash, "block_number": block_number})
                    
                    fixed_count += 1
                    print(f"🔧 Fixed ActionBlock #{block_number} previous_hash")
                
                # Fix chain effects for FREEBIE_TRANSFER blocks
                if action_type == 'FREEBIE_TRANSFER':
                    if not chain_effects_json or 'effects' not in chain_effects_json:
                        print(f"🔧 Adding chain effects to ActionBlock #{block_number}")
                        
                        # Reconstruct chain effects from payload
                        if payload_json and 'freebie_transfers' in payload_json:
                            new_chain_effects = {
                                'effects': [
                                    {
                                        'type': 'FREEBIE_TRANSFER',
                                        'details': {
                                            'user_id': None,  # Will be filled from actor_user_id
                                            'transfers': payload_json['freebie_transfers'],
                                            'total_transferred': sum(payload_json['freebie_transfers'].values()) if payload_json['freebie_transfers'] else 0,
                                            'permanent': True
                                        },
                                        'timestamp': datetime.now(timezone.utc).isoformat()
                                    },
                                    {
                                        'type': 'ECONOMIC_EVENT',
                                        'details': {
                                            'event_type': 'freebie_transfer',
                                            'resource_transfers': payload_json['freebie_transfers'],
                                            'delta_ledger_balanced': True
                                        },
                                        'timestamp': datetime.now(timezone.utc).isoformat()
                                    }
                                ]
                            }
                            
                            # Update chain effects
                            db.session.execute(text("""
                                UPDATE actionblock SET chain_effects_json = :chain_effects
                                WHERE block_number = :block_number
                            """), {"chain_effects": str(new_chain_effects), "block_number": block_number})
                            
                            fixed_count += 1
            
            if fixed_count > 0:
                db.session.commit()
                print(f"✅ Fixed {fixed_count} ActionBlock issues")
            else:
                print("✅ All ActionBlocks already correct")
            
            return True
            
        except Exception as e:
            print(f"❌ Error: {e}")
            db.session.rollback()
            return False

def verify_actionblock_fixes():
    """Verify ActionBlock fixes"""
    with app.app_context():
        print("\n🔍 Verifying ActionBlock Fixes...")
        
        try:
            result = db.session.execute(text("""
                SELECT block_number, block_hash, prev_hash, action_type, chain_effects_json
                FROM actionblock 
                ORDER BY block_number ASC
            """))
            actionblocks = result.fetchall()
            
            print("📊 ActionBlock Status:")
            print("-" * 80)
            
            for block in actionblocks:
                block_number, block_hash, prev_hash, action_type, chain_effects_json = block
                
                prev_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                hash_display = block_hash[:16] + "..." if block_hash and len(block_hash) > 16 else block_hash
                
                print(f"ActionBlock #{block_number} ({action_type})")
                print(f"  Hash: {hash_display}")
                print(f"  Previous: {prev_display}")
                
                # Count chain effects
                try:
                    import json
                    if chain_effects_json:
                        effects = json.loads(chain_effects_json)
                        effect_count = len(effects.get('effects', []))
                    else:
                        effect_count = 0
                except:
                    effect_count = 0
                
                print(f"  Chain Effects: {effect_count}")
                print("-" * 40)
                
        except Exception as e:
            print(f"❌ Verification error: {e}")

def main():
    """Execute ActionBlock fixes"""
    print("🚀 Simple ActionBlock Fix")
    print("=" * 80)
    
    success = fix_actionblock_with_sql()
    
    if success:
        verify_actionblock_fixes()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 ACTIONBLOCK FIX COMPLETE!")
        print("🔄 FREEBIE_TRANSFER blocks should now have proper chain effects!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 80)

if __name__ == "__main__":
    main()
