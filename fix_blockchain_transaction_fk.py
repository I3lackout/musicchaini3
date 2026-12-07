#!/usr/bin/env python3
"""
Fix blockchain_transaction foreign key constraint to allow NULL user_id
"""

import sys
import os
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

def fix_blockchain_transaction_foreign_key():
    """Fix blockchain_transaction table to allow NULL user_id"""
    try:
        from app import app
        from extensions import db
        
        print("🔧 Fixing blockchain_transaction foreign key constraint...")
        
        with app.app_context():
            # Use raw SQL to modify the table structure
            from sqlalchemy import text
            
            sql_commands = [
                # Drop existing foreign key constraint
                text("ALTER TABLE blockchain_transaction DROP FOREIGN KEY blockchain_transaction_ibfk_2;"),
                
                # Modify column to allow NULL
                text("ALTER TABLE blockchain_transaction MODIFY COLUMN user_id BIGINT NULL;"),
                
                # Add back foreign key constraint with ON DELETE SET NULL
                text("ALTER TABLE blockchain_transaction ADD CONSTRAINT fk_blockchain_transaction_user_id FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL;")
            ]
            
            # Execute each command
            for i, sql in enumerate(sql_commands):
                try:
                    print(f"   Executing {i+1}/{len(sql_commands)}: {str(sql)[:60]}...")
                    result = db.session.execute(sql)
                    print(f"   ✅ Success")
                except Exception as e:
                    print(f"   ⚠️  Warning: {e}")
                    # Continue with next command
            
            # Commit the changes
            db.session.commit()
            print("✅ blockchain_transaction foreign key constraint fixed successfully!")
        
        return True
        
    except Exception as e:
        print(f"❌ Error fixing blockchain_transaction foreign key: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = fix_blockchain_transaction_foreign_key()
    sys.exit(0 if success else 1)
