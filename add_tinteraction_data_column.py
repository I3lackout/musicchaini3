#!/usr/bin/env python3
"""
Add 'data' column to t_interaction table.
This script adds a JSON column to store interaction data (resource deltas, etc.)
"""

import sys
import os
import pymysql
from sqlalchemy import create_engine, text

# Direct MySQL connection (use localhost when running on the remote server)
db_uri = 'mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase'

def add_tinteraction_data_column():
    """Add 'data' column to t_interaction table"""
    
    print("🔍 Checking t_interaction table structure...")
    
    try:
        # Create engine
        engine = create_engine(db_uri)
        
        with engine.connect() as conn:
            # Check if column already exists
            check_column = text("""
                SELECT COUNT(*) as count
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = 'MusicChainDatabase'
                AND TABLE_NAME = 't_interaction'
                AND COLUMN_NAME = 'data'
            """)
            
            result = conn.execute(check_column).fetchone()
            
            if result.count > 0:
                print("✅ 'data' column already exists in t_interaction table")
                return
            
            print("📝 Adding 'data' column to t_interaction table...")
            
            # Add the column
            add_column = text("""
                ALTER TABLE t_interaction
                ADD COLUMN data JSON NULL DEFAULT NULL
            """)
            
            conn.execute(add_column)
            conn.commit()
            
            print("✅ 'data' column added successfully to t_interaction table")
            
            # Verify the column was added
            verify_result = conn.execute(check_column).fetchone()
            if verify_result.count > 0:
                print("✅ Verification successful: 'data' column exists")
            else:
                print("❌ Verification failed: 'data' column not found")
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return

if __name__ == "__main__":
    add_tinteraction_data_column()
