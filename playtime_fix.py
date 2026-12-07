#!/usr/bin/env python3
"""
Fix missing UserListening table for playtime tracking
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def fix_playtime_tables():
    """Create missing tables for playtime tracking"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 Playtime Tables Fix")
        print("=" * 50)
        
        # Check existing tables
        tables = inspector.get_table_names()
        print(f"📋 Current tables: {len(tables)}")
        
        # Check for user_listening table
        if 'user_listening' not in tables:
            print("🔍 Creating user_listening table...")
            create_sql = """
            CREATE TABLE user_listening (
                id INTEGER AUTO_INCREMENT PRIMARY KEY,
                track_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                last_listen_at DATETIME,
                total_playtime FLOAT DEFAULT 0,
                session_count INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_track_user (track_id, user_id),
                INDEX idx_user (user_id),
                INDEX idx_track (track_id)
            )
            """
            try:
                with engine.begin() as conn:
                    conn.execute(text(create_sql))
                print("  ✅ Created user_listening table")
            except Exception as e:
                print(f"  ❌ Failed to create user_listening: {e}")
        else:
            print("  ✅ user_listening table already exists")
        
        # Check for other missing tables that might be needed
        missing_tables = [
            ('user_like', """
                CREATE TABLE user_like (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('user_repost', """
                CREATE TABLE user_repost (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('track_follower', """
                CREATE TABLE track_follower (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('downloadings', """
                CREATE TABLE downloadings (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """),
            ('commentings', """
                CREATE TABLE commentings (
                    id INTEGER AUTO_INCREMENT PRIMARY KEY,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    content TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_track_user (track_id, user_id)
                )
            """)
        ]
        
        for table_name, create_sql in missing_tables:
            if table_name not in tables:
                print(f"🔍 Creating {table_name} table...")
                try:
                    with engine.begin() as conn:
                        conn.execute(text(create_sql))
                    print(f"  ✅ Created {table_name} table")
                except Exception as e:
                    print(f"  ❌ Failed to create {table_name}: {e}")
            else:
                print(f"  ✅ {table_name} table already exists")
        
        print(f"\n🎉 Playtime tables fix completed!")
        print("🚀 Try playing tracks now!")

if __name__ == "__main__":
    fix_playtime_tables()
