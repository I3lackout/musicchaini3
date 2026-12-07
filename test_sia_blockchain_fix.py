#!/usr/bin/env python3
"""
Test SIA Blockchain Fix
This script tests that new SIA and watchtime blocks have proper previous hashes
"""

import os
import sys
import json
from datetime import datetime, timezone, timedelta

def test_sia_blockchain_fix():
    """
    Test that new SIA and watchtime blocks have proper previous hashes
    """
    
    print("Testing SIA Blockchain Fix...")
    print("=" * 50)
    
    # Add current directory to path
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    os.environ['FLASK_ENV'] = 'development'
    
    from app import app, db
    from sqlalchemy import text
    
    with app.app_context():
        try:
            # Check current blockchain state
            print("Current blockchain state:")
            
            # Get recent blocks to check their previous hashes
            query = text("""
                SELECT id, `index`, block_type, previous_hash, hash, timestamp
                FROM blocks 
                ORDER BY `index` DESC
                LIMIT 10
            """)
            
            result = db.session.execute(query)
            recent_blocks = result.fetchall()
            
            print(f"Recent blocks (showing last {len(recent_blocks)}):")
            for block in recent_blocks:
                print(f"  Block #{block.index}: {block.block_type}")
                print(f"    Hash: {block.hash}")
                print(f"    Previous: {block.previous_hash if block.previous_hash else 'EMPTY'}")
                print(f"    Timestamp: {block.timestamp}")
                
                # Check if previous hash is empty (this is what we're fixing)
                if not block.previous_hash:
                    print(f"    WARNING: Previous hash is EMPTY!")
                else:
                    print(f"    OK: Previous hash is set")
                print()
            
            # Check for blocks with missing previous hashes
            missing_hash_query = text("""
                SELECT COUNT(*) as count
                FROM blocks 
                WHERE previous_hash IS NULL OR previous_hash = ''
            """)
            
            missing_result = db.session.execute(missing_hash_query)
            missing_count = missing_result.scalar()
            
            print(f"Blocks with missing previous hashes: {missing_count}")
            
            if missing_count == 0:
                print("SUCCESS: All blocks have proper previous hashes!")
                return True
            else:
                print(f"WARNING: {missing_count} blocks still have missing previous hashes")
                
                # Show which blocks still have missing hashes
                show_missing_query = text("""
                    SELECT id, `index`, block_type, timestamp
                    FROM blocks 
                    WHERE previous_hash IS NULL OR previous_hash = ''
                    ORDER BY `index` DESC
                    LIMIT 5
                """)
                
                missing_blocks = db.session.execute(show_missing_query).fetchall()
                print("Blocks with missing previous hashes:")
                for block in missing_blocks:
                    print(f"  Block #{block.index}: {block.block_type} at {block.timestamp}")
                
                return False
        
        except Exception as e:
            print(f"Error testing SIA blockchain fix: {e}")
            import traceback
            traceback.print_exc()
            return False

def test_blockchain_chain_integrity():
    """
    Test the integrity of the blockchain chain
    """
    
    print("\nTesting Blockchain Chain Integrity...")
    print("=" * 50)
    
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    os.environ['FLASK_ENV'] = 'development'
    
    from app import app, db
    from sqlalchemy import text
    
    with app.app_context():
        try:
            # Get blocks ordered by index to check chain integrity
            query = text("""
                SELECT id, `index`, block_type, previous_hash, hash, timestamp
                FROM blocks 
                ORDER BY `index` ASC
                LIMIT 20
            """)
            
            result = db.session.execute(query)
            blocks = result.fetchall()
            
            print("Blockchain chain integrity check (first 20 blocks):")
            broken_chains = 0
            
            for i, block in enumerate(blocks):
                print(f"Block #{block.index}: {block.block_type}")
                print(f"  Hash: {block.hash}")
                print(f"  Previous: {block.previous_hash if block.previous_hash else 'None'}")
                
                if i > 0:  # Not the first block
                    prev_block = blocks[i-1]
                    if block.previous_hash == prev_block.hash:
                        print(f"  Chain: OK (matches Block #{prev_block.index})")
                    else:
                        print(f"  Chain: BROKEN (expected {prev_block.hash})")
                        broken_chains += 1
                else:
                    print(f"  Chain: First block in result")
                
                print()
            
            if broken_chains == 0:
                print("SUCCESS: Blockchain chain integrity is maintained!")
                return True
            else:
                print(f"WARNING: Found {broken_chains} broken chain links")
                return False
        
        except Exception as e:
            print(f"Error testing blockchain chain integrity: {e}")
            return False

def main():
    """Main function"""
    
    print("SIA Blockchain Fix Test")
    print("=" * 60)
    
    # Test the fix
    if test_sia_blockchain_fix():
        print("SIA blockchain fix test passed!")
        
        # Test chain integrity
        if test_blockchain_chain_integrity():
            print("Blockchain chain integrity test passed!")
        else:
            print("Blockchain chain integrity test failed!")
    else:
        print("SIA blockchain fix test failed!")
    
    print("\nNext steps:")
    print("1. Create new SIA interactions in live sessions")
    print("2. Create new watchtime blocks")
    print("3. Verify new blocks have proper previous hashes")
    print("4. Monitor blockchain chain integrity")

if __name__ == "__main__":
    main()
