#!/usr/bin/env python3
"""
Database migration script to increase source_pentablock_id column size
from VARCHAR(1024) to VARCHAR(8192) to handle long comma-separated ID lists.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from sqlalchemy import text

def migrate_source_pentablock_id_columns():
    """Increase source_pentablock_id column size in both i3_subblock and itc_subblock tables"""
    
    with app.app_context():
        try:
            print("Starting migration of source_pentablock_id columns...")
            
            # Increase column size for i3_subblock table
            print("Altering i3_subblock.source_pentablock_id column...")
            db.session.execute(text("""
                ALTER TABLE i3_subblock 
                MODIFY COLUMN source_pentablock_id VARCHAR(8192)
            """))
            
            # Increase column size for itc_subblock table  
            print("Altering itc_subblock.source_pentablock_id column...")
            db.session.execute(text("""
                ALTER TABLE itc_subblock 
                MODIFY COLUMN source_pentablock_id VARCHAR(8192)
            """))
            
            db.session.commit()
            print("Successfully migrated source_pentablock_id columns to VARCHAR(8192)")
            
        except Exception as e:
            print(f"Error during migration: {e}")
            db.session.rollback()
            raise

if __name__ == "__main__":
    migrate_source_pentablock_id_columns()
