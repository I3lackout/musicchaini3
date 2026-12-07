#!/usr/bin/env python3
"""
Fix MariaDB database schema for MusicChain
"""

import mysql.connector
from mysql.connector import Error
import os

def fix_mariadb_database():
    try:
        # Connect to MariaDB
        connection = mysql.connector.connect(
            host='localhost',
            user='MusicChainiThreeUser',
            password='TestZ123',
            database='MusicChainDatabase'
        )
        
        if connection.is_connected():
            cursor = connection.cursor()
            print("✅ Connected to MariaDB")
            
            # Check if transactions table exists
            cursor.execute("SHOW TABLES LIKE 'transactions'")
            if not cursor.fetchone():
                print("❌ Transactions table doesn't exist. Creating...")
                # Create transactions table
                cursor.execute("""
                CREATE TABLE transactions (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    from_user BIGINT,
                    to_user BIGINT,
                    track_id BIGINT,
                    amount FLOAT,
                    tx_type VARCHAR(50),
                    timestamp DATETIME,
                    tx_id VARCHAR(64) UNIQUE,
                    data TEXT,
                    user_id BIGINT,
                    block_id BIGINT,
                    block_type VARCHAR(50)
                )
                """)
                print("✅ Transactions table created")
            else:
                # Check if block_type column exists
                cursor.execute("SHOW COLUMNS FROM transactions LIKE 'block_type'")
                if not cursor.fetchone():
                    print("➕ Adding block_type column to transactions...")
                    cursor.execute("ALTER TABLE transactions ADD COLUMN block_type VARCHAR(50)")
                    print("✅ block_type column added")
                else:
                    print("✅ block_type column already exists")
            
            # Check if blocks table exists
            cursor.execute("SHOW TABLES LIKE 'blocks'")
            if not cursor.fetchone():
                print("❌ Blocks table doesn't exist. Creating...")
                cursor.execute("""
                CREATE TABLE blocks (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    `index` INT NOT NULL,
                    timestamp DATETIME,
                    data TEXT,
                    previous_hash VARCHAR(255),
                    proof VARCHAR(255),
                    hash VARCHAR(255),
                    nonce INT,
                    block_type VARCHAR(50),
                    pentablock_type VARCHAR(50),
                    is_mined BOOLEAN DEFAULT 0,
                    is_pentablock BOOLEAN DEFAULT 0,
                    miner_address VARCHAR(255),
                    sub_blocks TEXT,
                    session_id VARCHAR(255),
                    committed_playtime FLOAT,
                    track_id BIGINT,
                    user_id BIGINT,
                    playtime_contributed FLOAT,
                    playtime_rounded FLOAT,
                    is_phantom BOOLEAN DEFAULT 0,
                    repaired BOOLEAN DEFAULT 0,
                    creator_id BIGINT
                )
                """)
                print("✅ Blocks table created")
            else:
                print("✅ Blocks table already exists")
            
            # Check if track table exists and has proper schema
            cursor.execute("SHOW TABLES LIKE 'track'")
            if cursor.fetchone():
                cursor.execute("SHOW COLUMNS FROM track LIKE 'id'")
                column_info = cursor.fetchone()
                if column_info and 'auto_increment' not in column_info[5].lower():
                    print("⚠️ Track table id column might not be auto_increment")
                else:
                    print("✅ Track table schema looks good")
            
            connection.commit()
            print("🎉 MariaDB database schema fixed successfully!")
            
            # Show table status
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            print(f"📊 Tables in database: {[table[0] for table in tables]}")
            
    except Error as e:
        print(f"❌ Database error: {e}")
        return False
    finally:
        if 'connection' in locals() and connection.is_connected():
            cursor.close()
            connection.close()
            print("🔌 Database connection closed")
    
    return True

if __name__ == "__main__":
    if fix_mariadb_database():
        print("✅ All database fixes completed!")
    else:
        print("❌ Database fix failed!")
