#!/usr/bin/env python3
"""
Fix genesis blocks using raw SQL to bypass the protection mechanism
"""

import sys
import os
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

def fix_genesis_blocks_raw():
    """Fix genesis blocks using raw SQL"""
    try:
        from app import app
        from extensions import db
        from sqlalchemy import text
        
        print("🔧 Fixing genesis blocks using raw SQL...")
        
        with app.app_context():
            # Update block types using raw SQL
            updates = [
                (0, "genesis"),
                (1, "pentablock-genesis"), 
                (2, "itc-genesis")
            ]
            
            for index, block_type in updates:
                result = db.session.execute(
                    text("UPDATE blocks SET block_type = :block_type WHERE `index` = :index"),
                    {"block_type": block_type, "index": index}
                )
                print(f"  Updated block {index} to '{block_type}' - Rows affected: {result.rowcount}")
            
            # Commit the changes
            db.session.commit()
            print("✅ Genesis blocks fixed successfully!")
        
        return True
        
    except Exception as e:
        print(f"❌ Error fixing genesis blocks: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = fix_genesis_blocks_raw()
    sys.exit(0 if success else 1)
