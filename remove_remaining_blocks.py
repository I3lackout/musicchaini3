#!/usr/bin/env python3
"""
Remove the remaining 3 I3lockchain blocks that don't belong to the original sequence
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from app import app
from extensions import db
from sqlalchemy import text

def remove_remaining_blocks():
    """
    Remove blocks #591, #592, #593 that are still in the database
    """
    blocks_to_remove = [591, 592, 593]
    
    with app.app_context():
        try:
            # First remove transactions for these blocks (if any exist)
            delete_tx = text("""
                DELETE FROM transactions 
                WHERE block_id IN :block_ids
            """)
            
            result = db.session.execute(delete_tx, {"block_ids": tuple(blocks_to_remove)})
            print(f"🗑️ Deleted {result.rowcount} transactions from blocks {blocks_to_remove}")
            
            # Then remove the blocks themselves
            delete_blocks = text("""
                DELETE FROM blocks 
                WHERE id IN :block_ids
            """)
            
            result = db.session.execute(delete_blocks, {"block_ids": tuple(blocks_to_remove)})
            print(f"🗑️ Deleted {result.rowcount} blocks {blocks_to_remove}")
            
            db.session.commit()
            print("✅ Final cleanup completed! Only blocks #584-#588 remain in I3lockchain.")
            
        except Exception as e:
            print(f"❌ Error during cleanup: {e}")
            db.session.rollback()

if __name__ == "__main__":
    remove_remaining_blocks()
