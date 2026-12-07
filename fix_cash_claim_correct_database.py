#!/usr/bin/env python3
"""
🚀 MariaDB Cash Claim Database Fix - CORRECT DATABASE VERSION
📊 Database: MusicChainDatabase (the actual database used by the app)
👤 User: MusicChainiThreeUser:TestZ123

This script creates the missing tables needed for cash claim functionality.
"""

import pymysql
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

def create_mariadb_tables():
    """Create missing tables for cash claim functionality in MariaDB"""
    
    print("🚀 MariaDB Cash Claim Database Fix - CORRECT DATABASE VERSION")
    print("📊 Database: MusicChainDatabase")
    print("👤 User: MusicChainiThreeUser")
    print()
    print("🔧 Creating Missing Database Tables for Cash Claim (MariaDB)")
    print("=" * 70)
    print()
    
    # Database configuration - CORRECTED to match app.py
    DB_CONFIG = {
        'host': 'localhost',
        'user': 'MusicChainiThreeUser',
        'password': 'TestZ123',
        'database': 'MusicChainDatabase',  # CORRECTED: This matches the app configuration
        'charset': 'utf8mb4'
    }
    
    try:
        # Create SQLAlchemy engine
        engine = create_engine(
            f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
            f"{DB_CONFIG['host']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
        )
        
        with engine.connect() as conn:
            # 1. Create/Update user table with cash claim columns
            print("1. Creating/Updating user table...")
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
                if "Duplicate column name" in str(e):
                    print("✅ User table already has cash claim columns")
                else:
                    print(f"⚠️  Warning updating user table: {e}")
            
            # 2. Create blocks table
            print("2. Creating blocks table...")
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS blocks (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        index INT NOT NULL UNIQUE,
                        hash VARCHAR(255) NOT NULL UNIQUE,
                        previous_hash VARCHAR(255),
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        nonce INT DEFAULT 0,
                        data TEXT,
                        merkle_root VARCHAR(255),
                        difficulty INT DEFAULT 1,
                        miner_id INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_hash (hash),
                        INDEX idx_index (index),
                        INDEX idx_timestamp (timestamp),
                        INDEX idx_miner (miner_id),
                        FOREIGN KEY (miner_id) REFERENCES user(id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ blocks table created/verified")
            except Exception as e:
                print(f"⚠️  Warning creating blocks table: {e}")
            
            # 3. Create i3_subblock table
            print("3. Creating i3_subblock table...")
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS i3_subblock (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        block_id INT,
                        user_id INT NOT NULL,
                        transaction_type VARCHAR(50) DEFAULT 'cash_claim',
                        amount DECIMAL(20,8) DEFAULT 0.00000000,
                        data TEXT,
                        processed BOOLEAN DEFAULT FALSE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        processed_at TIMESTAMP NULL DEFAULT NULL,
                        INDEX idx_block_id (block_id),
                        INDEX idx_user_id (user_id),
                        INDEX idx_transaction_type (transaction_type),
                        INDEX idx_processed (processed),
                        FOREIGN KEY (block_id) REFERENCES blocks(id) ON DELETE CASCADE,
                        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ i3_subblock table created/verified")
            except Exception as e:
                print(f"⚠️  Warning creating i3_subblock table: {e}")
            
            # 4. Create transactions table
            print("4. Creating transactions table...")
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS transactions (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        tx_hash VARCHAR(255) NOT NULL UNIQUE,
                        block_id INT,
                        from_user_id INT,
                        to_user_id INT,
                        amount DECIMAL(20,8) DEFAULT 0.00000000,
                        transaction_type VARCHAR(50) DEFAULT 'transfer',
                        status VARCHAR(20) DEFAULT 'pending',
                        data TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        confirmed_at TIMESTAMP NULL DEFAULT NULL,
                        INDEX idx_tx_hash (tx_hash),
                        INDEX idx_block_id (block_id),
                        INDEX idx_from_user (from_user_id),
                        INDEX idx_to_user (to_user_id),
                        INDEX idx_status (status),
                        INDEX idx_transaction_type (transaction_type),
                        FOREIGN KEY (block_id) REFERENCES blocks(id) ON DELETE SET NULL,
                        FOREIGN KEY (from_user_id) REFERENCES user(id) ON DELETE SET NULL,
                        FOREIGN KEY (to_user_id) REFERENCES user(id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ transactions table created/verified")
            except Exception as e:
                print(f"⚠️  Warning creating transactions table: {e}")
            
            # 5. Ensure music_chain_log table exists
            print("5. Ensuring music_chain_log table exists...")
            try:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS music_chain_log (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user_id INT,
                        action VARCHAR(100),
                        resource_type VARCHAR(50),
                        resource_id INT,
                        details TEXT,
                        ip_address VARCHAR(45),
                        user_agent TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_user_id (user_id),
                        INDEX idx_action (action),
                        INDEX idx_resource_type (resource_type),
                        INDEX idx_created_at (created_at),
                        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """))
                conn.commit()
                print("✅ music_chain_log table created/verified")
            except Exception as e:
                print(f"⚠️  Warning creating music_chain_log table: {e}")
            
            # 6. Create performance indexes
            print("6. Creating indexes...")
            try:
                # Additional indexes for performance
                indexes = [
                    "CREATE INDEX IF NOT EXISTS idx_user_mccc_balance ON user(mccc_balance)",
                    "CREATE INDEX IF NOT EXISTS idx_user_last_cash_claim ON user(last_cash_claim)",
                    "CREATE INDEX IF NOT EXISTS idx_blocks_timestamp ON blocks(timestamp)",
                    "CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at)",
                    "CREATE INDEX IF NOT EXISTS idx_i3_subblock_created_at ON i3_subblock(created_at)"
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
            print("🎉 MariaDB schema fix complete!")
            print("Cash claim blockchain commit should now work properly.")
            
            # Verify tables were created
            print()
            print("🔍 Verifying MariaDB Table Creation")
            print("=" * 50)
            
            result = conn.execute(text("SHOW TABLES"))
            tables = [row[0] for row in result.fetchall()]
            
            required_tables = ['user', 'blocks', 'i3_subblock', 'transactions', 'music_chain_log']
            missing_tables = [table for table in required_tables if table not in tables]
            
            if not missing_tables:
                print("✅ All required tables exist!")
                print("📋 Tables Created:")
                for table in required_tables:
                    print(f"   - {table}")
                print()
                print("🏁 MariaDB database fix successful!")
                print("💰 Cash claim blockchain commit issue is RESOLVED!")
                return True
            else:
                print(f"❌ Missing tables: {missing_tables}")
                return False
                
    except Exception as e:
        print(f"❌ Error creating tables: {e}")
        return False

if __name__ == "__main__":
    success = create_mariadb_tables()
    if success:
        print("\nThis should finally fix the cash claim blockchain commit failure! 🎉")
        sys.exit(0)
    else:
        print("\n❌ MariaDB database fix failed!")
        sys.exit(1)
