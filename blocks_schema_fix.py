#!/usr/bin/env python3
"""
Fix missing columns in blocks table
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def fix_blocks_schema():
    """Add missing columns to blocks table"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 MusicChain Blocks Schema Fix")
        print("=" * 50)
        
        # Check blocks table columns
        blocks_columns = [col['name'] for col in inspector.get_columns('blocks')]
        print(f"📋 Current blocks table columns: {len(blocks_columns)} columns")
        print(f"📋 Current columns: {blocks_columns}")
        
        # Missing columns that need to be added
        missing_columns = [
            ('pentablock_type', 'VARCHAR(50)'),
            ('is_pentablock', 'BOOLEAN'),
            ('miner_address', 'VARCHAR(255)'),
            ('sub_blocks', 'TEXT'),
            ('session_id', 'INTEGER'),
            ('committed_playtime', 'INTEGER'),
            ('playtime_contributed', 'INTEGER'),
            ('playtime_rounded', 'INTEGER'),
            ('is_phantom', 'BOOLEAN'),
            ('repaired', 'BOOLEAN'),
            ('creator_id', 'INTEGER')
        ]
        
        # Filter to only missing columns
        actually_missing = [(name, col_type) for name, col_type in missing_columns if name not in blocks_columns]
        
        print(f"🔍 Missing columns to add: {len(actually_missing)}")
        for name, col_type in actually_missing:
            print(f"  - {name}: {col_type}")
        
        # Add missing columns
        success_count = 0
        for column_name, column_type in actually_missing:
            try:
                alter_sql = f"ALTER TABLE blocks ADD COLUMN {column_name} {column_type}"
                with engine.begin() as conn:
                    conn.execute(text(alter_sql))
                print(f"  ✅ Added column: {column_name}")
                success_count += 1
            except Exception as e:
                print(f"  ❌ Failed to add {column_name}: {e}")
        
        print(f"\n📊 Blocks schema fix completed!")
        print(f"  ✅ Successfully added: {success_count}/{len(actually_missing)} columns")
        
        if success_count == len(actually_missing):
            print("  🎉 ALL missing columns added successfully!")
            print("🚀 Try running: flask run --debug")
        else:
            print("  ⚠️ Some columns failed to add")

if __name__ == "__main__":
    fix_blocks_schema()
