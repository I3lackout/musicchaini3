#!/usr/bin/env python3
"""
Database Migration Script
Add missing columns to User table for deletion tracking and email verification
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app
from blockchain_models import db
from sqlalchemy import text

def migrate_user_table():
    """Add missing columns to user table"""
    
    # List of columns to add with their SQL definitions
    migrations = [
        # Account deletion tracking fields
        ("is_deleted", "BOOLEAN DEFAULT FALSE"),
        ("deleted_at", "DATETIME NULL"),
        ("deleted_by_user_id", "BIGINT NULL"),
        ("deletion_info", "JSON NULL"),
        
        # Email verification fields  
        ("email_verified", "BOOLEAN DEFAULT FALSE"),
        ("verification_token", "VARCHAR(256) NULL"),
        ("verification_sent_at", "DATETIME NULL"),
        
        # Session management fields
        ("session_token", "VARCHAR(255) NULL"),
        ("remember_token", "VARCHAR(255) NULL"),
    ]
    
    print("Starting User table migration...")
    
    with app.app_context():
        try:
            # Check if columns already exist and add them if they don't
            for column_name, column_def in migrations:
                try:
                    # Check if column exists
                    result = db.session.execute(text(f"""
                        SELECT COLUMN_NAME 
                        FROM INFORMATION_SCHEMA.COLUMNS 
                        WHERE TABLE_SCHEMA = DATABASE() 
                        AND TABLE_NAME = 'user' 
                        AND COLUMN_NAME = '{column_name}'
                    """))
                    
                    if not result.fetchone():
                        print(f"Adding column: {column_name}")
                        db.session.execute(text(f"""
                            ALTER TABLE user 
                            ADD COLUMN {column_name} {column_def}
                        """))
                        print(f"✅ Added column: {column_name}")
                    else:
                        print(f"⏭️  Column already exists: {column_name}")
                        
                except Exception as e:
                    print(f"❌ Error adding column {column_name}: {e}")
                    continue
            
            # Commit all changes
            db.session.commit()
            print("✅ Migration completed successfully!")
            
            # Verify the columns were added
            print("\n🔍 Verifying columns were added...")
            result = db.session.execute(text("""
                SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = DATABASE() 
                AND TABLE_NAME = 'user' 
                AND COLUMN_NAME IN ('is_deleted', 'deleted_at', 'deleted_by_user_id', 'deletion_info', 
                                  'email_verified', 'verification_token', 'verification_sent_at',
                                  'session_token', 'remember_token')
                ORDER BY COLUMN_NAME
            """))
            
            columns = result.fetchall()
            if columns:
                print("✅ All migration columns verified:")
                for col in columns:
                    print(f"   - {col[0]}: {col[1]} (NULL: {col[2]}, DEFAULT: {col[3]})")
            else:
                print("❌ No migration columns found!")
                
        except Exception as e:
            print(f"❌ Migration failed: {e}")
            db.session.rollback()
            raise

if __name__ == "__main__":
    migrate_user_table()
