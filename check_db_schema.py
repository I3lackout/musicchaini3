#!/usr/bin/env python3
"""
Database schema diagnostic script
"""
import sqlite3
import os

def check_track_schema():
    # Try different possible database locations
    db_paths = [
        'musicchain.db',
        '../musicchain.db',
        '/root/MusicChain-iThree/musicchain.db'
    ]
    
    db_path = None
    for path in db_paths:
        if os.path.exists(path):
            db_path = path
            break
    
    if not db_path:
        print("❌ Database file not found")
        return
    
    print(f"🔍 Using database: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Get track table schema
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='track'")
        schema = cursor.fetchone()
        
        if schema:
            print("📋 Track table schema:")
            print(schema[0])
        else:
            print("❌ Track table not found")
        
        # Check if track table exists and get column info
        try:
            cursor.execute("PRAGMA table_info(track)")
            columns = cursor.fetchall()
            print("\n📊 Track table columns:")
            for col in columns:
                print(f"  {col[1]}: {col[2]} (nullable: {not col[3]}, pk: {col[5]})")
        except Exception as e:
            print(f"❌ Error getting column info: {e}")
        
        # Try to insert a test record
        print("\n🧪 Testing insert...")
        try:
            cursor.execute("""
                INSERT INTO track (
                    user_id, artist_id, artistname, trackname, title, 
                    audio_filename, genre, description, type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (1, 1, 'Test Artist', 'Test Track', 'Test Title', 'test.mp3', 'Test', 'Test', 'song'))
            
            cursor.execute("SELECT last_insert_rowid()")
            track_id = cursor.fetchone()[0]
            print(f"✅ Successfully inserted test track with ID: {track_id}")
            
            # Clean up
            cursor.execute("DELETE FROM track WHERE id = ?", (track_id,))
            conn.commit()
            
        except Exception as e:
            print(f"❌ Insert test failed: {e}")
            conn.rollback()
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Database connection error: {e}")

if __name__ == "__main__":
    check_track_schema()
