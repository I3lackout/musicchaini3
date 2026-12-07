#!/usr/bin/env python3
"""
Create missing tables in MusicChainDatabase.db
"""

import sqlite3
import os

def create_musicchain_database():
    db_path = 'MusicChainDatabase.db'
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Enable foreign keys
        cursor.execute("PRAGMA foreign_keys = ON")
        
        # Create blocks table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS blocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            "index" INTEGER NOT NULL,
            timestamp DATETIME,
            data TEXT,
            previous_hash VARCHAR,
            proof VARCHAR,
            hash VARCHAR,
            nonce INTEGER,
            block_type VARCHAR,
            pentablock_type VARCHAR,
            is_mined BOOLEAN DEFAULT 0,
            is_pentablock BOOLEAN DEFAULT 0,
            miner_address VARCHAR,
            sub_blocks TEXT,
            session_id VARCHAR,
            committed_playtime FLOAT,
            track_id INTEGER,
            user_id INTEGER,
            playtime_contributed FLOAT,
            playtime_rounded FLOAT,
            is_phantom BOOLEAN DEFAULT 0,
            repaired BOOLEAN DEFAULT 0,
            creator_id INTEGER
        )
        """)
        
        # Create transactions table with block_type column
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            from_user INTEGER,
            to_user INTEGER,
            track_id INTEGER,
            amount FLOAT,
            tx_type VARCHAR(50),
            timestamp DATETIME,
            tx_id VARCHAR(64),
            data TEXT,
            user_id INTEGER,
            block_id INTEGER,
            block_type VARCHAR(50)
        )
        """)
        
        # Create track table with proper autoincrement
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS track (
            id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            user_id INTEGER NOT NULL,
            artistname VARCHAR(100) NOT NULL,
            trackname VARCHAR(100) NOT NULL,
            title VARCHAR(100) NOT NULL,
            audio_filename VARCHAR(255) NOT NULL,
            genre VARCHAR(100),
            description TEXT,
            uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # Create user table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS user (
            id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            username VARCHAR(80) UNIQUE,
            email VARCHAR(120),
            password_hash VARCHAR(255),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        conn.commit()
        print("✅ MusicChainDatabase.db created with all necessary tables!")
        
        # Verify tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        print(f"📊 Tables created: {tables}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating database: {e}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    if create_musicchain_database():
        print("🎉 MusicChainDatabase.db setup complete!")
    else:
        print("💥 Failed to setup database!")
