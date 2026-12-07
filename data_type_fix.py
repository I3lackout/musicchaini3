#!/usr/bin/env python3
"""
Fix data type issues for pending_playtimes column
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import text

def fix_data_types():
    """Fix data type issues"""
    
    with app.app_context():
        engine = db.engine
        
        print("🔧 Data Type Fix")
        print("=" * 50)
        
        try:
            # Change pending_playtimes from INTEGER to TEXT to accept JSON strings
            alter_sql = "ALTER TABLE track MODIFY COLUMN pending_playtimes TEXT"
            with engine.begin() as conn:
                conn.execute(text(alter_sql))
            print("  ✅ Changed pending_playtimes to TEXT type")
            
            # Fix any existing data that might be invalid
            update_sql = "UPDATE track SET pending_playtimes = '[]' WHERE pending_playtimes IS NULL OR pending_playtimes = ''"
            with engine.begin() as conn:
                conn.execute(text(update_sql))
            print("  ✅ Fixed existing pending_playtimes data")
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
        
        print("\n🎉 Data type fix completed!")
        print("🚀 Try uploading a track now!")

if __name__ == "__main__":
    fix_data_types()
