#!/usr/bin/env python3
"""
Migration script to add mobile phone authentication fields to the user table.
Run this script to add the new columns for phone number verification.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import sqlite3
from sqlalchemy import text

def migrate_phone_fields():
    """Add phone number fields to the user table using SQLite directly."""
    
    # Try multiple possible database paths
    possible_db_paths = [
        '/home/michael/MusicChain-iThree/musicchaini3/instance/musicchain.db',
        '/root/MusicChain-iThree/musicchaini3/instance/musicchain.db',
        './instance/musicchain.db',
        './musicchain.db',
        '/root/MusicChain-iThree/musicchaini3/instance/MusicChainDatabase.db',
    ]
    
    db_path = None
    for path in possible_db_paths:
        if os.path.exists(path):
            db_path = path
            print(f"Found database at: {db_path}")
            break
    
    if not db_path:
        print("Database not found in any of the expected locations:")
        for path in possible_db_paths:
            print(f"  - {path}")
        print("Please update the db_path in this script to match your database location.")
        return
    
    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get existing columns
    cursor.execute("PRAGMA table_info(user)")
    existing_columns = [row[1] for row in cursor.fetchall()]
    
    print(f"Existing columns in user table: {existing_columns}")
    
    # Define new columns with their SQL definitions
    new_columns = [
        ('phone_number', 'VARCHAR(20)'),
        ('phone_verified', 'BOOLEAN DEFAULT 0'),
        ('phone_verification_code', 'VARCHAR(6)'),
        ('phone_verification_sent_at', 'DATETIME'),
        ('phone_verification_expires_at', 'DATETIME')
    ]
    
    columns_to_add = []
    for col_name, col_def in new_columns:
        if col_name not in existing_columns:
            columns_to_add.append((col_name, col_def))
            print(f"Column '{col_name}' will be added")
        else:
            print(f"Column '{col_name}' already exists")
    
    if not columns_to_add:
        print("No new columns to add. Migration complete.")
        conn.close()
        return
    
    # Add new columns one by one
    for col_name, col_def in columns_to_add:
        try:
            if col_name == 'phone_number':
                # For SQLite, we can't add UNIQUE constraint directly with ALTER TABLE
                # We'll add the column first, then create a unique index
                cursor.execute(f"ALTER TABLE user ADD COLUMN {col_name} {col_def}")
                print(f"Added column: {col_name}")
                # Create unique index
                cursor.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS ix_user_{col_name} ON user ({col_name})")
                print(f"Created unique index for: {col_name}")
            else:
                cursor.execute(f"ALTER TABLE user ADD COLUMN {col_name} {col_def}")
                print(f"Added column: {col_name}")
            conn.commit()
        except Exception as e:
            print(f"Error adding column {col_name}: {e}")
            conn.rollback()
    
    conn.close()
    print("\nMigration completed successfully!")
    print("New phone authentication fields have been added to the user table.")

if __name__ == '__main__':
    print("Starting migration for phone authentication fields...")
    migrate_phone_fields()
