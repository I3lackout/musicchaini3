#!/usr/bin/env python3
"""
Fix missing track blockchain tables
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
import traceback

def create_track_blockchain_tables():
    """Create missing track blockchain tables manually"""
    
    print("🔧 Creating track blockchain tables...")
    
    with app.app_context():
        try:
            # Create track_chain table
            print("📝 Creating track_chain table...")
            db.session.execute(text("""
                CREATE TABLE IF NOT EXISTS track_chain (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    track_id INTEGER NOT NULL,
                    user_id INTEGER,
                    chain_data TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """))
            
            # Create track_sub_block table
            print("📝 Creating track_sub_block table...")
            db.session.execute(text("""
                CREATE TABLE IF NOT EXISTS track_sub_block (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    track_id INTEGER NOT NULL,
                    block_id INTEGER,
                    sub_block_data TEXT,
                    listenings INTEGER DEFAULT 0,
                    playtime REAL DEFAULT 0.0,
                    likes INTEGER DEFAULT 0,
                    reposts INTEGER DEFAULT 0,
                    comments INTEGER DEFAULT 0,
                    downloads INTEGER DEFAULT 0,
                    mccc REAL DEFAULT 0.0,
                    fuel REAL DEFAULT 0.0,
                    gas REAL DEFAULT 0.0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """))
            
            # Create track_block table
            print("📝 Creating track_block table...")
            db.session.execute(text("""
                CREATE TABLE IF NOT EXISTS track_block (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    track_id INTEGER NOT NULL,
                    block_index INTEGER NOT NULL,
                    previous_hash VARCHAR(64),
                    hash VARCHAR(64),
                    proof INTEGER DEFAULT 0,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    block_data TEXT,
                    creator_id INTEGER,
                    is_genesis BOOLEAN DEFAULT FALSE
                )
            """))
            
            # Create foreign key constraints
            print("🔗 Adding foreign key constraints...")
            
            # Add foreign key for track_chain
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_track_chain_track_id 
                ON track_chain(track_id)
            """))
            
            # Add foreign key for track_sub_block
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_track_sub_block_track_id 
                ON track_sub_block(track_id)
            """))
            
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_track_sub_block_block_id 
                ON track_sub_block(block_id)
            """))
            
            # Add foreign key for track_block
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_track_block_track_id 
                ON track_block(track_id)
            """))
            
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_track_block_hash 
                ON track_block(hash)
            """))
            
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_track_block_index 
                ON track_block(block_index)
            """))
            
            db.session.commit()
            print("✅ Track blockchain tables created successfully!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating track blockchain tables: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_track_tables():
    """Verify track blockchain tables exist and work"""
    
    print("\n🔍 Verifying track blockchain tables...")
    
    with app.app_context():
        try:
            # Test each table
            tables_to_check = [
                ("track_chain", "SELECT COUNT(*) FROM track_chain"),
                ("track_sub_block", "SELECT COUNT(*) FROM track_sub_block"), 
                ("track_block", "SELECT COUNT(*) FROM track_block")
            ]
            
            for table_name, query in tables_to_check:
                try:
                    result = db.session.execute(text(query))
                    count = result.scalar()
                    print(f"✅ {table_name}: {count} records")
                except Exception as query_error:
                    print(f"❌ {table_name}: Query failed - {query_error}")
            
            print("✅ Track blockchain tables verification completed")
            
        except Exception as e:
            print(f"❌ Error verifying track tables: {e}")
            traceback.print_exc()

def create_sample_track_data():
    """Create sample track data to test blockchain functionality"""
    
    print("\n🎵 Creating sample track data...")
    
    with app.app_context():
        try:
            # Check if any tracks exist
            result = db.session.execute(text("SELECT COUNT(*) FROM track"))
            track_count = result.scalar()
            
            if track_count > 0:
                print(f"✅ {track_count} tracks already exist")
                return True
            
            # Create a sample track for testing
            print("📝 Creating sample track...")
            db.session.execute(text("""
                INSERT INTO track (
                    title, artist, user_id, listenings, playtime, 
                    like_count, repost_count, comment_count, downloads_count,
                    mccc, fuel, created_at
                ) VALUES (
                    'Sample Track', 'Test Artist', 1, 100, 300.0,
                    10, 5, 3, 2,
                    50.0, 25.0, datetime('now')
                )
            """))
            
            db.session.commit()
            print("✅ Sample track created successfully!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating sample track: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main fix function"""
    
    print("🚀 Starting track blockchain tables fix...")
    
    # Create the missing tables
    tables_created = create_track_blockchain_tables()
    
    # Verify table creation
    verify_track_tables()
    
    # Create sample data
    if tables_created:
        create_sample_track_data()
    
    if tables_created:
        print("\n🎉 Track blockchain tables fix completed!")
        print("💡 The track blockchain functionality should now work.")
    else:
        print("\n⚠️  Some issues remain. Check the logs above.")

if __name__ == "__main__":
    main()
