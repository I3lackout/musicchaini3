#!/usr/bin/env python3
"""
Blockchain Hash Chain Fix
This script fixes blocks with missing previous hashes to maintain blockchain integrity
"""

import os
import sys
import hashlib
import json

def fix_blockchain_hash_chain():
    """
    Fix blocks with missing previous hashes by reconstructing the proper chain
    """
    
    print("Fixing Blockchain Hash Chain...")
    print("=" * 50)
    
    # Add current directory to path
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    os.environ['FLASK_ENV'] = 'development'
    
    from app import app, db
    from sqlalchemy import text
    from datetime import datetime, timezone, timedelta
    
    with app.app_context():
        try:
            # Get all blocks ordered by ID
            query = text("""
                SELECT id, block_type, previous_hash, timestamp, data, hash
                FROM blocks 
                ORDER BY id ASC
            """)
            
            result = db.session.execute(query)
            all_blocks = result.fetchall()
            
            print(f"Total blocks in database: {len(all_blocks)}")
            
            # Find blocks with missing previous hashes
            blocks_to_fix = []
            previous_hash_map = {}
            
            for block in all_blocks:
                if not block.previous_hash or block.previous_hash == '':
                    blocks_to_fix.append(block)
                else:
                    previous_hash_map[block.id] = block.previous_hash
            
            print(f"Blocks to fix: {len(blocks_to_fix)}")
            
            if len(blocks_to_fix) == 0:
                print("No blocks with missing previous hashes found!")
                return True
            
            # Fix the chain by finding the correct previous hash for each block
            fixed_count = 0
            
            for i, block in enumerate(blocks_to_fix):
                # Find the previous block (the block with the highest ID less than current block)
                previous_block = None
                for pb in all_blocks:
                    if pb.id < block.id:
                        if previous_block is None or pb.id > previous_block.id:
                            previous_block = pb
                
                if previous_block:
                    # Update the current block's previous hash
                    update_query = text("""
                        UPDATE blocks 
                        SET previous_hash = :previous_hash
                        WHERE id = :block_id
                    """)
                    
                    db.session.execute(update_query, {
                        'previous_hash': previous_block.hash,
                        'block_id': block.id
                    })
                    
                    print(f"Fixed Block #{block.id} ({block.block_type}): Previous hash set to Block #{previous_block.id}")
                    fixed_count += 1
                else:
                    print(f"Could not fix Block #{block.id} ({block.block_type}): No previous block found")
            
            # Commit the changes
            db.session.commit()
            
            print(f"\nFixed {fixed_count} blocks with missing previous hashes")
            
            # Verify the fix
            print("\nVerifying blockchain chain integrity...")
            
            # Check for any remaining blocks with missing previous hashes
            verify_query = text("""
                SELECT id, block_type, previous_hash
                FROM blocks 
                WHERE previous_hash IS NULL OR previous_hash = ''
                ORDER BY id ASC
            """)
            
            verify_result = db.session.execute(verify_query)
            remaining_blocks = verify_result.fetchall()
            
            if len(remaining_blocks) == 0:
                print("SUCCESS: All blocks now have proper previous hashes!")
                return True
            else:
                print(f"WARNING: {len(remaining_blocks)} blocks still have missing previous hashes:")
                for block in remaining_blocks:
                    print(f"  Block #{block.id}: {block.block_type}")
                return False
        
        except Exception as e:
            print(f"Error fixing blockchain hash chain: {e}")
            db.session.rollback()
            import traceback
            traceback.print_exc()
            return False

def verify_blockchain_chain():
    """
    Verify the blockchain chain integrity
    """
    
    print("\nVerifying Blockchain Chain Integrity...")
    print("=" * 50)
    
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    os.environ['FLASK_ENV'] = 'development'
    
    from app import app, db
    from sqlalchemy import text
    
    with app.app_context():
        try:
            # Get recent blocks to verify chain
            query = text("""
                SELECT id, block_type, previous_hash, hash, timestamp
                FROM blocks 
                ORDER BY id DESC
                LIMIT 10
            """)
            
            result = db.session.execute(query)
            blocks = result.fetchall()
            
            print("Recent blockchain chain (showing last 10 blocks):")
            
            for i, block in enumerate(blocks):
                print(f"Block #{block.id}: {block.block_type}")
                print(f"  Hash: {block.hash}")
                print(f"  Previous: {block.previous_hash if block.previous_hash else 'None'}")
                print(f"  Timestamp: {block.timestamp}")
                
                # Check if previous hash matches the actual previous block
                if i < len(blocks) - 1:  # Not the oldest block in our result
                    next_block = blocks[i + 1]
                    if block.previous_hash == next_block.hash:
                        print(f"  Chain: OK (matches Block #{next_block.id})")
                    else:
                        print(f"  Chain: BROKEN (expected {next_block.hash})")
                else:
                    print(f"  Chain: Oldest block in result")
                
                print()
            
            return True
        
        except Exception as e:
            print(f"Error verifying blockchain chain: {e}")
            return False

def main():
    """Main function"""
    
    print("Blockchain Hash Chain Fix Tool")
    print("=" * 60)
    
    # Fix the blockchain chain
    if fix_blockchain_hash_chain():
        print("Blockchain chain fix completed successfully!")
        
        # Verify the chain
        if verify_blockchain_chain():
            print("Blockchain chain verification completed!")
        else:
            print("Blockchain chain verification failed!")
    else:
        print("Blockchain chain fix failed!")

if __name__ == "__main__":
    main()
