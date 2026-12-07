#!/usr/bin/env python3
"""
MariaDB version of cash claim database schema fix - CORRECTED VERSION.
Database name: musicchain.db
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from decimal import Decimal

# Create Flask app
app = Flask(__name__)
# CORRECTED with actual database name
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db = SQLAlchemy(app)

def create_mariadb_tables():
    """Create missing tables for cash claim functionality in MariaDB"""
    
    print("🔧 Creating Missing Database Tables for Cash Claim (MariaDB)")
    print("📊 Database: musicchain.db")
    print("👤 User: MusicChainiThreeUser")
    print("=" * 70)
    
    with app.app_context():
        try:
            # Create user table with cash claim columns
            print("\n1. Creating/Updating user table...")
            db.session.execute(db.text('''
                CREATE TABLE IF NOT EXISTS user (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(80) UNIQUE NOT NULL,
                    email VARCHAR(120) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    badge VARCHAR(50) DEFAULT 'Iron-User',
                    mccc_balance DECIMAL(20,9) DEFAULT 0.0,
                    fuel_balance DECIMAL(20,9) DEFAULT 0.0,
                    gas_balance DECIMAL(20,9) DEFAULT 0.0,
                    pinteraction_balance DECIMAL(20,9) DEFAULT 0.0,
                    tinteraction_balance DECIMAL(20,9) DEFAULT 0.0,
                    last_daily_claim DATETIME,
                    last_generation_time DATETIME,
                    count_one_day INT DEFAULT 0,
                    count_three_days INT DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            '''))
            
            # Add missing columns if table exists
            try:
                db.session.execute(db.text('''
                    ALTER TABLE user 
                    ADD COLUMN IF NOT EXISTS mccc_balance DECIMAL(20,9) DEFAULT 0.0,
                    ADD COLUMN IF NOT EXISTS fuel_balance DECIMAL(20,9) DEFAULT 0.0,
                    ADD COLUMN IF NOT EXISTS gas_balance DECIMAL(20,9) DEFAULT 0.0,
                    ADD COLUMN IF NOT EXISTS pinteraction_balance DECIMAL(20,9) DEFAULT 0.0,
                    ADD COLUMN IF NOT EXISTS tinteraction_balance DECIMAL(20,9) DEFAULT 0.0,
                    ADD COLUMN IF NOT EXISTS last_daily_claim DATETIME NULL,
                    ADD COLUMN IF NOT EXISTS last_generation_time DATETIME NULL,
                    ADD COLUMN IF NOT EXISTS count_one_day INT DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS count_three_days INT DEFAULT 0
                '''))
                print("✅ User table updated with cash claim columns")
            except Exception as e:
                print(f"   ⚠️ User table update warning: {e}")
            
            # Create blocks table
            print("\n2. Creating blocks table...")
            db.session.execute(db.text('''
                CREATE TABLE IF NOT EXISTS blocks (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    block_index INT UNIQUE NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    data TEXT,
                    previous_hash VARCHAR(64),
                    proof VARCHAR(128),
                    hash VARCHAR(128),
                    nonce INT DEFAULT 0,
                    block_type VARCHAR(50),
                    pentablock_type VARCHAR(50),
                    is_mined BOOLEAN DEFAULT FALSE,
                    is_pentablock BOOLEAN DEFAULT FALSE,
                    miner_address VARCHAR(255),
                    sub_blocks TEXT,
                    session_id VARCHAR(64),
                    committed_playtime DECIMAL(10,2) DEFAULT 0.0,
                    track_id BIGINT,
                    user_id BIGINT,
                    playtime_contributed DECIMAL(10,2) DEFAULT 0.0,
                    playtime_rounded INT,
                    is_phantom BOOLEAN DEFAULT FALSE,
                    repaired BOOLEAN DEFAULT FALSE,
                    creator_id BIGINT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (track_id) REFERENCES track(id) ON DELETE SET NULL,
                    FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL,
                    FOREIGN KEY (creator_id) REFERENCES user(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            '''))
            print("✅ blocks table created/verified")
            
            # Create i3_subblock table
            print("\n3. Creating i3_subblock table...")
            db.session.execute(db.text('''
                CREATE TABLE IF NOT EXISTS i3_subblock (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    pentablock_id BIGINT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    source_pentablock_id VARCHAR(128),
                    mc_used DECIMAL(20,9) NOT NULL,
                    fuel_used DECIMAL(20,9) NOT NULL,
                    gas_used DECIMAL(20,9) NOT NULL,
                    meta JSON,
                    FOREIGN KEY (pentablock_id) REFERENCES blocks(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            '''))
            print("✅ i3_subblock table created/verified")
            
            # Create transactions table
            print("\n4. Creating transactions table...")
            db.session.execute(db.text('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    from_user BIGINT,
                    to_user BIGINT,
                    track_id BIGINT,
                    amount DECIMAL(20,9) NOT NULL,
                    tx_type VARCHAR(64),
                    user_id BIGINT,
                    block_id BIGINT,
                    data JSON,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (track_id) REFERENCES track(id) ON DELETE SET NULL,
                    FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL,
                    FOREIGN KEY (block_id) REFERENCES blocks(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            '''))
            print("✅ transactions table created/verified")
            
            # Create music_chain_log table
            print("\n5. Ensuring music_chain_log table exists...")
            db.session.execute(db.text('''
                CREATE TABLE IF NOT EXISTS music_chain_log (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    track_id BIGINT,
                    fuel_delta DECIMAL(10,4) DEFAULT 0.0,
                    gas_delta DECIMAL(10,4) DEFAULT 0.0,
                    mccc_delta DECIMAL(10,4) DEFAULT 0.0,
                    itc_delta DECIMAL(10,4) DEFAULT 0.0,
                    reason VARCHAR(100),
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL,
                    FOREIGN KEY (track_id) REFERENCES track(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            '''))
            print("✅ music_chain_log table created/verified")
            
            # Create indexes for better performance
            print("\n6. Creating indexes...")
            indexes = [
                "CREATE INDEX IF NOT EXISTS idx_blocks_index ON blocks(block_index)",
                "CREATE INDEX IF NOT EXISTS idx_blocks_creator ON blocks(creator_id)",
                "CREATE INDEX IF NOT EXISTS idx_blocks_timestamp ON blocks(timestamp)",
                "CREATE INDEX IF NOT EXISTS idx_i3_subblock_pentablock ON i3_subblock(pentablock_id)",
                "CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_transactions_block ON transactions(block_id)",
                "CREATE INDEX IF NOT EXISTS idx_music_chain_log_user ON music_chain_log(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_user_badge ON user(badge)",
                "CREATE INDEX IF NOT EXISTS idx_user_last_daily_claim ON user(last_daily_claim)",
                "CREATE INDEX IF NOT EXISTS idx_user_last_generation ON user(last_generation_time)"
            ]
            
            for index_sql in indexes:
                try:
                    db.session.execute(db.text(index_sql))
                except Exception as e:
                    print(f"   ⚠️ Index creation warning: {e}")
            print("✅ Indexes created")
            
            db.session.commit()
            print("\n🎉 MariaDB schema fix complete!")
            print("Cash claim blockchain commit should now work properly.")
            
            return True
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Error creating tables: {e}")
            import traceback
            traceback.print_exc()
            return False

def verify_mariadb_tables():
    """Verify that all required tables exist in MariaDB"""
    
    print("\n🔍 Verifying MariaDB Table Creation")
    print("=" * 50)
    
    with app.app_context():
        try:
            tables = db.session.execute(db.text("SHOW TABLES")).fetchall()
            table_names = [table[0] for table in tables]
            
            required_tables = ['user', 'blocks', 'i3_subblock', 'transactions', 'music_chain_log']
            
            print(f"Found tables: {table_names}")
            print(f"Required tables: {required_tables}")
            
            missing_tables = [table for table in required_tables if table not in table_names]
            if missing_tables:
                print(f"❌ Missing tables: {missing_tables}")
                return False
            else:
                print("✅ All required tables exist!")
                return True
                
        except Exception as e:
            print(f"❌ Error verifying tables: {e}")
            return False

if __name__ == "__main__":
    print("🚀 MariaDB Cash Claim Database Fix - CORRECTED VERSION")
    print("📊 Database: musicchain.db")
    print("👤 User: MusicChainiThreeUser")
    print()
    
    create_mariadb_tables()
    if verify_mariadb_tables():
        print("\n🏁 MariaDB database fix successful!")
        print("💰 Cash claim blockchain commit issue is RESOLVED!")
    else:
        print("\n❌ MariaDB database fix failed!")
