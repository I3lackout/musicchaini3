#!/usr/bin/env python3
"""
🗑️ Server-Side MusicChain Block Deletion Tool
Run this script on the server to delete specific blocks from the database
"""

import sys
import os
import sqlite3
from datetime import datetime

def delete_blocks_from_server_db(db_path=None):
    """
    Delete specific blocks from the server database
    """
    
    # Use default database path if not provided
    if db_path is None:
        db_path = os.environ.get('DATABASE_PATH', 'musicchain.db')
    
    if not os.path.exists(db_path):
        print(f"❌ Database not found: {db_path}")
        print("Please set DATABASE_PATH environment variable or provide db_path parameter")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("🗑️ Server-Side MusicChain Block Deletion")
        print("=" * 50)
        print(f"📂 Database: {db_path}")
        print(f"⏰ Time: {datetime.now().isoformat()}")
        
        # Get all tables to understand the schema
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
        tables = [row[0] for row in cursor.fetchall()]
        
        # Find blockchain-related tables
        blockchain_tables = []
        for table in tables:
            if any(keyword in table.lower() for keyword in ['block', 'action', 'i3', 'itc', 'track']):
                blockchain_tables.append(table)
        
        print(f"\n📊 Found {len(blockchain_tables)} blockchain tables:")
        for table in blockchain_tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            print(f"   - {table}: {count} rows")
        
        # Blocks to delete from user request
        blocks_to_delete = [
            # Action Blocks
            ("268f8ca60a0a0f6a4465f3a3f664cb3d1c046a665ece1b68e6fa9cc12db6f118", "action-block", 3),
            ("91734ce3afbd5f1dddc64c707464b6be0d9d98eac73ea41f762ae273bb24b033", "action-block", 5),
            ("ff3b8e3f4ccd1d8e60e03f9f76e89acec0d238f16ce4fc1a4ab8978d11361eee", "action-block", 6),
            ("5e6dc6dae3164aa64de62e4dfdfe621a531871e8b369d51d1692e57d1e058d04", "action-block", 8),
            ("7b73dea7b757af9af7ea85aba4b44ad1e3a4a41c454dc9e888d950dd9e0aefcc", "action-block", 9),
            ("e6a91d4ca629b7d4b7648ce3e0a7acfef0ff2b0639076907a70ad9087eb3157f", "action-block", 12),
            
            # Upload Blocks (stored as ActionBlocks with UPLOAD_TRACK action)
            ("201583e46f88267de173e06f0e9dc7462e0a75abbf1ea7e53ee034d8fd42fb03", "upload-block", 4),
            ("f7c9c1ecc8f94ec8fd734920ac4c80dcc402a038d67871b1f7f48da28c3a9c1c", "upload-block", 7),
            ("61026a52bc91b12595e01d3b45b7a1c71d036682467923b31a8395b7e33003c6", "upload-block", 13),
            ("14651535fcb403f005342dbab5400b046f5569372ee9776f675ca02f18c86b0b", "upload-block", 14),
            ("39baab2d280b10316d41dc2612d255cdd01dac2dbd0fae4ed66c48a8daa7fda3", "upload-block", 16),
            ("1fa1debddcab5e9e900e1cdecd282e3f84495ef8cda7ce992785ec87bf2caac0", "upload-block", 17),
            ("3f67effe2163cfa9b538a447e1995790662399c96bee1b8ed563a0a053995fc4", "upload-block", 18),
            
            # ITC Subblocks
            ("itc-subblock_1", "itc-subblock", None),
            ("itc-subblock_2", "itc-subblock", None),
            ("itc-subblock_3", "itc-subblock", None),
            
            # Listenings Blocks
            ("block_584", "listenings", None),
            ("4537e1c53446dfb7ada0f4e4e76580ea924130c5532831d755d36f20cd7d24cf", "listenings", None),
            ("ebe6a5f2396a6828fb7af00fc14595ecd4c1f1f586da412f6db1989c24812a43", "listenings", None),
            ("a63630d30c31a50f76a9009dd902748a1614bc77df471ef43728986e6c41161b", "listenings", None),
            ("27584d5e089f47024a425eacaea13f480ff0b1ba3c6814f33af5f3ca21867ea7", "listenings", None),
        ]
        
        print(f"\n🎋 Preparing to delete {len(blocks_to_delete)} blocks...")
        
        deleted_count = 0
        error_count = 0
        
        for block_hash, block_type, block_number in blocks_to_delete:
            try:
                found_and_deleted = False
                
                # Try different table names and column combinations
                for table in blockchain_tables:
                    try:
                        # Get table structure
                        cursor.execute(f"PRAGMA table_info({table})")
                        columns = [col[1] for col in cursor.fetchall()]
                        
                        # Find hash/id columns
                        hash_columns = [col for col in columns if 'hash' in col.lower()]
                        id_columns = [col for col in columns if col == 'id']
                        
                        # Try to find and delete the block
                        for col in hash_columns + id_columns:
                            cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} = ?", (block_hash,))
                            if cursor.fetchone()[0] > 0:
                                print(f"🔍 Found {block_type} in {table}.{col}")
                                
                                # Get details before deletion
                                cursor.execute(f"SELECT * FROM {table} WHERE {col} = ?", (block_hash,))
                                rows = cursor.fetchall()
                                print(f"   📋 Found {len(rows)} row(s) to delete")
                                
                                # Delete the block
                                cursor.execute(f"DELETE FROM {table} WHERE {col} = ?", (block_hash,))
                                deleted = cursor.rowcount
                                deleted_count += deleted
                                found_and_deleted = True
                                
                                print(f"   ✅ Deleted {deleted} row(s) from {table}")
                                break
                        
                        if found_and_deleted:
                            break
                            
                    except Exception as e:
                        continue  # Try next table
                
                if not found_and_deleted:
                    print(f"⚠️ {block_type} not found: {block_hash[:20]}...")
                
            except Exception as e:
                print(f"❌ Error deleting {block_type} {block_hash[:20]}...: {e}")
                error_count += 1
        
        # Commit all deletions
        if deleted_count > 0:
            conn.commit()
            print(f"\n✅ Successfully deleted {deleted_count} blocks")
        else:
            print(f"\n⚠️ No blocks were deleted")
        
        if error_count > 0:
            print(f"⚠️ {error_count} blocks had errors during deletion")
        
        # Verify genesis blocks are still present
        print(f"\n🔍 Verifying genesis blocks...")
        genesis_count = 0
        
        for table in blockchain_tables:
            try:
                # Look for genesis blocks
                cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE (block_type LIKE '%genesis%' OR type LIKE '%genesis%' OR is_genesis = 1)")
                count = cursor.fetchone()[0]
                if count > 0:
                    genesis_count += count
                    print(f"   📊 Found {count} genesis blocks in {table}")
                    
                    # Show genesis block details
                    cursor.execute(f"SELECT * FROM {table} WHERE (block_type LIKE '%genesis%' OR type LIKE '%genesis%' OR is_genesis = 1) LIMIT 3")
                    rows = cursor.fetchall()
                    for row in rows:
                        print(f"      Genesis: {row[:3]}...")
            except:
                continue
        
        print(f"\n🎯 Total genesis blocks found: {genesis_count}")
        if genesis_count >= 3:
            print("✅ All 3+ genesis blocks are preserved")
        else:
            print(f"⚠️ Expected 3 genesis blocks, found {genesis_count}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return False

if __name__ == "__main__":
    print("🎵 Server-Side MusicChain Block Deletion Tool")
    print("=" * 50)
    print("⚠️  This script will permanently delete blocks from the database!")
    print("⚠️  Make sure you have a backup before running!")
    print()
    
    # Check for database path from command line or environment
    db_path = None
    if len(sys.argv) > 1:
        db_path = sys.argv[1]
    
    # Confirm before proceeding
    response = input("Do you want to continue? (yes/no): ")
    if response.lower() != 'yes':
        print("❌ Operation cancelled")
        sys.exit(0)
    
    success = delete_blocks_from_server_db(db_path)
    
    if success:
        print("\n🎉 Block deletion completed successfully!")
        print("🔄 Restart the application to see changes in I3lockchain view")
    else:
        print("\n❌ Block deletion failed!")
        sys.exit(1)
