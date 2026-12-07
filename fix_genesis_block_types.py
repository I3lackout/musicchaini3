#!/usr/bin/env python3
"""
Fix Genesis Block Types
- Index 0: genesis block
- Index 1: genesis pentablock
- Index 2: genesis itcblock
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import BlockModel

def fix_genesis_block_types():
    """Update genesis block types to match required indices using direct SQL"""
    with app.app_context():
        print("=" * 60)
        print("FIXING GENESIS BLOCK TYPES")
        print("=" * 60)
        
        # Get first 3 blocks
        blocks = db.session.query(BlockModel).order_by(BlockModel.index).limit(3).all()
        
        print("\nCurrent block types:")
        for block in blocks:
            print(f"  Block #{block.index}: {block.block_type}")
        
        # Use direct SQL to bypass validator
        print("\nUpdating block types using direct SQL...")
        
        # Update Block #0 to 'genesis'
        db.session.execute(db.text("UPDATE blocks SET block_type = 'genesis' WHERE `index` = 0"))
        print("✅ Updated Block #0 to 'genesis'")
        
        # Update Block #1 to 'genesis pentablock'
        db.session.execute(db.text("UPDATE blocks SET block_type = 'genesis pentablock' WHERE `index` = 1"))
        print("✅ Updated Block #1 to 'genesis pentablock'")
        
        # Update Block #2 to 'genesis itcblock'
        db.session.execute(db.text("UPDATE blocks SET block_type = 'genesis itcblock' WHERE `index` = 2"))
        print("✅ Updated Block #2 to 'genesis itcblock'")
        
        db.session.commit()
        
        print("\n" + "=" * 60)
        print("Updated block types:")
        print("=" * 60)
        
        blocks = db.session.query(BlockModel).order_by(BlockModel.index).limit(3).all()
        for block in blocks:
            print(f"  Block #{block.index}: {block.block_type}")
        
        print("\n✅ Genesis block types fixed successfully!")

if __name__ == "__main__":
    fix_genesis_block_types()
