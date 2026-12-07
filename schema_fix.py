#!/usr/bin/env python3
"""
Fix missing columns in MusicChain tables
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def fix_schema():
    """Add missing columns to existing tables"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 MusicChain Schema Fix")
        print("=" * 50)
        
        # Check track table columns
        track_columns = [col['name'] for col in inspector.get_columns('track')]
        print(f"📋 Current track table columns: {len(track_columns)} columns")
        
        # Missing columns that need to be added
        missing_columns = []
        
        if 'artist_id' not in track_columns:
            missing_columns.append(('artist_id', 'INTEGER'))
        
        if 'chain_head_id' not in track_columns:
            missing_columns.append(('chain_head_id', 'BIGINT'))
        
        if 'membership_id' not in track_columns:
            missing_columns.append(('membership_id', 'INTEGER'))
        
        print(f"🔍 Missing columns found: {len(missing_columns)}")
        
        # Add missing columns
        for column_name, column_type in missing_columns:
            try:
                alter_sql = f"ALTER TABLE track ADD COLUMN {column_name} {column_type}"
                with engine.begin() as conn:
                    conn.execute(text(alter_sql))
                print(f"  ✅ Added column: {column_name}")
            except Exception as e:
                print(f"  ❌ Failed to add {column_name}: {e}")
        
        # Check artist table
        try:
            if 'artist' in inspector.get_table_names():
                artist_columns = [col['name'] for col in inspector.get_columns('artist')]
                print(f"📋 Artist table exists with {len(artist_columns)} columns")
            else:
                # Create artist table
                create_artist_sql = """
                    CREATE TABLE artist (
                        id INTEGER NOT NULL AUTO_INCREMENT,
                        user_id INTEGER NOT NULL,
                        artistname VARCHAR(255),
                        bio TEXT,
                        image_filename VARCHAR(255),
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY (id),
                        FOREIGN KEY (user_id) REFERENCES user (id)
                    )
                """
                with engine.begin() as conn:
                    conn.execute(text(create_artist_sql))
                print("  ✅ Created artist table")
        except Exception as e:
            print(f"  ❌ Artist table issue: {e}")
        
        # Create default artist if none exists
        try:
            from app import User, Artist
            with app.app_context():
                # Check if any artists exist
                artist_count = Artist.query.count()
                if artist_count == 0:
                    # Create default artist
                    default_user = User.query.first()
                    if default_user:
                        default_artist = Artist(
                            user_id=default_user.id,
                            artistname="Default Artist",
                            bio="Default artist for MusicChain"
                        )
                        db.session.add(default_artist)
                        db.session.commit()
                        print("  ✅ Created default artist")
                    else:
                        print("  ⚠️ No users found to create default artist")
                else:
                    print(f"  ✅ Found {artist_count} existing artists")
        except Exception as e:
            print(f"  ❌ Default artist creation failed: {e}")
        
        print(f"\n🎯 Schema fix completed!")
        print("🚀 Try running: flask run --debug")

if __name__ == "__main__":
    fix_schema()
