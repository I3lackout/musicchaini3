#!/usr/bin/env python3
"""
Complete schema fix for MusicChain track table
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def complete_schema_fix():
    """Add ALL missing columns to track table"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 Complete MusicChain Schema Fix")
        print("=" * 50)
        
        # Check track table columns
        track_columns = [col['name'] for col in inspector.get_columns('track')]
        print(f"📋 Current track table columns: {len(track_columns)} columns")
        print(f"📋 Current columns: {track_columns}")
        
        # ALL missing columns that need to be added
        missing_columns = [
            ('artist_id', 'INTEGER'),
            ('chain_head_id', 'BIGINT'),
            ('membership_id', 'INTEGER'),
            ('start_time', 'DATETIME'),
            ('current_playtime', 'INTEGER'),
            ('last_saved_playtime', 'INTEGER'),
            ('pending_playtimes', 'INTEGER'),
            ('general_playtime', 'INTEGER'),
            ('end_time', 'DATETIME'),
            ('is_playing', 'BOOLEAN'),
            ('time_difference', 'INTEGER'),
            ('status', 'VARCHAR(50)'),
            ('listened_by', 'TEXT'),
            ('user_given_total_listenings', 'INTEGER'),
            ('timestamp', 'DATETIME'),
            ('type', 'VARCHAR(50)'),
            ('stored_mccc', 'NUMERIC(20, 9)'),
            ('track_coin_cap', 'NUMERIC(20, 9)'),
            ('last_coin_gen', 'DATETIME'),
            ('last_generated', 'DATETIME'),
            ('days_since_last_claim', 'INTEGER'),
            ('mccc', 'NUMERIC(20, 9)'),
            ('fuel', 'NUMERIC(20, 9)'),
            ('gas', 'NUMERIC(20, 9)'),
            ('progression_json', 'JSON'),
            ('attraction_score', 'NUMERIC(10, 2)'),
            ('roi', 'NUMERIC(10, 2)'),
            ('fuel_cost', 'NUMERIC(20, 9)'),
            ('gas_cost', 'NUMERIC(20, 9)'),
            ('track_type', 'VARCHAR(50)'),
            ('total_given_playtime', 'INTEGER'),
            ('total_received_playtime', 'INTEGER'),
            ('total_given_listenings', 'INTEGER'),
            ('total_received_listenings', 'INTEGER'),
            ('track_followers_count', 'INTEGER'),
            ('comment_count', 'INTEGER'),
            ('trackname', 'VARCHAR(255)'),
            ('title', 'VARCHAR(255)'),
            ('track_image_filename', 'VARCHAR(255)'),
            ('waveform_image_filename', 'VARCHAR(255)'),
            ('background_image_filename', 'VARCHAR(255)'),
            ('video_filename', 'VARCHAR(255)'),
            ('upload_count', 'INTEGER'),
            ('genre', 'VARCHAR(100)'),
            ('downloads_count', 'INTEGER'),
            ('like_count', 'INTEGER'),
            ('repost_count', 'INTEGER')
        ]
        
        # Filter to only missing columns
        actually_missing = [(name, col_type) for name, col_type in missing_columns if name not in track_columns]
        
        print(f"🔍 Missing columns to add: {len(actually_missing)}")
        for name, col_type in actually_missing:
            print(f"  - {name}: {col_type}")
        
        # Add missing columns
        success_count = 0
        for column_name, column_type in actually_missing:
            try:
                alter_sql = f"ALTER TABLE track ADD COLUMN {column_name} {column_type}"
                with engine.begin() as conn:
                    conn.execute(text(alter_sql))
                print(f"  ✅ Added column: {column_name}")
                success_count += 1
            except Exception as e:
                print(f"  ❌ Failed to add {column_name}: {e}")
        
        print(f"\n📊 Schema fix completed!")
        print(f"  ✅ Successfully added: {success_count}/{len(actually_missing)} columns")
        
        if success_count == len(actually_missing):
            print("  🎉 ALL missing columns added successfully!")
            print("🚀 Try running: flask run --debug")
        else:
            print("  ⚠️ Some columns failed to add")

if __name__ == "__main__":
    complete_schema_fix()
