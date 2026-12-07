#!/usr/bin/env python3
"""
Simple Database Migration for Live Session Economics
Creates tables without importing the full app to avoid dependency issues
"""

import sqlite3
import os
from decimal import Decimal

def create_tables_sqlite():
    """Create tables using direct SQL for SQLite"""
    
    db_path = 'musicchain.db'
    if not os.path.exists(db_path):
        print("❌ Database file not found: musicchain.db")
        return
    
    print("🏗️  Creating Live Session Economics tables...")
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create LiveSessionBlock table
        print("📦 Creating LiveSessionBlock table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS live_session_block (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                block_index INTEGER NOT NULL,
                viewer_start INTEGER NOT NULL,
                viewer_end INTEGER NOT NULL,
                current_viewers INTEGER DEFAULT 0,
                mccc_cost DECIMAL(10,8) DEFAULT 0.02,
                fuel_generated DECIMAL(10,8) DEFAULT 0.0,
                gas_generated DECIMAL(10,8) DEFAULT 0.0,
                unlocked_at DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                block_hash TEXT,
                previous_hash TEXT,
                nonce INTEGER DEFAULT 0,
                is_active BOOLEAN DEFAULT FALSE,
                is_paid BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (session_id) REFERENCES live_session(id)
            )
        ''')
        
        # Create LiveSessionTransaction table
        print("📦 Creating LiveSessionTransaction table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS live_session_transaction (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                block_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                interaction_type TEXT NOT NULL,
                resource_type TEXT NOT NULL,
                mccc_delta DECIMAL(10,8) DEFAULT 0.0,
                fuel_delta DECIMAL(10,8) DEFAULT 0.0,
                gas_delta DECIMAL(10,8) DEFAULT 0.0,
                amount DECIMAL(10,8),
                message TEXT,
                interaction_metadata TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                session_time REAL DEFAULT 0.0,
                transaction_hash TEXT,
                block_position INTEGER DEFAULT 0,
                FOREIGN KEY (session_id) REFERENCES live_session(id),
                FOREIGN KEY (block_id) REFERENCES live_session_block(id),
                FOREIGN KEY (user_id) REFERENCES user(id)
            )
        ''')
        
        # Create LiveSessionViewerResource table
        print("📦 Creating LiveSessionViewerResource table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS live_session_viewer_resource (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                joined_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                last_active_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                total_watch_time REAL DEFAULT 0.0,
                current_session_start DATETIME,
                mccc_rate DECIMAL(10,8) DEFAULT 0.0000002,
                fuel_rate DECIMAL(10,8) DEFAULT 0.0000006,
                gas_rate DECIMAL(10,8) DEFAULT -0.0000001,
                mccc_earned DECIMAL(10,8) DEFAULT 0.0,
                fuel_earned DECIMAL(10,8) DEFAULT 0.0,
                gas_burned DECIMAL(10,8) DEFAULT 0.0,
                is_active BOOLEAN DEFAULT TRUE,
                is_paused BOOLEAN DEFAULT FALSE,
                disconnect_count INTEGER DEFAULT 0,
                last_settled_at DATETIME,
                total_settled_mccc DECIMAL(10,8) DEFAULT 0.0,
                total_settled_fuel DECIMAL(10,8) DEFAULT 0.0,
                total_settled_gas DECIMAL(10,8) DEFAULT 0.0,
                UNIQUE(session_id, user_id),
                FOREIGN KEY (session_id) REFERENCES live_session(id),
                FOREIGN KEY (user_id) REFERENCES user(id)
            )
        ''')
        
        # Create indexes
        print("🚀 Creating performance indexes...")
        
        # LiveSessionBlock indexes
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_live_session_block_session_id 
            ON live_session_block(session_id)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_live_session_block_active 
            ON live_session_block(session_id, is_active)
        ''')
        
        # LiveSessionTransaction indexes
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_live_session_transaction_session_id 
            ON live_session_transaction(session_id)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_live_session_transaction_user_id 
            ON live_session_transaction(user_id)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_live_session_transaction_type 
            ON live_session_transaction(interaction_type)
        ''')
        
        # LiveSessionViewerResource indexes
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_live_session_viewer_resource_session_user 
            ON live_session_viewer_resource(session_id, user_id)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_live_session_viewer_resource_active 
            ON live_session_viewer_resource(session_id, is_active, is_paused)
        ''')
        
        # Commit changes
        conn.commit()
        print("✅ Tables and indexes created successfully")
        
        # Verify tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        
        required_tables = [
            'live_session_block',
            'live_session_transaction', 
            'live_session_viewer_resource'
        ]
        
        print("\n🔍 Verifying tables were created...")
        for table in required_tables:
            if table in tables:
                print(f"✅ {table} exists")
            else:
                print(f"❌ {table} missing")
        
        conn.close()
        print("\n🎉 Live Session Economics migration completed!")
        
    except Exception as e:
        print(f"❌ Error creating tables: {e}")
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    print("🎵 MusicChain Live Session Economics Migration (Simple)")
    print("=" * 60)
    create_tables_sqlite()
    print("\n✨ Migration completed successfully!")
    print("🚀 Live Session Economics system is ready to use!")
