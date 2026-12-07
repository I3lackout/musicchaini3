#!/usr/bin/env python3
"""
Database migration script to add missing columns to advertising_campaign table
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from sqlalchemy import text

def add_advertising_columns():
    """Add missing columns to advertising_campaign table"""
    
    with app.app_context():
        print("🔧 Adding missing columns to advertising_campaign table...")
        
        # Columns that need to be added based on model definition
        columns_to_add = [
            ("is_active", "BOOLEAN DEFAULT TRUE"),
            ("region_target", "VARCHAR(50)"),
            ("genre_target", "VARCHAR(50)"),
            ("emoji", "VARCHAR(10) DEFAULT '📢'"),
            ("reward_mode", "VARCHAR(32) DEFAULT 'mccc'"),
            ("total_seconds_viewed", "FLOAT DEFAULT 0.0"),
            ("total_reward_mccc", "FLOAT DEFAULT 0.0"),
            ("total_reward_fuel", "FLOAT DEFAULT 0.0"),
            ("total_reward_gas", "FLOAT DEFAULT 0.0"),
            ("total_aia_points", "FLOAT DEFAULT 0.0"),
            ("poster_image_url", "VARCHAR(255)"),
            ("audio_background_url", "VARCHAR(255)"),
            ("ad_genre", "VARCHAR(80)"),
            ("ad_subgenre", "VARCHAR(120)")
        ]
        
        for column_name, column_def in columns_to_add:
            try:
                with db.engine.connect() as conn:
                    conn.execute(text(f"""
                        ALTER TABLE advertising_campaign 
                        ADD COLUMN {column_name} {column_def}
                    """))
                print(f"✅ Added {column_name} column to advertising_campaign table")
            except Exception as e:
                if "Duplicate column name" in str(e) or "already exists" in str(e):
                    print(f"⚠️  {column_name} column already exists in advertising_campaign table")
                else:
                    print(f"❌ Error adding {column_name} to advertising_campaign: {e}")
        
        print("🎉 Advertising campaign table migration completed successfully!")

if __name__ == "__main__":
    add_advertising_columns()
