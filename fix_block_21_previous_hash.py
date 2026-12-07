#!/usr/bin/env python3
"""
Fix script to update previous_hash for block #21
Block #21 should have previous_hash = hash of block #20
"""
import pymysql
import sys
from datetime import datetime

# Database configuration (from app config)
DB_CONFIG = {
    'host': 'localhost',
    'user': 'MusicChainiThreeUser',
    'password': 'TestZ123',
    'database': 'MusicChainDatabase'
}

def fix_block_21_previous_hash():
    """Update previous_hash for block #21 to point to block #20's hash"""
    try:
        connection = pymysql.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        # Block #21 hash
        block_21_hash = "ab082d34e873d273e7283e9f4a6baa716ee325973203f9e1da43f21e1742ac79"
        # Block #20 hash (should be previous_hash of block #21)
        block_20_hash = "9947b8f65d1a283bea02ce1d7ff9b5df27d727f17d3451f8c5cf3a8d1226f0f7"
        
        # Find the table and column name for block #21
        # Try different block tables
        tables_to_check = ['blocks', 'trackblock', 'track_block', 'i3_block']
        
        for table in tables_to_check:
            # Check if table exists
            check_table_sql = f"""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            """
            cursor.execute(check_table_sql, (DB_CONFIG['database'], table))
            table_exists = cursor.fetchone()[0]
            
            if table_exists > 0:
                # Check if block exists in this table
                check_block_sql = f"""
                SELECT COUNT(*) FROM {table} WHERE hash = %s
                """
                cursor.execute(check_block_sql, (block_21_hash,))
                block_exists = cursor.fetchone()[0]
                
                if block_exists > 0:
                    print(f"✅ Found block #21 in table: {table}")
                    
                    # Update previous_hash
                    update_sql = f"""
                    UPDATE {table} 
                    SET previous_hash = %s 
                    WHERE hash = %s
                    """
                    cursor.execute(update_sql, (block_20_hash, block_21_hash))
                    connection.commit()
                    
                    print(f"✅ Updated previous_hash for block #21 to: {block_20_hash}")
                    
                    # Verify the update
                    verify_sql = f"""
                    SELECT previous_hash FROM {table} WHERE hash = %s
                    """
                    cursor.execute(verify_sql, (block_21_hash,))
                    result = cursor.fetchone()
                    if result and result[0] == block_20_hash:
                        print("✅ Verification successful: previous_hash updated correctly")
                        return True
                    else:
                        print(f"❌ Verification failed: previous_hash is {result[0] if result else 'NULL'}")
                        return False
        
        print("❌ Block #21 not found in any known block tables")
        return False
        
    except Exception as e:
        print(f"❌ Error updating previous_hash: {e}")
        if 'connection' in locals():
            connection.rollback()
        return False
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'connection' in locals():
            connection.close()

if __name__ == "__main__":
    print("=" * 60)
    print("Fix: Update previous_hash for block #21")
    print("=" * 60)
    
    success = fix_block_21_previous_hash()
    
    if success:
        print("\n✅ Fix completed successfully")
        sys.exit(0)
    else:
        print("\n❌ Fix failed")
        sys.exit(1)
