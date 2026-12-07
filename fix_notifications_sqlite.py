#!/usr/bin/env python3
"""
Fix notifications table with proper SQLite autoincrement
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def fix_notifications_table():
    """Fix notifications table with proper SQLite autoincrement"""
    
    print("🔧 Fixing notifications table with proper SQLite autoincrement...")
    
    with app.app_context():
        try:
            # Check current table structure
            print('🔍 Current notifications table structure:')
            table_info = db.session.execute(text('PRAGMA table_info(notifications)')).fetchall()
            for col in table_info:
                print(f"  - {col[1]} ({col[2]}) {'NULL' if col[3] == 1 else 'NOT NULL'} {'PK' if col[5] == 1 else ''}")
            
            # Drop existing table
            print("\n🗑️  Dropping existing notifications table...")
            db.session.execute(text('DROP TABLE IF EXISTS notifications'))
            db.session.commit()
            
            # Create table with explicit SQLite autoincrement syntax
            print("🏗️  Creating notifications table with explicit autoincrement...")
            create_table_sql = """
                CREATE TABLE notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id BIGINT NOT NULL,
                    track_id BIGINT NULL,
                    message TEXT NULL,
                    message2 TEXT NULL,
                    timestamp DATETIME NOT NULL,
                    is_read BOOLEAN NOT NULL DEFAULT 0,
                    notif_type VARCHAR(50) NULL,
                    group_key VARCHAR(255) NULL,
                    count INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (user_id) REFERENCES user (id),
                    FOREIGN KEY (track_id) REFERENCES track (id)
                )
            """
            db.session.execute(text(create_table_sql))
            db.session.commit()
            
            # Verify table structure
            print("\n🔍 New notifications table structure:")
            table_info = db.session.execute(text('PRAGMA table_info(notifications)')).fetchall()
            for col in table_info:
                print(f"  - {col[1]} ({col[2]}) {'NULL' if col[3] == 1 else 'NOT NULL'} {'PK' if col[5] == 1 else ''}")
            
            # Test insert to verify autoincrement works
            print("\n🧪 Testing autoincrement functionality...")
            test_insert = text("""
                INSERT INTO notifications (user_id, message, timestamp, is_read, notif_type, group_key, count)
                VALUES (1, 'test notification', datetime('now'), 0, 'test', 'test_key', 1)
            """)
            db.session.execute(test_insert)
            db.session.commit()
            
            # Verify test record
            result = db.session.execute(text("SELECT id FROM notifications WHERE notif_type = 'test'")).fetchone()
            if result and result[0]:
                print(f"✅ Test insert successful! Auto-generated ID: {result[0]}")
                
                # Clean up test record
                db.session.execute(text("DELETE FROM notifications WHERE notif_type = 'test'"))
                db.session.commit()
                print("🧹 Test record cleaned up")
                
                return True
            else:
                print("❌ Test insert failed - no ID generated")
                return False
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting notifications table fix...")
    
    if fix_notifications_table():
        print("\n🎉 notifications table fixed with proper SQLite autoincrement!")
        print("💡 Notifications should work correctly now!")
    else:
        print("\n❌ Failed to fix notifications table!")

if __name__ == "__main__":
    main()
