#!/usr/bin/env python3
"""
Set Genesis ITCBlock Hash as prev_hash for ActionBlock #3
- Updates actionblock #3 prev_hash to genesis itcblock hash
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import ActionBlock

def set_actionblock_prev_hash():
    """Set genesis itcblock hash as prev_hash for actionblock #3"""
    with app.app_context():
        print("=" * 60)
        print("SETTING ACTIONBLOCK #3 PREV_HASH")
        print("=" * 60)
        
        # Genesis itcblock hash from Block #2
        genesis_itcblock_hash = "be5ff9ba29c500000000000000000000000000000"
        
        # Get actionblock #1 (Upload Block #3 in UI, but block_number=1 in DB)
        actionblock = db.session.query(ActionBlock).filter_by(block_number=1).first()
        
        if not actionblock:
            print("\n❌ ActionBlock #3 not found!")
            return
        
        print(f"\nCurrent ActionBlock #3:")
        print(f"  ID: {actionblock.id}")
        print(f"  Block Number: {actionblock.block_number}")
        print(f"  Action Type: {actionblock.action_type}")
        print(f"  Current prev_hash: {actionblock.prev_hash}")
        print(f"  Block hash: {actionblock.block_hash}")
        
        # Update prev_hash
        print(f"\nUpdating prev_hash to genesis itcblock hash: {genesis_itcblock_hash}")
        actionblock.prev_hash = genesis_itcblock_hash
        db.session.add(actionblock)
        db.session.commit()
        
        print("✅ ActionBlock #3 prev_hash updated successfully!")
        
        # Verify update by re-querying
        db.session.expire_all()
        actionblock = db.session.query(ActionBlock).filter_by(block_number=1).first()
        if actionblock:
            print(f"\nUpdated ActionBlock #3:")
            print(f"  New prev_hash: {actionblock.prev_hash}")
        else:
            print("\n⚠️ Could not verify update (actionblock not found after commit)")

if __name__ == "__main__":
    set_actionblock_prev_hash()
