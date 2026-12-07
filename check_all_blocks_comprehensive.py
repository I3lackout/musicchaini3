#!/usr/bin/env python3
"""
Comprehensive Block Check
Checks ALL blocks in the database including any that might be missed
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from blockchain_models import BlockModel
from sqlalchemy import text

def check_all_blocks_comprehensive():
    """Check all blocks using direct SQL to ensure we see everything"""
    with app.app_context():
        print("🔍 Comprehensive Block Check")
        print("=" * 80)
        
        # Method 1: Direct SQL query
        try:
            result = db.session.execute(text("SELECT COUNT(*) FROM blocks"))
            total_count = result.scalar()
            print(f"📊 Total blocks in database (SQL): {total_count}")
        except Exception as e:
            print(f"❌ SQL query failed: {e}")
            return
        
        # Method 2: SQLAlchemy query
        blocks = BlockModel.query.order_by(BlockModel.index.asc()).all()
        print(f"📊 Blocks found via SQLAlchemy: {len(blocks)}")
        
        if total_count != len(blocks):
            print(f"⚠️ MISMATCH: SQL shows {total_count}, SQLAlchemy shows {len(blocks)}")
        
        print("\n🎯 ALL BLOCKS DETAIL:")
        print("=" * 80)
        
        # Get all blocks via direct SQL to be sure
        try:
            result = db.session.execute(text("""
                SELECT `index`, hash, previous_hash, block_type, timestamp 
                FROM blocks 
                ORDER BY `index` ASC
            """))
            
            sql_blocks = result.fetchall()
            
            for row in sql_blocks:
                idx, hash_val, prev_hash, block_type, timestamp = row
                
                hash_display = hash_val[:16] + "..." if hash_val and len(hash_val) > 16 else hash_val
                prev_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                
                print(f"Block #{idx} ({block_type})")
                print(f"  Hash: {hash_display}")
                print(f"  Previous Hash: {prev_display}")
                print(f"  Timestamp: {timestamp}")
                
                # Check correctness
                if idx == 0:
                    status = "✅" if prev_hash == "0" else "❌ (should be '0')"
                else:
                    # Find previous block's hash
                    prev_block_hash = None
                    for prev_row in sql_blocks:
                        if prev_row[0] == idx - 1:
                            prev_block_hash = prev_row[1]
                            break
                    
                    if prev_block_hash and prev_hash == prev_block_hash:
                        status = "✅"
                    else:
                        status = "❌ (WRONG!)"
                        if prev_block_hash:
                            expected_display = prev_block_hash[:16] + "..." if len(prev_block_hash) > 16 else prev_block_hash
                            print(f"     Expected: {expected_display}")
                
                print(f"  Status: {status}")
                print("-" * 80)
        
        except Exception as e:
            print(f"❌ Direct SQL failed: {e}")
            return
        
        # Show the 2 newest blocks specifically
        print(f"\n🎯 2 NEWEST BLOCKS:")
        print("=" * 80)
        
        if len(sql_blocks) >= 2:
            newest_blocks = sql_blocks[-2:]
            for row in newest_blocks:
                idx, hash_val, prev_hash, block_type, timestamp = row
                
                hash_display = hash_val[:16] + "..." if hash_val and len(hash_val) > 16 else hash_val
                prev_display = prev_hash[:16] + "..." if prev_hash and len(prev_hash) > 16 else prev_hash
                
                print(f"Block #{idx} ({block_type})")
                print(f"  Hash: {hash_display}")
                print(f"  Previous Hash: {prev_display}")
                
                # Check correctness
                if idx == 0:
                    status = "✅" if prev_hash == "0" else "❌"
                else:
                    prev_block_hash = None
                    for prev_row in sql_blocks:
                        if prev_row[0] == idx - 1:
                            prev_block_hash = prev_row[1]
                            break
                    
                    if prev_block_hash and prev_hash == prev_block_hash:
                        status = "✅"
                    else:
                        status = "❌"
                
                print(f"  Status: {status}")
                print("-" * 40)
        else:
            print("❌ Not enough blocks to show 2 newest")

if __name__ == "__main__":
    check_all_blocks_comprehensive()
