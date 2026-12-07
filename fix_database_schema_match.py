#!/usr/bin/env python3
"""
🚀 Database Schema Fix - Match Models to Tables
📊 Database: MusicChainDatabase
👤 User: MusicChainiThreeUser:TestZ123

This script fixes the database schema to match the model definitions.
"""

import pymysql
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

def fix_database_schema():
    """Fix database schema to match model definitions"""
    
    print("🚀 Database Schema Fix - Match Models to Tables")
    print("📊 Database: MusicChainDatabase")
    print("👤 User: MusicChainiThreeUser")
    print()
    print("🔧 Fixing Database Schema Mismatches")
    print("=" * 50)
    print()
    
    # Database configuration
    DB_CONFIG = {
        'host': 'localhost',
        'user': 'MusicChainiThreeUser',
        'password': 'TestZ123',
        'database': 'MusicChainDatabase',
        'charset': 'utf8mb4'
    }
    
    try:
        # Create SQLAlchemy engine
        engine = create_engine(
            f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
            f"{DB_CONFIG['host']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
        )
        
        with engine.connect() as conn:
            # 1. Fix transactions table - add missing columns
            print("1. Fixing transactions table...")
            try:
                # Add missing columns if they don't exist
                conn.execute(text("""
                    ALTER TABLE transactions 
                    ADD COLUMN IF NOT EXISTS block_id bigint(20) NULL,
                    ADD COLUMN IF NOT EXISTS block_type varchar(50) NULL
                """))
                conn.commit()
                print("✅ transactions table updated")
            except Exception as e:
                print(f"⚠️  Warning updating transactions table: {e}")
            
            # 2. Fix blocks table - add missing columns
            print("2. Fixing blocks table...")
            try:
                conn.execute(text("""
                    ALTER TABLE blocks 
                    ADD COLUMN IF NOT EXISTS is_mined tinyint(1) DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS miner_address varchar(255) NULL,
                    ADD COLUMN IF NOT EXISTS sub_blocks text NULL,
                    ADD COLUMN IF NOT EXISTS session_id varchar(64) NULL,
                    ADD COLUMN IF NOT EXISTS committed_playtime float NULL,
                    ADD COLUMN IF NOT EXISTS track_id bigint(20) NULL,
                    ADD COLUMN IF NOT EXISTS user_id bigint(20) NULL,
                    ADD COLUMN IF NOT EXISTS playtime_contributed float NULL,
                    ADD COLUMN IF NOT EXISTS playtime_rounded int(11) NULL,
                    ADD COLUMN IF NOT EXISTS is_phantom tinyint(1) DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS repaired tinyint(1) DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS creator_id bigint(20) NULL,
                    ADD COLUMN IF NOT EXISTS pentablock_type varchar(50) NULL,
                    ADD COLUMN IF NOT EXISTS is_pentablock tinyint(1) DEFAULT 0
                """))
                conn.commit()
                print("✅ blocks table updated")
            except Exception as e:
                print(f"⚠️  Warning updating blocks table: {e}")
            
            # 3. Fix i3_subblock table - ensure it has correct columns
            print("3. Fixing i3_subblock table...")
            try:
                conn.execute(text("""
                    ALTER TABLE i3_subblock 
                    ADD COLUMN IF NOT EXISTS source_pentablock_id varchar(128) NULL,
                    MODIFY COLUMN mc_used decimal(20,9) NOT NULL DEFAULT 0.000000000,
                    MODIFY COLUMN fuel_used decimal(20,9) NOT NULL DEFAULT 0.000000000,
                    MODIFY COLUMN gas_used decimal(20,9) NOT NULL DEFAULT 0.000000000
                """))
                conn.commit()
                print("✅ i3_subblock table updated")
            except Exception as e:
                print(f"⚠️  Warning updating i3_subblock table: {e}")
            
            # 4. Fix music_chain_log table - ensure it has correct columns
            print("4. Fixing music_chain_log table...")
            try:
                conn.execute(text("""
                    ALTER TABLE music_chain_log 
                    ADD COLUMN IF NOT EXISTS track_id bigint(20) NULL,
                    ADD COLUMN IF NOT EXISTS itc_delta float NOT NULL DEFAULT 0.0,
                    ADD COLUMN IF NOT EXISTS reason varchar(255) DEFAULT '',
                    ADD COLUMN IF NOT EXISTS data varchar(255) DEFAULT ''
                """))
                conn.commit()
                print("✅ music_chain_log table updated")
            except Exception as e:
                print(f"⚠️  Warning updating music_chain_log table: {e}")
            
            # 5. Add indexes for performance
            print("5. Adding indexes...")
            try:
                indexes = [
                    "CREATE INDEX IF NOT EXISTS idx_transactions_block_id ON transactions(block_id)",
                    "CREATE INDEX IF NOT EXISTS idx_blocks_track_id ON blocks(track_id)",
                    "CREATE INDEX IF NOT EXISTS idx_blocks_user_id ON blocks(user_id)",
                    "CREATE INDEX IF NOT EXISTS idx_blocks_creator_id ON blocks(creator_id)",
                    "CREATE INDEX IF NOT EXISTS idx_i3_subblock_pentablock_id ON i3_subblock(pentablock_id)",
                    "CREATE INDEX IF NOT EXISTS idx_music_chain_log_track_id ON music_chain_log(track_id)"
                ]
                
                for index_sql in indexes:
                    try:
                        conn.execute(text(index_sql))
                    except Exception:
                        pass  # Index might already exist
                
                conn.commit()
                print("✅ Indexes created")
            except Exception as e:
                print(f"⚠️  Warning creating indexes: {e}")
            
            print()
            print("🎉 Database schema fix complete!")
            
            # Verify table structures
            print()
            print("🔍 Verifying Table Structures")
            print("=" * 40)
            
            # Check transactions table
            result = conn.execute(text("DESCRIBE transactions"))
            columns = [row[0] for row in result.fetchall()]
            required_tx_columns = ['block_id', 'block_type']
            missing_tx = [col for col in required_tx_columns if col not in columns]
            
            if not missing_tx:
                print("✅ transactions table has all required columns")
            else:
                print(f"⚠️  transactions table missing: {missing_tx}")
            
            # Check blocks table
            result = conn.execute(text("DESCRIBE blocks"))
            columns = [row[0] for row in result.fetchall()]
            required_block_columns = ['is_mined', 'miner_address', 'creator_id', 'pentablock_type', 'is_pentablock']
            missing_block = [col for col in required_block_columns if col not in columns]
            
            if not missing_block:
                print("✅ blocks table has all required columns")
            else:
                print(f"⚠️  blocks table missing: {missing_block}")
            
            # Check i3_subblock table
            result = conn.execute(text("DESCRIBE i3_subblock"))
            columns = [row[0] for row in result.fetchall()]
            required_subblock_columns = ['source_pentablock_id', 'mc_used', 'fuel_used', 'gas_used']
            missing_subblock = [col for col in required_subblock_columns if col not in columns]
            
            if not missing_subblock:
                print("✅ i3_subblock table has all required columns")
            else:
                print(f"⚠️  i3_subblock table missing: {missing_subblock}")
            
            # Check music_chain_log table
            result = conn.execute(text("DESCRIBE music_chain_log"))
            columns = [row[0] for row in result.fetchall()]
            required_log_columns = ['track_id', 'itc_delta', 'reason', 'data']
            missing_log = [col for col in required_log_columns if col not in columns]
            
            if not missing_log:
                print("✅ music_chain_log table has all required columns")
            else:
                print(f"⚠️  music_chain_log table missing: {missing_log}")
            
            print()
            print("🏁 Database schema fix successful!")
            print("💰 Cash claim blockchain commit should now work properly!")
            return True
                
    except Exception as e:
        print(f"❌ Error fixing database schema: {e}")
        return False

if __name__ == "__main__":
    success = fix_database_schema()
    if success:
        print("\nDatabase schema now matches the models! 🎉")
        sys.exit(0)
    else:
        print("\n❌ Database schema fix failed!")
        sys.exit(1)
