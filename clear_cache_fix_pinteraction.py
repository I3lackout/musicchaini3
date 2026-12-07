#!/usr/bin/env python3
"""
Clear SQLAlchemy metadata cache and refresh p_interaction table
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
from blockchain_models import PInteraction

def clear_cache_and_fix_table():
    """Clear SQLAlchemy metadata cache and recreate p_interaction table"""
    
    print("🧹 Clearing SQLAlchemy metadata cache and fixing p_interaction table...")
    
    with app.app_context():
        try:
            # Clear metadata cache
            print("🗑️  Clearing SQLAlchemy metadata cache...")
            db.metadata.clear()
            db.metadata.reflect(bind=db.engine)
            
            # Drop existing table
            print("🗑️  Dropping existing p_interaction table...")
            db.session.execute(text('DROP TABLE IF EXISTS p_interaction'))
            db.session.commit()
            
            # Ensure metadata is fresh
            print("🔄 Refreshing metadata...")
            db.metadata.reflect(bind=db.engine)
            
            # Create table with fresh metadata
            print("🏗️  Creating p_interaction table with fresh metadata...")
            PInteraction.__table__.create(db.engine, checkfirst=True)
            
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
            else:
                print("❌ Test insert failed - no ID generated")
            
            return True
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting cache clear and table fix...")
    
    if clear_cache_and_fix_table():
        print("\n🎉 Cache cleared and p_interaction table fixed successfully!")
        print("💡 Platform interactions should work correctly now!")
        print("🔄 Please restart the server to ensure fresh metadata is loaded")
    else:
        print("\n❌ Failed to clear cache and fix table!")

if __name__ == "__main__":
    main()
