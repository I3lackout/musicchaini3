#!/usr/bin/env python3
"""
Comprehensive fix for all missing tables needed for playtime tracking
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def comprehensive_playtime_fix():
    """Create all missing tables for playtime functionality"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 Comprehensive Playtime Fix")
        print("=" * 50)
        
        # Check existing tables
        tables = inspector.get_table_names()
        print(f"📋 Current tables: {len(tables)}")
        
        # Define all missing tables needed for playtime
        missing_tables = [
            ('user_listening', """
                CREATE TABLE user_listening (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    last_listen_at DATETIME,
                    total_playtime FLOAT DEFAULT 0,
                    session_count INTEGER DEFAULT 0,
                    listenings INTEGER DEFAULT 0,
                    playtime FLOAT DEFAULT 0,
                    time_difference FLOAT DEFAULT 0,
                    user_given_playtime_specific_track FLOAT DEFAULT 0,
                    listened_at DATETIME,
                    paused_pending_playtime FLOAT DEFAULT 0,
                    last_committed_playtime FLOAT DEFAULT 0,
                    last_committed_at DATETIME,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id),
                    INDEX idx_user (user_id),
                    INDEX idx_track (track_id)
                )
            """),
            ('user_like', """
                CREATE TABLE user_like (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('user_repost', """
                CREATE TABLE user_repost (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('track_follower', """
                CREATE TABLE track_follower (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('downloadings', """
                CREATE TABLE downloadings (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('commentings', """
                CREATE TABLE commentings (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    content TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('musicchain', """
                CREATE TABLE musicchain (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    musicchain_balance_mccc FLOAT DEFAULT 0,
                    musicchain_balance_fuel FLOAT DEFAULT 0,
                    musicchain_balance_gas FLOAT DEFAULT 0,
                    musicchain_interaction FLOAT DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """),
            ('musicchain_log', """
                CREATE TABLE musicchain_log (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    user_id INTEGER,
                    track_id INTEGER,
                    fuel_delta FLOAT DEFAULT 0,
                    gas_delta FLOAT DEFAULT 0,
                    mccc_delta FLOAT DEFAULT 0,
                    itc_delta FLOAT DEFAULT 0,
                    reason VARCHAR(255),
                    timestamp DATETIME,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_user (user_id),
                    INDEX idx_track (track_id)
                )
            """),
            ('notifications', """
                CREATE TABLE notifications (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    track_id INTEGER,
                    notif_type VARCHAR(50),
                    message TEXT,
                    message2 TEXT,
                    timestamp DATETIME,
                    read BOOLEAN DEFAULT FALSE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_user (user_id),
                    INDEX idx_track (track_id),
                    INDEX idx_type (notif_type)
                )
            """),
            ('i3_subblock', """
                CREATE TABLE i3_subblock (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    pentablock_id INTEGER,
                    mc_used FLOAT DEFAULT 0,
                    fuel_used FLOAT DEFAULT 0,
                    gas_used FLOAT DEFAULT 0,
                    subblock_id VARCHAR(255),
                    target_user_id INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_pentablock (pentablock_id),
                    INDEX idx_target_user (target_user_id)
                )
            """),
            ('blocks', """
                CREATE TABLE blocks (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    `index` INTEGER NOT NULL,
                    timestamp DATETIME,
                    data TEXT,
                    previous_hash VARCHAR(255),
                    proof INTEGER DEFAULT 0,
                    hash VARCHAR(255),
                    nonce INTEGER DEFAULT 0,
                    block_type VARCHAR(50),
                    pentablock_type VARCHAR(50),
                    is_mined BOOLEAN DEFAULT FALSE,
                    is_pentablock BOOLEAN DEFAULT FALSE,
                    miner_address VARCHAR(255),
                    sub_blocks TEXT,
                    session_id INTEGER,
                    committed_playtime FLOAT DEFAULT 0,
                    track_id INTEGER,
                    user_id INTEGER,
                    playtime_contributed FLOAT DEFAULT 0,
                    playtime_rounded FLOAT DEFAULT 0,
                    is_phantom BOOLEAN DEFAULT FALSE,
                    repaired BOOLEAN DEFAULT FALSE,
                    creator_id INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_index (`index`),
                    INDEX idx_hash (hash),
                    INDEX idx_type (block_type)
                )
            """),
            ('transactions', """
                CREATE TABLE transactions (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    from_user INTEGER,
                    to_user INTEGER,
                    track_id INTEGER,
                    amount FLOAT DEFAULT 0,
                    tx_type VARCHAR(50),
                    timestamp DATETIME,
                    tx_id VARCHAR(255),
                    data TEXT,
                    user_id INTEGER,
                    block_id INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_from_user (from_user),
                    INDEX idx_to_user (to_user),
                    INDEX idx_track (track_id),
                    INDEX idx_type (tx_type),
                    INDEX idx_block (block_id)
                )
            """)
        ]
        
        success_count = 0
        for table_name, create_sql in missing_tables:
            if table_name not in tables:
                print(f"🔍 Creating {table_name} table...")
                try:
                    with engine.begin() as conn:
                        conn.execute(text(create_sql))
                    print(f"  ✅ Created {table_name} table")
                    success_count += 1
                except Exception as e:
                    print(f"  ❌ Failed to create {table_name}: {e}")
            else:
                print(f"  ✅ {table_name} table already exists")
                success_count += 1
        
        print(f"\n📊 Comprehensive fix completed!")
        print(f"  ✅ Successfully processed: {success_count}/{len(missing_tables)} tables")
        
        if success_count == len(missing_tables):
            print("  🎉 ALL playtime tables are ready!")
            print("🚀 Try playing tracks now!")
        else:
            print("  ⚠️ Some tables may still be missing")

if __name__ == "__main__":
    comprehensive_playtime_fix()
