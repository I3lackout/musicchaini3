#!/usr/bin/env python3
"""
Recreate Track Table with Correct SQLite Schema
"""
import os
import sys

# Change to the correct directory
os.chdir('/root/MusicChain-iThree/musicchaini3')

# Add the musicchaini3 directory to Python path
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

# Create app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

def recreate_track_table():
    print("🔧 Recreating track table with correct SQLite schema...")
    
    with app.app_context():
        try:
            # Backup existing data
            print("📋 Backing up existing data...")
            result = db.session.execute(text("SELECT * FROM track"))
            data = result.fetchall()
            print(f"📊 Found {len(data)} existing records")
            
            # Get column names
            result = db.session.execute(text("PRAGMA table_info(track)"))
            columns = result.fetchall()
            col_names = [col[1] for col in columns]
            
            # Drop the table
            print("🗑️ Dropping existing track table...")
            db.session.execute(text("DROP TABLE IF EXISTS track"))
            
            # Import the Track model (now with Integer primary key)
            from blockchain_models import Track
            
            # Create the table with correct schema
            print("🔨 Creating track table with correct schema...")
            db.create_all()
            
            # Restore data if any
            if data:
                print("🔄 Restoring existing data...")
                # Skip the ID column for auto-increment
                cols_to_insert = [name for name in col_names if name != 'id']
                placeholders = ','.join(['?' for _ in cols_to_insert])
                cols_str = ','.join(cols_to_insert)
                
                for row in data:
                    # Filter out the ID value
                    filtered_row = [val for i, val in enumerate(row) if col_names[i] != 'id']
                    db.session.execute(text(f"INSERT INTO track ({cols_str}) VALUES ({placeholders})"), filtered_row)
                
                print(f"✅ Restored {len(data)} records")
            
            db.session.commit()
            
            # Test the fix
            print("🧪 Testing track insertion...")
            test_track = Track(
                user_id=1,
                artist_id=1,
                artistname="Test Artist",
                trackname="Test Track",
                title="Test Track",
                audio_filename="test.mp3",
                description="Test description"
            )
            
            db.session.add(test_track)
            db.session.flush()
            print(f"✅ Track insertion successful! ID: {test_track.id}")
            
            # Clean up test data
            db.session.delete(test_track)
            db.session.commit()
            
            print("✅ Track table recreation completed successfully!")
            return True
            
        except Exception as e:
            print(f"❌ Track table recreation failed: {e}")
            db.session.rollback()
            return False

if __name__ == "__main__":
    print("🚀 Starting track table recreation...")
    print("📍 Database: SQLite 3.x")
    print("📍 Fix: Changed BigInteger to Integer for primary key")
    print("")
    
    if recreate_track_table():
        print("\n🎉 TRACK TABLE FIX SUMMARY:")
        print("- ✅ Changed Track.id from BigInteger to Integer")
        print("- ✅ Recreated table with proper SQLite auto-increment")
        print("- ✅ Preserved existing data")
        print("- ✅ Tested insert operation")
        print("")
        print("🚀 Track uploads should now work!")
        print("📝 Restart your web server to apply the fix")
    else:
        print("❌ Track table recreation failed")
