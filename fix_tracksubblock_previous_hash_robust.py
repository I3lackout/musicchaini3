#!/usr/bin/env python3
"""
Robust migration: Add previous_hash column to tracksubblock table
This script will add the column if it doesn't exist, using the same database config as app.py
"""

import os
import sys
from sqlalchemy import create_engine, text, inspect

# Use the same database configuration as app.py
preferred_db = os.getenv("DATABASE_URL", 'mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase')

print("=" * 60)
print("ROBUST MIGRATION: Add previous_hash to tracksubblock")
print("=" * 60)
print(f"Database: {preferred_db}")

try:
    engine = create_engine(preferred_db, pool_pre_ping=True)
    
    with engine.begin() as conn:
        inspector = inspect(engine)
        columns = [col['name'] for col in inspector.get_columns('tracksubblock')]
        
        print(f"\nCurrent columns in tracksubblock table: {columns}")
        
        if 'previous_hash' in columns:
            print("✅ Column 'previous_hash' already exists in tracksubblock table")
        else:
            print("⚠️ Column 'previous_hash' NOT found, adding it now...")
            
            # Add the column
            ddl = "ALTER TABLE tracksubblock ADD COLUMN previous_hash VARCHAR(256) NULL"
            conn.execute(text(ddl))
            
            print("✅ Column 'previous_hash' added successfully to tracksubblock table")
            
            # Verify the column was added
            inspector = inspect(engine)
            columns = [col['name'] for col in inspector.get_columns('tracksubblock')]
            print(f"Updated columns: {columns}")
            
            if 'previous_hash' in columns:
                print("✅ Verification successful: column 'previous_hash' now exists")
            else:
                print("❌ Verification failed: column 'previous_hash' still not found")
                sys.exit(1)
    
    print("\n" + "=" * 60)
    print("✅ MIGRATION COMPLETED SUCCESSFULLY")
    print("=" * 60)
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
