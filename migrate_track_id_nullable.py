#!/usr/bin/env python3
"""
Database migration script to make MusicChainLog.track_id nullable
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from extensions import db
from sqlalchemy import text

def migrate_musicchain_log_track_id():
    """Make track_id nullable in music_chain_log table"""
    
    print("🔄 Starting migration for MusicChainLog.track_id...")
    
    try:
        # Check current table schema
        result = db.session.execute(text("PRAGMA table_info(music_chain_log)"))
        columns = result.fetchall()
        
        track_id_col = None
        for col in columns:
            if col[1] == 'track_id':
                track_id_col = col
                break
        
        if track_id_col:
            print(f"📋 Current track_id column: {track_id_col}")
            
            # Check if it's already nullable
            if track_id_col[3] == 1:  # 1 means NOT NULL in SQLite
                print("⚠️  track_id is NOT NULL, need to migrate...")
                
                # For SQLite, we need to recreate the table
                print("🔄 Recreating table with nullable track_id...")
                
                # Create backup table
                db.session.execute(text("""
                    CREATE TABLE music_chain_log_backup AS 
                    SELECT * FROM music_chain_log
                """))
                
                # Drop original table
                db.session.execute(text("DROP TABLE music_chain_log"))
                
                # Recreate table with nullable track_id (SQLAlchemy will handle this)
                db.create_all()
                
                # Copy data back
                db.session.execute(text("""
                    INSERT INTO music_chain_log 
                    SELECT * FROM music_chain_log_backup
                """))
                
                # Drop backup table
                db.session.execute(text("DROP TABLE music_chain_log_backup"))
                
                db.session.commit()
                print("✅ Successfully migrated track_id to nullable")
                
            else:
                print("✅ track_id is already nullable")
        else:
            print("❌ track_id column not found")
            
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        db.session.rollback()
        raise

if __name__ == "__main__":
    migrate_musicchain_log_track_id()
    print("🎉 Migration completed!")
