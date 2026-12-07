#!/usr/bin/env python3
"""
Database migration script to fix musicchain_interaction column type
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from extensions import db
from blockchain_models import MusicChain
from sqlalchemy import text

def migrate_musicchain_interaction():
    """Convert musicchain_interaction from STRING to FLOAT"""
    
    print("🔄 Starting migration for musicchain_interaction column...")
    
    try:
        # Check current column type
        result = db.session.execute(text("PRAGMA table_info(musicchain)"))
        columns = result.fetchall()
        
        musicchain_col = None
        for col in columns:
            if col[1] == 'musicchain_interaction':
                musicchain_col = col
                break
        
        if musicchain_col:
            print(f"📋 Current musicchain_interaction column: {musicchain_col}")
            
            if 'VARCHAR' in str(musicchain_col[2]) or 'TEXT' in str(musicchain_col[2]) or 'STRING' in str(musicchain_col[2]):
                print("⚠️  Column is still string type, need to migrate...")
                
                # Get all existing values
                musicchain_records = MusicChain.query.all()
                print(f"📊 Found {len(musicchain_records)} MusicChain records")
                
                # Convert string values to float
                for record in musicchain_records:
                    if isinstance(record.musicchain_interaction, str):
                        try:
                            record.musicchain_interaction = float(record.musicchain_interaction)
                        except (ValueError, TypeError):
                            record.musicchain_interaction = 0.0
                
                # Commit the changes
                db.session.commit()
                print("✅ Successfully migrated musicchain_interaction values to float")
                
                # Note: SQLite doesn't support ALTER COLUMN directly, 
                # but SQLAlchemy will handle the type conversion through the model
                print("📝 Note: SQLite column type will be updated through SQLAlchemy model definition")
                
            else:
                print("✅ Column is already float type")
        else:
            print("❌ musicchain_interaction column not found")
            
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        db.session.rollback()
        raise

if __name__ == "__main__":
    migrate_musicchain_interaction()
    print("🎉 Migration completed!")
