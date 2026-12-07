#!/usr/bin/env python3
"""
Remote Server Hash Fix Script
Fixes previous hashes on the remote server (152.53.122.73)
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from blockchain_models import BlockModel
from sqlalchemy import text

def fix_remote_server_hashes():
    """Fix previous hashes on remote server"""
    with app.app_context():
        print("🔧 Fixing Remote Server Previous Hashes")
        print("=" * 80)
        
        # Get all blocks
        try:
            result = db.session.execute(text("SELECT `index`, hash, previous_hash, block_type FROM blocks ORDER BY `index` ASC"))
            blocks = result.fetchall()
            
            print(f"📊 Found {len(blocks)} blocks on remote server")
            print("\n🔍 Current Status:")
            print("-" * 80)
            
            # Show current status
            for row in blocks:
                idx, hash_val, prev_hash, block_type = row
                hash_display = hash_val[:16] + "..." if hash_val and len(hash_val) > 16 else hash_val
                prev_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                
                print(f"Block #{idx} ({block_type})")
                print(f"  Hash: {hash_display}")
                print(f"  Previous: {prev_display}")
                
                # Check if correct
                if idx == 0:
                    status = "✅" if prev_hash == "0" else "❌"
                else:
                    # Find expected previous hash
                    expected_hash = None
                    for prev_row in blocks:
                        if prev_row[0] == idx - 1:
                            expected_hash = prev_row[1]
                            break
                    
                    status = "✅" if expected_hash and prev_hash == expected_hash else "❌"
                
                print(f"  Status: {status}")
                print("-" * 40)
            
            # Fix the incorrect ones
            print("\n🔧 Fixing Incorrect Previous Hashes:")
            print("-" * 80)
            
            fixed_count = 0
            for row in blocks:
                idx, hash_val, prev_hash, block_type = row
                
                if idx == 0:
                    # Genesis block
                    if prev_hash != "0":
                        db.session.execute(text("UPDATE blocks SET previous_hash = '0' WHERE `index` = 0"))
                        fixed_count += 1
                        print(f"🔧 Fixed Block #{idx}: Set previous_hash to '0'")
                else:
                    # Find expected previous hash
                    expected_hash = None
                    for prev_row in blocks:
                        if prev_row[0] == idx - 1:
                            expected_hash = prev_row[1]
                            break
                    
                    if expected_hash and prev_hash != expected_hash:
                        db.session.execute(text("UPDATE blocks SET previous_hash = :prev_hash WHERE `index` = :idx"), 
                                        {"prev_hash": expected_hash, "idx": idx})
                        fixed_count += 1
                        
                        old_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                        new_display = expected_hash[:16] + "..." if expected_hash and len(expected_hash) > 16 else expected_hash
                        print(f"🔧 Fixed Block #{idx}: {old_display} → {new_display}")
            
            if fixed_count > 0:
                db.session.commit()
                print(f"\n✅ Fixed {fixed_count} previous hash values")
            else:
                print("\n✅ All previous hashes already correct")
            
            # Verify the fixes
            print("\n🔍 Verification:")
            print("-" * 80)
            
            result = db.session.execute(text("SELECT `index`, hash, previous_hash, block_type FROM blocks ORDER BY `index` DESC LIMIT 3"))
            newest_blocks = result.fetchall()
            
            print("🎯 3 Newest Blocks (after fix):")
            for row in newest_blocks:
                idx, hash_val, prev_hash, block_type = row
                hash_display = hash_val[:16] + "..." if hash_val and len(hash_val) > 16 else hash_val
                prev_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                
                print(f"Block #{idx} ({block_type})")
                print(f"  Hash: {hash_display}")
                print(f"  Previous: {prev_display}")
                print("-" * 40)
            
        except Exception as e:
            print(f"❌ Error: {e}")
            db.session.rollback()
            return False
        
        return True

if __name__ == "__main__":
    success = fix_remote_server_hashes()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 REMOTE SERVER PREVIOUS HASHES FIXED!")
        print("🔄 Your blockchain display should now show correct links!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 80)
