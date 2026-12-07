#!/usr/bin/env python3
"""
Database migration script to add missing columns to fix attribute errors
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import TrackBlock, Trade, AdvertisingCampaign, LiveSession

def add_missing_columns():
    """Add missing columns to existing tables"""
    
    with app.app_context():
        print("🔧 Adding missing columns to fix attribute errors...")
        
        # Add block_type column to TrackBlock table
        try:
            with db.engine.connect() as conn:
                conn.execute(db.text("""
                    ALTER TABLE trackblock 
                    ADD COLUMN block_type VARCHAR(10) DEFAULT NULL
                """))
            print("✅ Added block_type column to trackblock table")
        except Exception as e:
            if "Duplicate column name" in str(e):
                print("⚠️  block_type column already exists in trackblock table")
            else:
                print(f"❌ Error adding block_type to trackblock: {e}")
        
        # Add user_id column to trades table
        try:
            with db.engine.connect() as conn:
                conn.execute(db.text("""
                    ALTER TABLE trades 
                    ADD COLUMN user_id BIGINT DEFAULT NULL
                """))
            print("✅ Added user_id column to trades table")
        except Exception as e:
            if "Duplicate column name" in str(e):
                print("⚠️  user_id column already exists in trades table")
            else:
                print(f"❌ Error adding user_id to trades: {e}")
        
        # Add campaign_name column to advertising_campaign table
        try:
            with db.engine.connect() as conn:
                conn.execute(db.text("""
                    ALTER TABLE advertising_campaign 
                    ADD COLUMN campaign_name VARCHAR(120) DEFAULT NULL
                """))
            print("✅ Added campaign_name column to advertising_campaign table")
        except Exception as e:
            if "Duplicate column name" in str(e):
                print("⚠️  campaign_name column already exists in advertising_campaign table")
            else:
                print(f"❌ Error adding campaign_name to advertising_campaign: {e}")
        
        # Add user_id column to live_session table
        try:
            with db.engine.connect() as conn:
                conn.execute(db.text("""
                    ALTER TABLE live_session 
                    ADD COLUMN user_id BIGINT DEFAULT NULL
                """))
            print("✅ Added user_id column to live_session table")
        except Exception as e:
            if "Duplicate column name" in str(e):
                print("⚠️  user_id column already exists in live_session table")
            else:
                print(f"❌ Error adding user_id to live_session: {e}")
        
        # Commit changes
        db.session.commit()
        print("🎉 Database migration completed successfully!")

if __name__ == "__main__":
    add_missing_columns()
