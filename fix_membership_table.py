#!/usr/bin/env python3
"""
Fix Membership Table Name Issue
Rename old 'membership' table to 'musicchain_membership' to avoid SQLAlchemy conflicts
"""

import sys
import os
sys.path.append('/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import MusicChainMembership

def fix_membership_table():
    """Fix membership table naming issue"""
    with app.app_context():
        try:
            # Check if old table exists
            result = db.engine.execute("SHOW TABLES LIKE 'membership'")
            old_table_exists = result.rowcount > 0
            
            if old_table_exists:
                print("🔧 Found old 'membership' table, renaming to 'musicchain_membership'...")
                
                # Rename old table to new name
                db.engine.execute("RENAME TABLE membership TO musicchain_membership")
                db.session.commit()
                
                print("✅ Table renamed successfully!")
                
                # Verify new table exists
                result = db.engine.execute("SHOW TABLES LIKE 'musicchain_membership'")
                if result.rowcount > 0:
                    print("✅ New 'musicchain_membership' table confirmed!")
                else:
                    print("❌ New table not found!")
                    return False
                    
            else:
                print("ℹ️ No old 'membership' table found, checking for new table...")
                
                # Check if new table exists
                result = db.engine.execute("SHOW TABLES LIKE 'musicchain_membership'")
                if result.rowcount > 0:
                    print("✅ 'musicchain_membership' table already exists!")
                else:
                    print("❌ No membership table found!")
                    return False
                    
            return True
            
        except Exception as e:
            print(f"❌ Error fixing membership table: {e}")
            db.session.rollback()
            return False

if __name__ == "__main__":
    print("🔧 Starting membership table fix...")
    success = fix_membership_table()
    if success:
        print("✅ Membership table fix completed successfully!")
    else:
        print("❌ Membership table fix failed!")
        sys.exit(1)
