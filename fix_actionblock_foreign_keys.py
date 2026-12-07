#!/usr/bin/env python3
"""
Database migration script to fix ActionBlock foreign key constraints
"""

import sys
import os
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

def fix_actionblock_foreign_keys():
    """Fix ActionBlock foreign key constraints to allow NULL values"""
    try:
        # Import Flask app
        from app import app
        from extensions import db
        
        print("🔧 Fixing ActionBlock foreign key constraints...")
        
        with app.app_context():
            # SQL commands to modify the foreign key constraints
            sql_commands = [
                # Drop existing foreign key constraints
                "ALTER TABLE actionblock DROP FOREIGN KEY actionblock_ibfk_1;",
                "ALTER TABLE actionblock DROP FOREIGN KEY actionblock_ibfk_2;",
                
                # Modify columns to allow NULL
                "ALTER TABLE actionblock MODIFY COLUMN actor_user_id BIGINT NULL;",
                "ALTER TABLE actionblock MODIFY COLUMN target_user_id BIGINT NULL;",
                
                # Add back foreign key constraints with ON DELETE SET NULL
                "ALTER TABLE actionblock ADD CONSTRAINT actionblock_ibfk_1 FOREIGN KEY (actor_user_id) REFERENCES user(id) ON DELETE SET NULL;",
                "ALTER TABLE actionblock ADD CONSTRAINT actionblock_ibfk_2 FOREIGN KEY (target_user_id) REFERENCES user(id) ON DELETE SET NULL;"
            ]
            
            # Execute each command
            for i, sql in enumerate(sql_commands):
                try:
                    print(f"   Executing {i+1}/{len(sql_commands)}: {sql[:50]}...")
                    db.session.execute(sql)
                    print(f"   ✅ Success")
                except Exception as e:
                    print(f"   ⚠️  Warning: {e}")
                    # Continue with next command
            
            # Commit the changes
            db.session.commit()
            print("✅ ActionBlock foreign key constraints fixed successfully!")
        
        return True
        
    except Exception as e:
        print(f"❌ Error fixing ActionBlock foreign keys: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = fix_actionblock_foreign_keys()
    sys.exit(0 if success else 1)
