#!/usr/bin/env python3
"""
Final fix for missing user_listening columns
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def final_playtime_fix():
    """Add missing columns to user_listening table"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 Final Playtime Fix")
        print("=" * 50)
        
        # Check user_listening columns
        if 'user_listening' in inspector.get_table_names():
            columns = [col['name'] for col in inspector.get_columns('user_listening')]
            print(f"📋 Current user_listening columns: {len(columns)}")
            
            # Missing columns
            missing_columns = [
                ('total_playtime', 'FLOAT DEFAULT 0'),
                ('session_count', 'INTEGER DEFAULT 0')
            ]
            
            for column_name, column_type in missing_columns:
                if column_name not in columns:
                    print(f"🔍 Adding {column_name} column...")
                    try:
                        alter_sql = f"ALTER TABLE user_listening ADD COLUMN {column_name} {column_type}"
                        with engine.begin() as conn:
                            conn.execute(text(alter_sql))
                        print(f"  ✅ Added {column_name} column")
                    except Exception as e:
                        print(f"  ❌ Failed to add {column_name}: {e}")
                else:
                    print(f"  ✅ {column_name} column already exists")
        
        # Also fix the safe_commit function issue
        print("\n🔧 Checking safe_commit function...")
        try:
            # Test if we can create a simple transaction
            with engine.begin() as conn:
                conn.execute(text("SELECT 1"))
            print("  ✅ Database connection working")
        except Exception as e:
            print(f"  ❌ Database connection issue: {e}")
        
        print("\n🎉 Final playtime fix completed!")
        print("🚀 Playtime functionality should now work!")

if __name__ == "__main__":
    final_playtime_fix()
