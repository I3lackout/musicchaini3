#!/usr/bin/env python3
"""
Fix ActionBlock Schema - Add missing previous_confirmation_hash column
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
import traceback

def fix_actionblock_schema():
    """Add missing previous_confirmation_hash column to actionblock table"""
    with app.app_context():
        print("🔧 Fixing ActionBlock Schema...")
        
        try:
            # Check if column exists
            result = db.session.execute(text("""
                SELECT COLUMN_NAME 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = 'musicchain' 
                AND TABLE_NAME = 'actionblock' 
                AND COLUMN_NAME = 'previous_confirmation_hash'
            """))
            
            column_exists = result.fetchone() is not None
            
            if column_exists:
                print("✅ Column 'previous_confirmation_hash' already exists")
                return True
            
            print("📋 Adding missing 'previous_confirmation_hash' column...")
            
            # Add the missing column
            db.session.execute(text("""
                ALTER TABLE actionblock 
                ADD COLUMN previous_confirmation_hash VARCHAR(64) NULL
            """))
            
            db.session.commit()
            print("✅ Added 'previous_confirmation_hash' column successfully")
            
            # Verify the column was added
            result = db.session.execute(text("""
                DESCRIBE actionblock
            """))
            
            columns = [row[0] for row in result.fetchall()]
            if 'previous_confirmation_hash' in columns:
                print("✅ Column verification successful")
                return True
            else:
                print("❌ Column verification failed")
                return False
                
        except Exception as e:
            print(f"❌ Error fixing schema: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def test_actionblock_creation():
    """Test ActionBlock creation after schema fix"""
    print("\n🧪 Testing ActionBlock Creation...")
    
    with app.app_context():
        try:
            from action_block_factory import create_freebie_transfer
            from blockchain_models import User
            from sqlalchemy import text
            
            # Get a test user
            user = db.session.execute(
                text("SELECT id, username FROM user LIMIT 1")
            ).fetchone()
            
            if not user:
                print("❌ No users found in database")
                return False
            
            user_id, username = user
            print(f"📋 Testing with user: {username} (ID: {user_id})")
            
            # Create test freebie transfers
            freebie_transfers = {
                'pinteractions': 130,
                'tinteractions': 130,
                'fuel': 13,
                'gas': 13,
                'mccc': 1.03
            }
            
            print(f"📦 Creating ActionBlock with transfers: {freebie_transfers}")
            
            action_block = create_freebie_transfer(user_id, freebie_transfers)
            print(f"✅ ActionBlock created successfully")
            print(f"   ID: {action_block.id}")
            print(f"   Action Type: {action_block.action_type}")
            print(f"   Actor User ID: {action_block.actor_user_id}")
            
            # Add to database
            db.session.add(action_block)
            db.session.commit()
            print(f"✅ ActionBlock committed to database")
            
            return True
            
        except Exception as e:
            print(f"❌ Error testing ActionBlock creation: {e}")
            traceback.print_exc()
            return False

def main():
    """Execute ActionBlock schema fix and test"""
    print("🚀 ACTIONBLOCK SCHEMA FIX")
    print("=" * 60)
    
    success = True
    
    # Fix schema
    success &= fix_actionblock_schema()
    
    if success:
        # Test creation
        success &= test_actionblock_creation()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 ACTIONBLOCK SCHEMA FIX COMPLETE!")
        print("🔄 Freebies ActionBlock creation should now work!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 60)

if __name__ == "__main__":
    main()
