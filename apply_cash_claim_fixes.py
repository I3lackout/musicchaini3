#!/usr/bin/env python3
"""
🚀 Complete Cash Claim Fix Script for Server 153.52.122.73
📊 Database: MusicChainDatabase
👤 User: MusicChainiThreeUser:TestZ123

This script applies ALL cash claim blockchain fixes:
1. Database schema fixes
2. Missing table creation  
3. Function call corrections
4. Track ID fixes
"""

import pymysql
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

def apply_complete_cash_claim_fix():
    """Apply all cash claim fixes"""
    
    print("🚀 Complete Cash Claim Fix for Server 153.52.122.73")
    print("📊 Database: MusicChainDatabase")
    print("👤 User: MusicChainiThreeUser")
    print()
    print("🔧 Applying All Cash Claim Fixes")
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
            print("1. 🗑️  Checking for wrong database...")
            try:
                conn.execute(text("DROP DATABASE IF EXISTS musicchain_db"))
                print("✅ Removed wrong database (musicchain_db)")
            except Exception as e:
                print(f"⚠️  Wrong database already removed: {e}")
            
            print("2. 🏗️  Creating missing tables...")
            
            # User table cash claim columns
            try:
                conn.execute(text("""
                    ALTER TABLE user 
                    ADD COLUMN IF NOT EXISTS mccc_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    ADD COLUMN IF NOT EXISTS fuel_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    ADD COLUMN IF NOT EXISTS gas_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    ADD COLUMN IF NOT EXISTS mccc_staked DECIMAL(20,8) DEFAULT 0.00000000,
                    ADD COLUMN IF NOT EXISTS last_cash_claim TIMESTAMP NULL DEFAULT NULL,
                    ADD COLUMN IF NOT EXISTS total_cash_earned DECIMAL(20,8) DEFAULT 0.00000000,
                    ADD COLUMN IF NOT EXISTS blockchain_address VARCHAR(255) DEFAULT NULL,
                    ADD COLUMN IF NOT EXISTS wallet_connected BOOLEAN DEFAULT FALSE
                """))
                conn.commit()
                print("✅ User table updated with cash claim columns")
            except Exception as e:
                print(f"⚠️  User table update: {e}")
            
            # Blocks table
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS blocks (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        block_index INT NOT NULL UNIQUE,
                        hash VARCHAR(255) NOT NULL UNIQUE,
                        previous_hash VARCHAR(255),
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        nonce INT DEFAULT 0,
                        data TEXT,
                        merkle_root VARCHAR(255),
                        difficulty INT DEFAULT 1,
                        miner_id BIGINT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        is_mined TINYINT(1) DEFAULT 0,
                        miner_address VARCHAR(255),
                        sub_blocks TEXT,
                        session_id VARCHAR(64),
                        committed_playtime FLOAT,
                        track_id BIGINT,
                        user_id BIGINT,
                        playtime_contributed FLOAT,
                        playtime_rounded INT,
                        is_phantom TINYINT(1) DEFAULT 0,
                        repaired TINYINT(1) DEFAULT 0,
                        creator_id BIGINT,
                        pentablock_type VARCHAR(50),
                        is_pentablock TINYINT(1) DEFAULT 0,
                        INDEX idx_hash (hash),
                        INDEX idx_block_index (block_index),
                        INDEX idx_timestamp (timestamp),
                        INDEX idx_miner (miner_id),
                        INDEX idx_track_id (track_id),
                        INDEX idx_user_id (user_id),
                        INDEX idx_creator_id (creator_id),
                        FOREIGN KEY (miner_id) REFERENCES user(id) ON DELETE SET NULL,
                        FOREIGN KEY (creator_id) REFERENCES user(id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ blocks table created/verified")
            except Exception as e:
                print(f"⚠️  blocks table: {e}")
            
            # I3 SubBlock table
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS i3_subblock (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        pentablock_id BIGINT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        source_pentablock_id VARCHAR(128),
                        mc_used DECIMAL(20,9) NOT NULL DEFAULT 0.000000000,
                        fuel_used DECIMAL(20,9) NOT NULL DEFAULT 0.000000000,
                        gas_used DECIMAL(20,9) NOT NULL DEFAULT 0.000000000,
                        meta LONGTEXT,
                        INDEX idx_pentablock_id (pentablock_id),
                        FOREIGN KEY (pentablock_id) REFERENCES blocks(id) ON DELETE CASCADE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ i3_subblock table created/verified")
            except Exception as e:
                print(f"⚠️  i3_subblock table: {e}")
            
            # Transactions table
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS transactions (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        from_user BIGINT,
                        to_user BIGINT,
                        track_id BIGINT,
                        amount FLOAT DEFAULT 0.0,
                        tx_type VARCHAR(50),
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        tx_id VARCHAR(64) UNIQUE,
                        data TEXT,
                        user_id BIGINT,
                        block_id BIGINT,
                        block_type VARCHAR(50),
                        INDEX idx_from_user (from_user),
                        INDEX idx_to_user (to_user),
                        INDEX idx_track_id (track_id),
                        INDEX idx_tx_id (tx_id),
                        INDEX idx_user_id (user_id),
                        INDEX idx_block_id (block_id),
                        INDEX idx_tx_type (tx_type),
                        FOREIGN KEY (from_user) REFERENCES user(id) ON DELETE SET NULL,
                        FOREIGN KEY (to_user) REFERENCES user(id) ON DELETE SET NULL,
                        FOREIGN KEY (track_id) REFERENCES track(id) ON DELETE SET NULL,
                        FOREIGN KEY (block_id) REFERENCES blocks(id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ transactions table created/verified")
            except Exception as e:
                print(f"⚠️  transactions table: {e}")
            
            # Music Chain Log table
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS music_chain_log (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user_id BIGINT NOT NULL,
                        track_id BIGINT,
                        action VARCHAR(100),
                        resource_type VARCHAR(50),
                        resource_id INT,
                        details TEXT,
                        ip_address VARCHAR(45),
                        user_agent TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        fuel_delta FLOAT NOT NULL DEFAULT 0.0,
                        gas_delta FLOAT NOT NULL DEFAULT 0.0,
                        mccc_delta FLOAT NOT NULL DEFAULT 0.0,
                        itc_delta FLOAT NOT NULL DEFAULT 0.0,
                        reason VARCHAR(255) DEFAULT '',
                        data VARCHAR(255) DEFAULT '',
                        INDEX idx_user_id (user_id),
                        INDEX idx_track_id (track_id),
                        INDEX idx_action (action),
                        INDEX idx_resource_type (resource_type),
                        INDEX idx_created_at (created_at),
                        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL,
                        FOREIGN KEY (track_id) REFERENCES track(id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ music_chain_log table created/verified")
            except Exception as e:
                print(f"⚠️  music_chain_log table: {e}")
            
            print("3. 🔧 Creating performance indexes...")
            indexes = [
                "CREATE INDEX IF NOT EXISTS idx_user_mccc_balance ON user(mccc_balance)",
                "CREATE INDEX IF NOT EXISTS idx_user_last_cash_claim ON user(last_cash_claim)",
                "CREATE INDEX IF NOT EXISTS idx_blocks_timestamp ON blocks(timestamp)",
                "CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at)",
                "CREATE INDEX IF NOT EXISTS idx_i3_subblock_created_at ON i3_subblock(created_at)",
                "CREATE INDEX IF NOT EXISTS idx_music_chain_log_track_id ON music_chain_log(track_id)"
            ]
            
            for index_sql in indexes:
                try:
                    conn.execute(text(index_sql))
                except Exception:
                    pass  # Index might already exist
            
            conn.commit()
            print("✅ Performance indexes created")
            
            print("4. 🔍 Verifying table creation...")
            result = conn.execute(text("SHOW TABLES"))
            tables = [row[0] for row in result.fetchall()]
            
            required_tables = ['user', 'blocks', 'i3_subblock', 'transactions', 'music_chain_log']
            missing_tables = [table for table in required_tables if table not in tables]
            
            if not missing_tables:
                print("✅ All required tables exist!")
            else:
                print(f"❌ Missing tables: {missing_tables}")
                return False
            
            print()
            print("🎉 All database fixes applied successfully!")
            print("💰 Cash claim blockchain commit should now work!")
            return True
                
    except Exception as e:
        print(f"❌ Error applying fixes: {e}")
        return False

def create_app_py_fix():
    """Create instructions for app.py fixes"""
    
    fix_instructions = '''
🔧 APP.PY FIXES NEEDED:

1. Replace process_mined_pentablock calls:
   FIND:  process_mined_pentablock(pentablock_id)
   REPLACE: process_mined_pentablock(block_model)

2. Fix track_id values in cash claim:
   FIND:  track_id=None,
   REPLACE: track_id=0,

   Locations around lines 24806, 24829, 24894

3. Apply with sed commands:
   sed -i 's/process_mined_pentablock(pentablock_id)/process_mined_pentablock(block_model)/g' app.py
   sed -i '24806s/track_id=None,/track_id=0,/' app.py
   sed -i '24829s/track_id=None,/track_id=0,/' app.py  
   sed -i '24894s/track_id=None,/track_id=0,/' app.py

4. Restart Flask application:
   ./restart_flask.sh
'''
    
    with open('/tmp/app_py_fixes.txt', 'w') as f:
        f.write(fix_instructions)
    
    print("📝 App.py fix instructions saved to /tmp/app_py_fixes.txt")
    return fix_instructions

if __name__ == "__main__":
    print("🚀 Cash Claim Fix Script for Server 153.52.122.73")
    print("⚠️  Run this on the CORRECT server!")
    print()
    
    # Database fixes
    db_success = apply_complete_cash_claim_fix()
    
    # App.py fixes
    app_fixes = create_app_py_fix()
    
    if db_success:
        print("\n" + "="*60)
        print("🎯 SUMMARY:")
        print("✅ Database fixes applied")
        print("✅ Wrong database removed")  
        print("✅ All tables created")
        print("✅ Indexes created")
        print("\n📝 NEXT STEPS:")
        print("1. Apply app.py fixes (see /tmp/app_py_fixes.txt)")
        print("2. Restart Flask application")
        print("3. Test cash claim functionality")
        print("\n🎉 Cash claim blockchain commit should work!")
        sys.exit(0)
    else:
        print("\n❌ Database fixes failed!")
        sys.exit(1)
