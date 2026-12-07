#!/usr/bin/env python3
"""
Fix Existing TrackBlocks Previous Hashes (Corrected)
Fixes existing TrackBlocks with incorrect previous hashes using correct column names
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
from datetime import datetime, timezone

def fix_existing_trackblocks():
    """Fix existing TrackBlocks with incorrect previous hashes"""
    with app.app_context():
        print("🔧 Fixing Existing TrackBlocks Previous Hashes...")
        
        try:
            # Get all TrackBlocks ordered by id (using correct column names)
            result = db.session.execute(text("""
                SELECT id, block_hash, previous_hash, confirmation_hash
                FROM trackblock 
                ORDER BY id ASC
            """))
            trackblocks = result.fetchall()
            
            if not trackblocks:
                print("ℹ️ No TrackBlocks found")
                return True
            
            print(f"📊 Found {len(trackblocks)} TrackBlocks")
            
            # Get all ActionBlocks for reference
            result = db.session.execute(text("""
                SELECT block_number, confirmation_hash FROM actionblock 
                ORDER BY block_number ASC
            """))
            actionblocks = result.fetchall()
            actionblock_map = {ab[0]: ab[1] for ab in actionblocks}
            
            # Get BlockModel hashes for reference
            result = db.session.execute(text("""
                SELECT `index`, hash FROM blocks ORDER BY `index` ASC
            """))
            blockmodels = result.fetchall()
            blockmodel_map = {bm[0]: bm[1] for bm in blockmodels}
            
            fixed_count = 0
            
            for block in trackblocks:
                block_id, block_hash, prev_hash, confirmation_hash = block
                
                # Calculate correct previous hash
                if block_id == 1:
                    # First TrackBlock - should link to last ActionBlock or BlockModel
                    if actionblocks:
                        # Find the last ActionBlock
                        last_actionblock_num = max(actionblock_map.keys())
                        expected_prev_hash = actionblock_map[last_actionblock_num]
                        print(f"TrackBlock #{block_id}: First block linking to ActionBlock #{last_actionblock_num}")
                    else:
                        # No ActionBlocks, link to last BlockModel
                        last_blockmodel_index = max(blockmodel_map.keys())
                        expected_prev_hash = blockmodel_map[last_blockmodel_index]
                        print(f"TrackBlock #{block_id}: First block linking to BlockModel #{last_blockmodel_index}")
                else:
                    # Subsequent TrackBlocks - should link to previous TrackBlock's confirmation_hash
                    result = db.session.execute(text("""
                        SELECT confirmation_hash FROM trackblock 
                        WHERE id = :prev_id
                    """), {"prev_id": block_id - 1})
                    prev_trackblock = result.fetchone()
                    expected_prev_hash = prev_trackblock[0] if prev_trackblock else None
                    print(f"TrackBlock #{block_id}: Linking to TrackBlock #{block_id - 1}")
                
                if expected_prev_hash and prev_hash != expected_prev_hash:
                    # Update previous hash
                    db.session.execute(text("""
                        UPDATE trackblock SET previous_hash = :new_hash 
                        WHERE id = :block_id
                    """), {"new_hash": expected_prev_hash, "block_id": block_id})
                    
                    fixed_count += 1
                    print(f"🔧 Fixed TrackBlock #{block_id} previous_hash")
                else:
                    print(f"✅ TrackBlock #{block_id} previous_hash already correct")
            
            if fixed_count > 0:
                db.session.commit()
                print(f"✅ Fixed {fixed_count} TrackBlock previous_hash values")
            else:
                print("✅ All TrackBlock previous_hash values already correct")
            
            return True
            
        except Exception as e:
            print(f"❌ Error: {e}")
            db.session.rollback()
            return False

def verify_trackblock_fixes():
    """Verify TrackBlock fixes"""
    with app.app_context():
        print("\n🔍 Verifying TrackBlock Fixes...")
        
        try:
            result = db.session.execute(text("""
                SELECT id, block_hash, previous_hash, confirmation_hash
                FROM trackblock 
                ORDER BY id ASC
            """))
            trackblocks = result.fetchall()
            
            print("📊 TrackBlock Status:")
            print("-" * 80)
            
            for block in trackblocks:
                block_id, block_hash, prev_hash, confirmation_hash = block
                
                prev_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                hash_display = block_hash[:16] + "..." if block_hash and len(block_hash) > 16 else block_hash
                
                print(f"TrackBlock #{block_id}")
                print(f"  Hash: {hash_display}")
                print(f"  Previous: {prev_display}")
                print(f"  Confirmation: {confirmation_hash[:16] + '...' if confirmation_hash and len(confirmation_hash) > 16 else confirmation_hash}")
                print("-" * 40)
                
        except Exception as e:
            print(f"❌ Verification error: {e}")

def main():
    """Execute TrackBlock fixes"""
    print("🚀 Fix Existing TrackBlocks (Corrected)")
    print("=" * 80)
    
    success = fix_existing_trackblocks()
    
    if success:
        verify_trackblock_fixes()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 TRACKBLOCK FIX COMPLETE!")
        print("🔄 TrackBlocks should now have proper sequential linking!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 80)

if __name__ == "__main__":
    main()
