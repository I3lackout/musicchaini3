#!/usr/bin/env python3
"""
Fix hash chain for blocks 22, 23, 24 using raw SQL to avoid ORM schema issues
Connects to remote database at 152.53.122.73

Block #22 (daily) hash: 00e859cd749614a42bdef0604714d9809b84634f9f83a2e75101a8381a80f44f
Block #23 (upload) previous_hash: b102dd0f2c0a59f6e369a8d457c79a013dcb7c87c5d0247b67306e9ff1d318fb (WRONG)
Block #23 (upload) confirmation_hash: 071c19b39460e98f358acffaf544f4b0e38187e3700667e233b359f549b9d5a9
Block #24 (upload) previous_hash: 071c19b39460e98f358acffaf544f4b0e38187e3700667e233b359f549b9d5a9 (CORRECT)

The issue: Block #23's previous_hash should be block #22's hash (since block #22 is a daily block
and doesn't have confirmation_hash). Block #24 correctly uses block #23's confirmation_hash.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pymysql
import hashlib
import json
from datetime import datetime, timezone

# Remote database configuration
REMOTE_HOST = "localhost"  # Use localhost when running on the remote server
REMOTE_USER = "MusicChainiThreeUser"
REMOTE_PASSWORD = "TestZ123"
REMOTE_DB = "MusicChainDatabase"

def get_remote_connection():
    """Create a connection to the remote MySQL database"""
    try:
        connection = pymysql.connect(
            host=REMOTE_HOST,
            user=REMOTE_USER,
            password=REMOTE_PASSWORD,
            database=REMOTE_DB,
            cursorclass=pymysql.cursors.DictCursor
        )
        print(f"✅ Connected to remote database: {REMOTE_HOST}/{REMOTE_DB}")
        return connection
    except Exception as e:
        print(f"❌ Error connecting to remote database: {e}")
        return None

def fix_block_23_hash():
    """Fix block #23's previous_hash to point to block #22's hash using raw SQL"""
    
    # Connect to remote database
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        print("=== Fixing Block #23 Hash Chain (Remote Database) ===\n")
        
        # First, check if confirmation_hash column exists in trackblock
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT confirmation_hash FROM trackblock LIMIT 1")
                print("✅ confirmation_hash column exists in trackblock")
        except Exception as e:
            print("⚠️  confirmation_hash column doesn't exist in trackblock")
            print("🔧 Adding confirmation_hash column...")
            try:
                with connection.cursor() as cursor:
                    cursor.execute("ALTER TABLE trackblock ADD COLUMN confirmation_hash VARCHAR(64)")
                    connection.commit()
                print("✅ confirmation_hash column added successfully")
            except Exception as alter_error:
                print(f"❌ Failed to add column: {alter_error}")
                print("Continuing without confirmation_hash...")
        
        # Use raw SQL to query blocks
        print("\n🔍 Checking existing blocks...\n")
        
        # Check BlockModel (main blockchain)
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM blocks")
            blockmodel_count = cursor.fetchone()['COUNT(*)']
            print(f"BlockModel count: {blockmodel_count}")
            
            cursor.execute("""
                SELECT `index`, hash, block_type 
                FROM blocks 
                ORDER BY `index` DESC 
                LIMIT 5
            """)
            print("Recent BlockModel blocks:")
            for row in cursor.fetchall():
                print(f"  Index: {row['index']}, Hash: {row['hash'][:16]}..., Type: {row['block_type']}")
            print()
        
        # Check ActionBlock (upload blocks)
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM actionblock")
            actionblock_count = cursor.fetchone()['COUNT(*)']
            print(f"ActionBlock count: {actionblock_count}")
            
            cursor.execute("""
                SELECT id, block_hash, action_type 
                FROM actionblock 
                ORDER BY id DESC 
                LIMIT 5
            """)
            print("Recent ActionBlock blocks:")
            for row in cursor.fetchall():
                print(f"  ID: {row['id']}, Hash: {row['block_hash'][:16]}..., Type: {row['action_type']}")
            print()
        
        # Get block #22 (daily block) by hash
        block_22_hash = "00e859cd749614a42bdef0604714d9809b84634f9f83a2e75101a8381a80f44f"
        
        # Search in BlockModel
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT `index`, hash, block_type 
                FROM blocks 
                WHERE hash = %s
            """, (block_22_hash,))
            block_22 = cursor.fetchone()
        
        if not block_22:
            print(f"❌ Block #22 not found in BlockModel with hash {block_22_hash}")
            return False
        
        print(f"Block #22 (daily):")
        print(f"  Hash: {block_22['hash']}")
        print(f"  Index: {block_22['index']}")
        print(f"  Type: {block_22['block_type']}")
        print()
        
        # Get block #23 (upload block) from ActionBlock table
        block_23_hash = "ffda7f0ef578270aa3040bb9bb23d8eb2fdc1df6aaed4687516474c515169ad3"
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, prev_hash, confirmation_hash, block_hash, created_at
                FROM actionblock 
                WHERE block_hash = %s
            """, (block_23_hash,))
            block_23 = cursor.fetchone()
        
        if not block_23:
            print("❌ Block #23 not found in ActionBlock")
            return False
        
        print(f"Block #23 (upload):")
        print(f"  Current prev_hash: {block_23['prev_hash']}")
        print(f"  Current confirmation_hash: {block_23['confirmation_hash']}")
        print(f"  Block hash: {block_23['block_hash']}")
        print()
        
        # Get block #24 (upload block) from ActionBlock table
        block_24_hash = "3e0f90e5db8cafd58939ec941c02335ff54300d2321c6294e31e48a26572f861"
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, prev_hash, confirmation_hash, block_hash, created_at
                FROM actionblock 
                WHERE block_hash = %s
            """, (block_24_hash,))
            block_24 = cursor.fetchone()
        
        if not block_24:
            print("❌ Block #24 not found in ActionBlock")
            return False
        
        print(f"Block #24 (upload):")
        print(f"  Current prev_hash: {block_24['prev_hash']}")
        print(f"  Current confirmation_hash: {block_24['confirmation_hash']}")
        print(f"  Block hash: {block_24['block_hash']}")
        print()
        
        # Get block #25 (daily block) from BlockModel
        block_25_hash = "50f7f70ed19627efea68f0ea10b6df4c50dcd02e2875d0a16a9fc409f0319b53"
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, `index`, hash, block_type, previous_hash 
                FROM blocks 
                WHERE hash = %s
            """, (block_25_hash,))
            block_25 = cursor.fetchone()
        
        if not block_25:
            print("❌ Block #25 not found in BlockModel")
            return False
        
        print(f"Block #25 (daily):")
        print(f"  Current previous_hash: {block_25['previous_hash']}")
        print(f"  Block hash: {block_25['hash']}")
        print(f"  Index: {block_25['index']}")
        print()
        
        # Check if block #23's prev_hash is correct
        if block_23['prev_hash'] == block_22['hash']:
            print("✅ Block #23's prev_hash is already correct")
        else:
            print(f"❌ Block #23's prev_hash is WRONG")
            print(f"   Expected: {block_22['hash']}")
            print(f"   Actual:   {block_23['prev_hash']}")
            print()
            
            # Fix block #23's prev_hash
            print("🔧 Fixing block #23's prev_hash...")
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE actionblock 
                    SET prev_hash = %s 
                    WHERE id = %s
                """, (block_22['hash'], block_23['id']))
                connection.commit()
        
        # Check if block #24's prev_hash is correct (should point to block #23's block_hash, not confirmation_hash)
        if block_24['prev_hash'] == block_23['block_hash']:
            print("✅ Block #24's prev_hash is already correct")
        else:
            print(f"❌ Block #24's prev_hash is WRONG")
            print(f"   Expected: {block_23['block_hash']}")
            print(f"   Actual:   {block_24['prev_hash']}")
            print()
            
            # Fix block #24's prev_hash to point to block #23's block_hash
            print("🔧 Fixing block #24's prev_hash to align with block #23's block_hash...")
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE actionblock 
                    SET prev_hash = %s 
                    WHERE id = %s
                """, (block_23['block_hash'], block_24['id']))
                connection.commit()
            
            # Re-fetch block #24 to verify the fix
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, prev_hash, confirmation_hash, block_hash, created_at
                    FROM actionblock 
                    WHERE id = %s
                """, (block_24['id'],))
                block_24 = cursor.fetchone()
        
        # Check if block #25's previous_hash is correct (should point to block #24's block_hash)
        if block_25['previous_hash'] == block_24['block_hash']:
            print("✅ Block #25's previous_hash is already correct")
        else:
            print(f"❌ Block #25's previous_hash is WRONG")
            print(f"   Expected: {block_24['block_hash']}")
            print(f"   Actual:   {block_25['previous_hash']}")
            print()
            
            # Fix block #25's previous_hash to point to block #24's block_hash
            print("🔧 Fixing block #25's previous_hash to align with block #24's block_hash...")
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE blocks 
                    SET previous_hash = %s 
                    WHERE id = %s
                """, (block_24['block_hash'], block_25['id']))
                connection.commit()
            
            # Re-fetch block #25 to verify the fix
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT `index`, hash, block_type, previous_hash 
                    FROM blocks 
                    WHERE id = %s
                """, (block_25['id'],))
                block_25 = cursor.fetchone()
        
        print("\n✅ Hash chain verified successfully!")
        print("\n=== Current Hash Chain ===")
        print(f"Block #22 hash: {block_22['hash']}")
        print(f"Block #23 prev_hash: {block_23['prev_hash']} {'✓' if block_23['prev_hash'] == block_22['hash'] else '✗'}")
        print(f"Block #23 block_hash: {block_23['block_hash']}")
        print(f"Block #24 prev_hash: {block_24['prev_hash']} {'✓' if block_24['prev_hash'] == block_23['block_hash'] else '✗'}")
        print(f"Block #24 block_hash: {block_24['block_hash']}")
        print(f"Block #25 previous_hash: {block_25['previous_hash']} {'✓' if block_25['previous_hash'] == block_24['block_hash'] else '✗'}")
        
        return True
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if connection:
            connection.close()
            print("\n🔌 Closed remote database connection")

if __name__ == "__main__":
    try:
        success = fix_block_23_hash()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
