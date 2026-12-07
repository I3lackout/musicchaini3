#!/usr/bin/env python3
"""
Quick fix for track_follower and track_following table schema issues
"""
import sqlite3
from datetime import datetime

def fix_track_tables():
    """Fix track_follower and track_following tables"""
    
    db_path = "musicchain.db"
    
    print("🔧 QUICK FIX FOR TRACK FOLLOWER TABLES")
    print("=" * 50)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Get default track ID
        cursor.execute("SELECT id FROM track WHERE title = 'Must Go On' LIMIT 1")
        default_track = cursor.fetchone()
        default_track_id = default_track[0] if default_track else 1
        
        print(f"🎵 Using default track ID: {default_track_id} ('Must Go On')")
        
        # Fix track_follower table
        print("🔧 Fixing track_follower table...")
        cursor.executescript(f"""
        BEGIN TRANSACTION;
        CREATE TABLE track_follower_new AS SELECT * FROM track_follower;
        DROP TABLE track_follower;
        CREATE TABLE track_follower (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            track_id BIGINT NOT NULL, 
            track_follower_count INTEGER DEFAULT 0, 
            last_track_follower DATETIME, 
            user_id INTEGER NOT NULL, 
            follower_id BIGINT NOT NULL, 
            followed_id BIGINT NOT NULL, 
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, 
            action VARCHAR(50) DEFAULT 'follow', 
            count INTEGER DEFAULT 1
        );
        INSERT INTO track_follower (id, track_id, user_id, follower_id, followed_id, timestamp) 
        SELECT id, COALESCE(track_id, {default_track_id}), user_id, user_id, user_id, timestamp FROM track_follower_new;
        DROP TABLE track_follower_new;
        COMMIT;
        """)
        print("✅ track_follower table fixed!")
        
        # Fix track_following table
        print("🔧 Fixing track_following table...")
        cursor.executescript(f"""
        BEGIN TRANSACTION;
        CREATE TABLE track_following_new AS SELECT * FROM track_following;
        DROP TABLE track_following;
        CREATE TABLE track_following (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            user_id INTEGER NOT NULL, 
            track_id BIGINT NOT NULL, 
            follower_id BIGINT NOT NULL, 
            following_id BIGINT NOT NULL, 
            followed_id BIGINT NOT NULL, 
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, 
            action VARCHAR(50) DEFAULT 'like'
        );
        INSERT INTO track_following (id, user_id, track_id, follower_id, following_id, followed_id, timestamp) 
        SELECT id, user_id, COALESCE(track_id, {default_track_id}), user_id, user_id, user_id, timestamp FROM track_following_new;
        DROP TABLE track_following_new;
        COMMIT;
        """)
        print("✅ track_following table fixed!")
        
        print("\n🎉 Track follower tables fixed successfully!")
        print("💡 The 'no such column: track_follower.follower_id' error should be resolved!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    fix_track_tables()
