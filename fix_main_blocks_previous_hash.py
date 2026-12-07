#!/usr/bin/env python3
"""
Fix Main Blocks Previous Hashes
Fixes Upload Blocks and other blocks in main blocks table with incorrect previous hashes
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
from datetime import datetime, timezone

def fix_main_blocks_previous_hash():
    """Fix main blocks table previous hashes for proper sequential linking"""
    with app.app_context():
        print("🔧 Fixing Main Blocks Previous Hashes...")
        
        try:
            # Get all blocks ordered by index
            result = db.session.execute(text("""
                SELECT `index`, block_type, hash, previous_hash, data
                FROM blocks 
                ORDER BY `index` ASC
            """))
            blocks = result.fetchall()
            
            if not blocks:
                print("ℹ️ No blocks found")
                return True
            
            print(f"📊 Found {len(blocks)} blocks")
            
            fixed_count = 0
            
            for block in blocks:
                block_index, block_type, block_hash, prev_hash, data = block
                
                # Calculate correct previous hash
                if block_index == 0:
                    # Genesis block should have previous_hash = "0"
                    expected_prev_hash = "0"
                elif block_index == 1:
                    # Block #1 should link to Block #0's hash
                    genesis_block = next((b for b in blocks if b[0] == 0), None)
                    expected_prev_hash = genesis_block[2] if genesis_block else "0"
                else:
                    # All other blocks should link to previous block's hash
                    prev_block = next((b for b in blocks if b[0] == block_index - 1), None)
                    if prev_block:
                        expected_prev_hash = prev_block[2]
                    else:
                        expected_prev_hash = "0"
                
                if prev_hash != expected_prev_hash:
                    # Update previous hash
                    db.session.execute(text("""
                        UPDATE blocks SET previous_hash = :new_hash 
                        WHERE `index` = :block_index
                    """), {"new_hash": expected_prev_hash, "block_index": block_index})
                    
                    fixed_count += 1
                    print(f"🔧 Fixed Block #{block_index} ({block_type}) previous_hash")
                else:
                    print(f"✅ Block #{block_index} ({block_type}) previous_hash already correct")
            
            if fixed_count > 0:
                db.session.commit()
                print(f"✅ Fixed {fixed_count} block previous_hash values")
            else:
                print("✅ All block previous_hash values already correct")
            
            return True
            
        except Exception as e:
            print(f"❌ Error: {e}")
            db.session.rollback()
            return False

def verify_main_blocks_fixes():
    """Verify main blocks fixes"""
    with app.app_context():
        print("\n🔍 Verifying Main Blocks Fixes...")
        
        try:
            result = db.session.execute(text("""
                SELECT `index`, block_type, hash, previous_hash
                FROM blocks 
                ORDER BY `index` DESC LIMIT 10
            """))
            blocks = result.fetchall()
            
            print("📊 Recent Blocks Status:")
            print("-" * 80)
            
            for block in blocks:
                block_index, block_type, block_hash, prev_hash = block
                
                prev_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                hash_display = block_hash[:16] + "..." if block_hash and len(block_hash) > 16 else block_hash
                
                print(f"Block #{block_index} ({block_type})")
                print(f"  Hash: {hash_display}")
                print(f"  Previous: {prev_display}")
                
                # Check if correct
                if block_index == 0:
                    status = "✅" if prev_hash == "0" else "❌"
                else:
                    # Find expected previous hash
                    expected_hash = None
                    for b in blocks:
                        if b[0] == block_index - 1:
                            expected_hash = b[2]
                            break
                    
                    status = "✅" if expected_hash and prev_hash == expected_hash else "❌"
                
                print(f"  Status: {status}")
                print("-" * 40)
                
        except Exception as e:
            print(f"❌ Verification error: {e}")

def main():
    """Execute main blocks fixes"""
    print("🚀 Fix Main Blocks Previous Hashes")
    print("=" * 80)
    
    success = fix_main_blocks_previous_hash()
    
    if success:
        verify_main_blocks_fixes()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 MAIN BLOCKS FIX COMPLETE!")
        print("🔄 All blocks should now have proper sequential linking!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 80)

if __name__ == "__main__":
    main()
