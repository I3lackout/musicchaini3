#!/usr/bin/env python3
"""
Add missing joined_at column to live_session_viewer_resource table
"""

import pymysql
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database connection (matching app config)
db_config = {
    'host': 'localhost',
    'user': 'MusicChainiThreeUser',
    'password': 'TestZ123',
    'database': 'MusicChainDatabase',
    'charset': 'utf8mb4'
}

def add_joined_at_column():
    """Add joined_at column if it doesn't exist"""
    conn = pymysql.connect(**db_config)
    cursor = conn.cursor()
    
    try:
        # Check if column exists
        cursor.execute("""
            SELECT COLUMN_NAME 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'live_session_viewer_resource' 
            AND COLUMN_NAME = 'joined_at'
        """, (db_config['database'],))
        
        if cursor.fetchone():
            print("✅ Column 'joined_at' already exists")
        else:
            # Add the column
            cursor.execute("""
                ALTER TABLE live_session_viewer_resource 
                ADD COLUMN joined_at DATETIME DEFAULT CURRENT_TIMESTAMP
            """)
            print("✅ Added 'joined_at' column to live_session_viewer_resource table")
            
        conn.commit()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    add_joined_at_column()
