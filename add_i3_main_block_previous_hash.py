#!/usr/bin/env python3
"""
Migration script to add previous_hash column to i3_main_block table
"""
import pymysql
import sys
from datetime import datetime

# Database configuration (from app config)
DB_CONFIG = {
    'host': 'localhost',
    'user': 'MusicChainiThreeUser',
    'password': 'TestZ123',
    'database': 'MusicChainDatabase'
}

def add_previous_hash_column():
    """Add previous_hash column to i3_main_block table"""
    try:
        connection = pymysql.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        # Check if column already exists
        check_column_sql = """
        SELECT COUNT(*) 
        FROM INFORMATION_SCHEMA.COLUMNS 
        WHERE TABLE_SCHEMA = %s 
        AND TABLE_NAME = 'i3_main_block' 
        AND COLUMN_NAME = 'previous_hash'
        """
        cursor.execute(check_column_sql, (DB_CONFIG['database'],))
        column_exists = cursor.fetchone()[0]
        
        if column_exists > 0:
            print("✅ Column 'previous_hash' already exists in i3_main_block table")
            return True
        
        # Add the column
        alter_sql = """
        ALTER TABLE i3_main_block 
        ADD COLUMN previous_hash VARCHAR(255) NULL
        """
        cursor.execute(alter_sql)
        connection.commit()
        
        print(f"✅ Successfully added 'previous_hash' column to i3_main_block table at {datetime.now()}")
        
        # Verify the column was added
        cursor.execute(check_column_sql, (DB_CONFIG['database'],))
        column_exists = cursor.fetchone()[0]
        if column_exists > 0:
            print("✅ Verification successful: column exists")
        else:
            print("❌ Verification failed: column not found")
            return False
        
        cursor.close()
        connection.close()
        return True
        
    except Exception as e:
        print(f"❌ Error adding previous_hash column: {e}")
        if 'connection' in locals():
            connection.rollback()
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("Migration: Add previous_hash column to i3_main_block table")
    print("=" * 60)
    
    success = add_previous_hash_column()
    
    if success:
        print("\n✅ Migration completed successfully")
        sys.exit(0)
    else:
        print("\n❌ Migration failed")
        sys.exit(1)
