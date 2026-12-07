#!/usr/bin/env python3
"""
Fix Live Session Table - Add missing created_at column to production database
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
import traceback

def fix_live_session_table():
    """Add missing created_at column to live_session table"""
    with app.app_context():
        print("🔧 Fixing Live Session Table Schema...")
        
        try:
            # Check if column exists
            result = db.session.execute(text("""
                SELECT COLUMN_NAME 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = DATABASE() 
                AND TABLE_NAME = 'live_session' 
                AND COLUMN_NAME = 'created_at'
            """))
            
            column_exists = result.fetchone() is not None
            
            if column_exists:
                print("✅ Column 'created_at' already exists in live_session table")
                return True
            
            print("📋 Adding missing 'created_at' column to live_session table...")
            
            # Add the missing column
            db.session.execute(text("""
                ALTER TABLE live_session 
                ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            """))
            
            db.session.commit()
            print("✅ Added 'created_at' column to live_session table successfully")
            
            # Verify the column was added
            result = db.session.execute(text("""
                DESCRIBE live_session
            """))
            
            columns = [row[0] for row in result.fetchall()]
            if 'created_at' in columns:
                print("✅ Column verification successful")
                return True
            else:
                print("❌ Column verification failed")
                return False
                
        except Exception as e:
            print(f"❌ Error fixing live session table: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Execute live session table fix"""
    print("🚀 LIVE SESSION TABLE SCHEMA FIX")
    print("=" * 60)
    
    success = fix_live_session_table()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 LIVE SESSION TABLE SCHEMA FIX COMPLETE!")
        print("🔄 Live session functionality should now work!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 60)

if __name__ == "__main__":
    main()
