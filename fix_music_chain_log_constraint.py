#!/usr/bin/env python3
"""
Fix foreign key constraints to allow track_id=0 for user interactions
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def fix_foreign_key_constraints():
    """Remove foreign key constraints that prevent track_id=0"""
    
    print("🔧 Fixing foreign key constraints...")
    
    with app.app_context():
        try:
            # Fix music_chain_log constraint
            print("📋 Checking music_chain_log constraints...")
            result = db.session.execute(text("""
                SELECT CONSTRAINT_NAME 
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
                WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                AND TABLE_NAME = 'music_chain_log' 
                AND COLUMN_NAME = 'track_id'
                AND REFERENCED_TABLE_NAME = 'track'
            """))
            constraints = result.fetchall()
            
            if constraints:
                constraint_name = constraints[0][0]
                print(f"📋 Found music_chain_log constraint: {constraint_name}")
                
                # Drop foreign key constraint
                db.session.execute(text(f"ALTER TABLE music_chain_log DROP FOREIGN KEY {constraint_name}"))
                db.session.commit()
                print(f"✅ Dropped music_chain_log constraint: {constraint_name}")
            else:
                print("✅ No music_chain_log foreign key constraint found")
            
            # Fix transactions constraint
            print("📋 Checking transactions constraints...")
            result = db.session.execute(text("""
                SELECT CONSTRAINT_NAME 
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
                WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                AND TABLE_NAME = 'transactions' 
                AND COLUMN_NAME = 'track_id'
                AND REFERENCED_TABLE_NAME = 'track'
            """))
            constraints = result.fetchall()
            
            if constraints:
                constraint_name = constraints[0][0]
                print(f"📋 Found transactions constraint: {constraint_name}")
                
                # Drop foreign key constraint
                db.session.execute(text(f"ALTER TABLE transactions DROP FOREIGN KEY {constraint_name}"))
                db.session.commit()
                print(f"✅ Dropped transactions constraint: {constraint_name}")
            else:
                print("✅ No transactions foreign key constraint found")
                
        except Exception as e:
            print(f"❌ Error fixing constraints: {e}")
            db.session.rollback()

if __name__ == "__main__":
    fix_foreign_key_constraints()
    print("🎉 Foreign key constraints fix completed!")
