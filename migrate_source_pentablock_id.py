#!/usr/bin/env python3
"""
Migration script to increase source_pentablock_id column size from VARCHAR(128) to VARCHAR(1024)
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db

def migrate_source_pentablock_id():
    """Increase source_pentablock_id column size in both i3_subblock and itc_subblock tables"""
    
    with app.app_context():
        try:
            print("🔄 Starting migration for source_pentablock_id columns...")
            
            # Alter i3_subblock table
            print("📝 Altering i3_subblock.source_pentablock_id...")
            db.session.execute(db.text("""
                ALTER TABLE i3_subblock 
                MODIFY COLUMN source_pentablock_id VARCHAR(1024)
            """))
            print("✅ i3_subblock.source_pentablock_id updated to VARCHAR(1024)")
            
            # Alter itc_subblock table
            print("📝 Altering itc_subblock.source_pentablock_id...")
            db.session.execute(db.text("""
                ALTER TABLE itc_subblock 
                MODIFY COLUMN source_pentablock_id VARCHAR(1024)
            """))
            print("✅ itc_subblock.source_pentablock_id updated to VARCHAR(1024)")
            
            db.session.commit()
            
            print("🎉 Migration completed successfully!")
            
        except Exception as e:
            print(f"❌ Migration failed: {e}")
            raise

if __name__ == "__main__":
    migrate_source_pentablock_id()
