#!/usr/bin/env python3
"""
Migration script to fix I3SubBlock pentablock_id column to be nullable.
This allows I3SubBlocks to be created even when block creation fails.
"""

import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extensions import db
from sqlalchemy import text

def migrate():
    """Make pentablock_id column nullable in i3_subblock table"""
    try:
        print("🔧 Starting I3SubBlock pentablock_id migration...")
        
        # Check current column status
        result = db.session.execute(text("""
            SELECT IS_NULLABLE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_NAME = 'i3_subblock' 
            AND COLUMN_NAME = 'pentablock_id'
        """)).fetchone()
        
        if result and result[0] == 'YES':
            print("✅ pentablock_id is already nullable. No migration needed.")
            return
        
        print(f"📊 Current nullable status: {result[0] if result else 'Unknown'}")
        
        # Alter column to be nullable
        print("🔨 Altering pentablock_id column to be nullable...")
        db.session.execute(text("""
            ALTER TABLE i3_subblock 
            MODIFY COLUMN pentablock_id BIGINT NULL
        """))
        
        db.session.commit()
        print("✅ Migration completed successfully!")
        print("   - pentablock_id column is now nullable")
        print("   - I3SubBlocks can be created without a valid pentablock_id")
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Migration failed: {e}")
        raise

if __name__ == "__main__":
    from app import app
    with app.app_context():
        migrate()
