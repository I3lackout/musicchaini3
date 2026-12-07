#!/usr/bin/env python3
"""
Database migration script to add missing columns to trackblock table
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from sqlalchemy import text

def add_trackblock_columns():
    """Add missing columns to trackblock table"""
    
    with app.app_context():
        print("🔧 Adding missing columns to trackblock table...")
        
        # Columns that need to be added based on the model definition
        columns_to_add = [
            ("boost_count", "INTEGER DEFAULT 0"),
            ("track_followers_count", "INTEGER DEFAULT 0"),
            ("downloads_count", "INTEGER DEFAULT 0"),
            ("comment_count", "INTEGER DEFAULT 0"),
            ("likes", "INTEGER DEFAULT 0"),
            ("boosts", "INTEGER DEFAULT 0"),
            ("track_follows", "INTEGER DEFAULT 0"),
            ("downloads", "INTEGER DEFAULT 0"),
            ("comments", "INTEGER DEFAULT 0"),
            ("mccc", "FLOAT DEFAULT 0.0"),
            ("fuel", "FLOAT DEFAULT 0.0"),
            ("gas", "FLOAT DEFAULT 0.0"),
            ("roi", "FLOAT DEFAULT 0.0"),
            ("progression_json", "JSON"),
            ("attraction_score", "FLOAT DEFAULT 0.0"),
            ("total_mccc", "FLOAT DEFAULT 0.0"),
            ("total_fuel", "FLOAT DEFAULT 0.0"),
            ("total_gas", "FLOAT DEFAULT 0.0"),
            ("confirmation_hash", "VARCHAR(64)"),
            ("previous_confirmation_hash", "VARCHAR(64)"),
            ("data", "JSON"),
            ("type", "VARCHAR(10)"),
            ("block_type", "VARCHAR(10)")
        ]
        
        for column_name, column_def in columns_to_add:
            try:
                with db.engine.connect() as conn:
                    conn.execute(text(f"""
                        ALTER TABLE trackblock 
                        ADD COLUMN {column_name} {column_def}
                    """))
                print(f"✅ Added {column_name} column to trackblock table")
            except Exception as e:
                if "Duplicate column name" in str(e) or "already exists" in str(e):
                    print(f"⚠️  {column_name} column already exists in trackblock table")
                else:
                    print(f"❌ Error adding {column_name} to trackblock: {e}")
        
        print("🎉 Trackblock table migration completed successfully!")

if __name__ == "__main__":
    add_trackblock_columns()
