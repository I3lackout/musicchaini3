#!/usr/bin/env python3
"""
Create missing blockchain tables for production server
"""
import sqlite3
import os

print("🔧 Creating missing blockchain tables...")

db_path = 'musicchain.db'

try:
    # Connect to SQLite database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create blocks table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS blocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            "index" INTEGER NOT NULL UNIQUE,
            timestamp DATETIME,
            previous_hash VARCHAR(255),
            proof INTEGER,
            hash VARCHAR(255),
            nonce INTEGER,
            block_type VARCHAR(50),
            is_pentablock BOOLEAN DEFAULT 0,
            pentablock_type VARCHAR(50),
            is_mined BOOLEAN DEFAULT 1,
            miner_address VARCHAR(255),
            sub_blocks TEXT,
            session_id INTEGER,
            committed_playtime REAL,
            track_id INTEGER,
            user_id INTEGER,
            playtime_contributed REAL,
            playtime_rounded REAL,
            is_phantom BOOLEAN DEFAULT 0,
            repaired BOOLEAN DEFAULT 0,
            creator_id INTEGER
        )
    """)
    
    # Create transactions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_user INTEGER,
            to_user INTEGER,
            track_id INTEGER,
            amount REAL,
            tx_type VARCHAR(50),
            timestamp DATETIME,
            tx_id VARCHAR(255),
            data TEXT,
            user_id INTEGER,
            block_id INTEGER
        )
    """)
    
    # Create indexes
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_blocks_index ON blocks ("index")')
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_blocks_hash ON blocks (hash)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_blocks_type ON blocks (block_type)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_from_user ON transactions (from_user)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_to_user ON transactions (to_user)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_block_id ON transactions (block_id)")
    
    conn.commit()
    print("✅ Blockchain tables created successfully!")
    
    # Check if tables exist
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('blocks', 'transactions')")
    tables = cursor.fetchall()
    print(f"📊 Found tables: {[t[0] for t in tables]}")
    
    # Check block count
    cursor.execute("SELECT COUNT(*) FROM blocks")
    block_count = cursor.fetchone()[0]
    print(f"📦 Blocks in database: {block_count}")
    
    conn.close()
    print("🎉 Blockchain database setup complete!")

except Exception as e:
    print(f"❌ Error creating tables: {e}")
    import traceback
    traceback.print_exc()
