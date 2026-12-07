#!/usr/bin/env python3
"""
Migration script to increase source_ref_id and recipient_id columns from VARCHAR(100) to VARCHAR(255)
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db

def migrate_itc_source_ref_columns():
    """Increase source_ref_id and recipient_id column size in ITC tables"""
    
    with app.app_context():
        try:
            print("🔄 Starting migration for ITC source_ref_id and recipient_id columns...")
            
            # Alter ITCSourceEntry table
            print("📝 Altering ITCSourceEntry.source_ref_id...")
            db.session.execute(db.text("""
                ALTER TABLE itc_source_entry 
                MODIFY COLUMN source_ref_id VARCHAR(255)
            """))
            print("✅ ITCSourceEntry.source_ref_id updated to VARCHAR(255)")
            
            # Alter ITCAllocationEntry table
            print("📝 Altering ITCAllocationEntry.recipient_id...")
            db.session.execute(db.text("""
                ALTER TABLE itc_allocation_entry 
                MODIFY COLUMN recipient_id VARCHAR(255)
            """))
            print("✅ ITCAllocationEntry.recipient_id updated to VARCHAR(255)")
            
            # Also update proposal_id to be safe
            print("📝 Altering ITCAllocationEntry.proposal_id...")
            db.session.execute(db.text("""
                ALTER TABLE itc_allocation_entry 
                MODIFY COLUMN proposal_id VARCHAR(255)
            """))
            print("✅ ITCAllocationEntry.proposal_id updated to VARCHAR(255)")
            
            # Also update recipient_id to be safe
            print("📝 Altering ITCAllocationEntry.recipient_id...")
            db.session.execute(db.text("""
                ALTER TABLE itc_allocation_entry 
                MODIFY COLUMN recipient_id VARCHAR(255)
            """))
            print("✅ ITCAllocationEntry.recipient_id updated to VARCHAR(255)")
            
            # Also update execution_tx_id to be safe
            print("📝 Altering ITCAllocationEntry.execution_tx_id...")
            db.session.execute(db.text("""
                ALTER TABLE itc_allocation_entry 
                MODIFY COLUMN execution_tx_id VARCHAR(255)
            """))
            print("✅ ITCAllocationEntry.execution_tx_id updated to VARCHAR(255)")
            
            db.session.commit()
            
            print("🎉 ITC migration completed successfully!")
            
        except Exception as e:
            print(f"❌ Migration failed: {e}")
            raise

if __name__ == "__main__":
    migrate_itc_source_ref_columns()
