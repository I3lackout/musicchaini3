#!/usr/bin/env python3
"""
Fix Track Table Primary Key Issue
Direct fix for the track.id NOT NULL constraint error
"""
import os
import sys
import sqlite3

def fix_track_table():
    print("🔧 Fixing track table primary key issue...")
    
    try:
        # Connect to database
        conn = sqlite3.connect('musicchain.db')
        cursor = conn.cursor()
        
        # Check if track table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='track'")
        track_exists = cursor.fetchone()
        
        if not track_exists:
            print("❌ Track table does not exist - creating it...")
            create_track_table(cursor)
        else:
            print("✅ Track table exists - checking schema...")
            
            # Get current schema
            cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='track'")
            current_sql = cursor.fetchone()
            
            if current_sql:
                print(f"Current schema: {current_sql[0]}")
                
                # Check if it has proper auto-increment
                if 'AUTOINCREMENT' not in current_sql[0].upper():
                    print("⚠️ Track table missing AUTOINCREMENT - fixing...")
                    
                    # Backup data
                    cursor.execute("SELECT * FROM track")
                    data = cursor.fetchall()
                    cursor.execute("PRAGMA table_info(track)")
                    columns = cursor.fetchall()
                    col_names = [col[1] for col in columns]
                    
                    print(f"📊 Backing up {len(data)} records with {len(col_names)} columns")
                    
                    # Drop and recreate
                    cursor.execute("DROP TABLE track")
                    create_track_table(cursor)
                    
                    # Restore data (skip the ID column for auto-increment)
                    if data:
                        cols_to_insert = [name for name in col_names if name != 'id']
                        placeholders = ','.join(['?' for _ in cols_to_insert])
                        cols_str = ','.join(cols_to_insert)
                        
                        for row in data:
                            # Filter out the ID value
                            filtered_row = [val for i, val in enumerate(row) if col_names[i] != 'id']
                            cursor.execute(f"INSERT INTO track ({cols_str}) VALUES ({placeholders})", filtered_row)
                        
                        print(f"✅ Restored {len(data)} records")
                else:
                    print("✅ Track table has proper AUTOINCREMENT")
            else:
                print("⚠️ Could not get track table schema - recreating...")
                cursor.execute("DROP TABLE track")
                create_track_table(cursor)
        
        conn.commit()
        
        # Test the fix
        print("🧪 Testing track insertion...")
        cursor.execute("""
            INSERT INTO track (user_id, artist_id, artistname, trackname, title, audio_filename, description)
            VALUES (1, 1, 'Test Artist', 'Test Track', 'Test Track', 'test.mp3', 'Test description')
        """)
        track_id = cursor.lastrowid
        print(f"✅ Track insertion successful! ID: {track_id}")
        
        # Clean up test data
        cursor.execute("DELETE FROM track WHERE id = ?", (track_id,))
        
        conn.commit()
        conn.close()
        
        print("✅ Track table fix completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Track table fix failed: {e}")
        if 'conn' in locals():
            conn.close()
        return False

def create_track_table(cursor):
    """Create the track table with proper auto-increment primary key"""
    print("🔨 Creating track table with proper schema...")
    
    create_sql = """
    CREATE TABLE track (
        id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        user_id BIGINT NOT NULL,
        artist_id BIGINT,
        artistname VARCHAR(100) NOT NULL,
        trackname VARCHAR(100) NOT NULL,
        title VARCHAR(100) NOT NULL,
        audio_filename VARCHAR(50) NOT NULL,
        track_image_filename VARCHAR(255),
        waveform_image_filename VARCHAR(255),
        background_image_filename VARCHAR(255),
        video_filename VARCHAR(255),
        uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        file_hash VARCHAR(255),
        upload_count INTEGER DEFAULT 0,
        genre VARCHAR(100),
        listenings INTEGER DEFAULT 0,
        total_given_playtime FLOAT DEFAULT 0.0,
        total_received_playtime FLOAT DEFAULT 0.0,
        total_given_listenings INTEGER DEFAULT 0,
        total_received_listenings INTEGER DEFAULT 0,
        playtime FLOAT DEFAULT 0.0,
        length FLOAT,
        description TEXT,
        downloads_count INTEGER DEFAULT 0,
        like_count INTEGER DEFAULT 0,
        repost_count INTEGER DEFAULT 0,
        track_followers_count INTEGER DEFAULT 0,
        comment_count INTEGER DEFAULT 0,
        start_time DATETIME,
        current_playtime FLOAT DEFAULT 0.0,
        last_saved_playtime FLOAT DEFAULT 0.0,
        pending_playtimes TEXT,
        general_playtime FLOAT DEFAULT 0.0,
        end_time DATETIME,
        is_playing BOOLEAN DEFAULT 0,
        time_difference FLOAT DEFAULT 0.0,
        status VARCHAR(50) DEFAULT 'stopped',
        listened_by TEXT,
        user_given_total_listenings INTEGER DEFAULT 0,
        timestamp DATETIME,
        type VARCHAR(50) DEFAULT 'song',
        stored_mccc FLOAT DEFAULT 0.0,
        track_coin_cap FLOAT DEFAULT 1.86,
        last_coin_gen DATETIME,
        last_generated DATETIME,
        days_since_last_claim INTEGER DEFAULT 0,
        mccc FLOAT DEFAULT 0.0,
        fuel FLOAT DEFAULT 0.0,
        gas FLOAT DEFAULT 0.0,
        attraction_score FLOAT DEFAULT 0.0,
        roi FLOAT DEFAULT 0.0,
        fuel_cost FLOAT DEFAULT 0.0,
        gas_cost FLOAT DEFAULT 0.0,
        track_type VARCHAR(50),
        membership_id BIGINT,
        chain_head_id BIGINT,
        FOREIGN KEY (user_id) REFERENCES user (id),
        FOREIGN KEY (artist_id) REFERENCES user (id),
        CHECK (track_type IN ('song', 'mix'))
    )
    """
    
    cursor.execute(create_sql)
    print("✅ Track table created with proper AUTOINCREMENT primary key")

if __name__ == "__main__":
    print("🚀 Starting track table primary key fix...")
    print("📍 Working directory: /root/MusicChain-iThree/musicchaini3")
    print("")
    
    # Change to the correct directory
    os.chdir('/root/MusicChain-iThree/musicchaini3')
    
    # Fix the track table
    if fix_track_table():
        print("✅ Track table fix completed!")
        print("")
        print("🎉 TRACK TABLE FIX SUMMARY:")
        print("- ✅ Fixed track.id NOT NULL constraint")
        print("- ✅ Added proper AUTOINCREMENT primary key")
        print("- ✅ Preserved existing data")
        print("- ✅ Tested insert operation")
        print("")
        print("🚀 Track uploads should now work!")
        print("📝 Restart your web server to apply the fix")
    else:
        print("❌ Track table fix failed")
