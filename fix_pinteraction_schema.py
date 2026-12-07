#!/usr/bin/env python3
"""
Fix p_interaction table schema to add autoincrement to ID
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
from blockchain_models import PInteraction

def fix_pinteraction_table():
    """Fix p_interaction table to have proper autoincrement ID"""
    
    print("🔧 Fixing p_interaction table schema...")
    
    with app.app_context():
        try:
            # Check current table structure
            print('🔍 Current p_interaction table structure:')
            table_info = db.session.execute(text('PRAGMA table_info(p_interaction)')).fetchall()
            for col in table_info:
                print(f'  - {col[1]} ({col[2]}) {"NULL" if col[3] == 1 else "NOT NULL"} {"PK" if col[5] == 1 else ""}')
            
            # Drop and recreate table with correct schema
            print('\n🗑️  Dropping existing p_interaction table...')
            db.session.execute(text('DROP TABLE IF EXISTS p_interaction'))
            db.session.commit()
            
            # Create table with correct schema (this will use the updated model)
            print('🏗️  Recreating p_interaction table with autoincrement ID...')
            PInteraction.__table__.create(db.engine, checkfirst=True)
            
            print('✅ p_interaction table recreated with autoincrement ID')
            
            # Verify new structure
            print('\n🔍 New p_interaction table structure:')
            table_info = db.session.execute(text('PRAGMA table_info(p_interaction)')).fetchall()
            for col in table_info:
                print(f'  - {col[1]} ({col[2]}) {"NULL" if col[3] == 1 else "NOT NULL"} {"PK" if col[5] == 1 else ""}')
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing p_interaction table: {e}")
            import traceback
            traceback.print_exc()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting p_interaction table schema fix...")
    
    if fix_pinteraction_table():
        print("\n🎉 p_interaction table schema fix completed!")
        print("💡 Platform interactions should work correctly now!")
    else:
        print("\n❌ Failed to fix p_interaction table schema!")

if __name__ == "__main__":
    main()
