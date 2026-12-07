#!/usr/bin/env python3
"""
Database migration script to rename 'active' column to 'is_active' in advertising_campaign table
"""

import sys
import os

# Add the project directory to Python path
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import AdvertisingCampaign

def migrate_advertising_campaign_column():
    """Rename active column to is_active in advertising_campaign table"""
    
    with app.app_context():
        try:
            # Check if the column exists and needs to be renamed
            inspector = db.inspect(db.engine)
            columns = inspector.get_columns('advertising_campaign')
            column_names = [col['name'] for col in columns]
            
            print("Current columns in advertising_campaign:", column_names)
            
            if 'active' in column_names and 'is_active' not in column_names:
                print("Renaming 'active' column to 'is_active'...")
                
                # SQL to rename the column
                sql = "ALTER TABLE advertising_campaign CHANGE COLUMN active is_active BOOLEAN DEFAULT TRUE NOT NULL"
                db.engine.execute(sql)
                
                print("✅ Column renamed successfully!")
                
            elif 'is_active' in column_names:
                print("✅ 'is_active' column already exists!")
                
            else:
                print("❌ Neither 'active' nor 'is_active' column found!")
                return False
                
            # Verify the change
            columns_after = inspector.get_columns('advertising_campaign')
            column_names_after = [col['name'] for col in columns_after]
            print("Columns after migration:", column_names_after)
            
            return True
            
        except Exception as e:
            print(f"❌ Error during migration: {e}")
            return False

if __name__ == "__main__":
    print("Starting advertising_campaign column migration...")
    success = migrate_advertising_campaign_column()
    
    if success:
        print("🎉 Migration completed successfully!")
    else:
        print("💥 Migration failed!")
        sys.exit(1)
