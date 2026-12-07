#!/usr/bin/env python3
"""
Recreate track table with proper autoincrement
"""

import sqlite3
import os

def recreate_track_table():
    db_path = 'musicchain.db'
    
    if not os.path.exists(db_path):
        print(f"Database {db_path} not found!")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Enable foreign keys
        cursor.execute("PRAGMA foreign_keys = ON")
        
        # Create track table with proper autoincrement
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS track (
            id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            user_id BIGINT NOT NULL,
            artist_id BIGINT,
            artistname VARCHAR(100) NOT NULL,
            trackname VARCHAR(100) NOT NULL,
            title VARCHAR(100) NOT NULL,
            audio_filename VARCHAR(50) NOT NULL,
            track_image_filename VARCHAR(100),
            waveform_image_filename VARCHAR(100),
            background_image_filename VARCHAR(255),
            video_filename VARCHAR(255),
            uploaded_at DATETIME,
            file_hash VARCHAR,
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
            pending_playtimes JSON NOT NULL DEFAULT '[]',
            general_playtime FLOAT DEFAULT 0.0,
            end_time DATETIME,
            is_playing BOOLEAN DEFAULT 0,
            time_difference FLOAT DEFAULT 0.0,
            status VARCHAR(255) DEFAULT 'stopped',
            listened_by VARCHAR(50),
            user_given_total_listenings BIGINT DEFAULT 0,
            timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            type VARCHAR(10),
            stored_mccc FLOAT DEFAULT 0.0,
            track_coin_cap FLOAT DEFAULT 1.86,
            last_coin_gen DATETIME,
            last_generated DATETIME,
            days_since_last_claim INTEGER DEFAULT 0,
            mccc FLOAT DEFAULT 0.0,
            fuel FLOAT DEFAULT 0.0,
            gas FLOAT DEFAULT 0.0,
            progression_json JSON,
            attraction_score FLOAT DEFAULT 0.0,
            roi FLOAT DEFAULT 0.0,
            fuel_cost FLOAT DEFAULT 0.0,
            gas_cost FLOAT DEFAULT 0.0,
            track_type VARCHAR(10),
            membership_id BIGINT,
            chain_head_id BIGINT,
            CONSTRAINT check_track_type CHECK (track_type IN ("song", "mix")),
            FOREIGN KEY(user_id) REFERENCES user (id),
            FOREIGN KEY(artist_id) REFERENCES user (id),
            FOREIGN KEY(membership_id) REFERENCES membership (id),
            FOREIGN KEY(chain_head_id) REFERENCES trackchain (id)
        )
        """
        
        cursor.execute(create_table_sql)
        
        # Create index
        cursor.execute("CREATE INDEX IF NOT EXISTS ix_track_chain_head_id ON track (chain_head_id)")
        
        conn.commit()
        print("Track table created successfully with autoincrement!")
        
        # Verify the schema
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='track'")
        schema = cursor.fetchone()
        if schema:
            print("Table schema verified:")
            print(schema[0][:200] + "...")
        
        return True
        
    except Exception as e:
        print(f"Error creating track table: {e}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    if recreate_track_table():
        print("Track table recreated successfully!")
    else:
        print("Failed to recreate track table!")
