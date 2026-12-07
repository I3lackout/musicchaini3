#!/usr/bin/env python3
"""
Fix p_interaction table with proper SQLite autoincrement
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def fix_pinteraction_sqlite():
    """Fix p_interaction table with proper SQLite autoincrement syntax"""
    
    print("🔧 Fixing p_interaction table with proper SQLite autoincrement...")
    
    with app.app_context():
        try:
            # Drop existing table
            print("🗑️  Dropping existing p_interaction table...")
            db.session.execute(text('DROP TABLE IF EXISTS p_interaction'))
            db.session.commit()
            
            # Create table with explicit SQLite autoincrement syntax
            print("🏗️  Creating p_interaction table with explicit autoincrement...")
            create_table_sql = """
                CREATE TABLE p_interaction (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id BIGINT NOT NULL,
                    target_user_id BIGINT NOT NULL,
                    interaction_type VARCHAR(50) NULL,
                    timestamp DATETIME NOT NULL,
                    pinteraction_count INTEGER NOT NULL DEFAULT 0,
                    mined BOOLEAN NOT NULL DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES user (id),
                    FOREIGN KEY (target_user_id) REFERENCES user (id)
                )
            """
            db.session.execute(text(create_table_sql))
            db.session.commit()
            
            # Verify the table structure
            print("🔍 Verifying new table structure:")
            table_info = db.session.execute(text('PRAGMA table_info(p_interaction)')).fetchall()
            for col in table_info:
                print(f"  - {col[1]} ({col[2]}) {'NULL' if col[3] == 1 else 'NOT NULL'} {'PK' if col[5] == 1 else ''}")
            
            # Test insert to verify autoincrement works
            print("🧪 Testing autoincrement functionality...")
            test_insert = text("""
                INSERT INTO p_interaction (user_id, target_user_id, interaction_type, timestamp, pinteraction_count, mined)
                VALUES (1, 2, 'test', datetime('now'), 1, 0)
            """)
            db.session.execute(test_insert)
            db.session.commit()
            
            # Verify the test record
            result = db.session.execute(text("SELECT id FROM p_interaction WHERE interaction_type = 'test'")).fetchone()
            if result and result[0]:
                print(f"✅ Test insert successful! Auto-generated ID: {result[0]}")
                
                # Clean up test record
                db.session.execute(text("DELETE FROM p_interaction WHERE interaction_type = 'test'"))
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
    
    print("🚀 Starting SQLite p_interaction table fix...")
    
    if fix_pinteraction_sqlite():
        print("\n🎉 p_interaction table fixed with proper SQLite autoincrement!")
        print("💡 Platform interactions should work correctly now!")
        print("🔄 Server should pick up the changes immediately")
    else:
        print("\n❌ Failed to fix p_interaction table!")

if __name__ == "__main__":
    main()
