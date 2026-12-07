from blockchain_models import BlockModel as _BlockModel
#!/usr/bin/env python3
"""
Check genesis blocks in the database
"""

import sys
import os
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

def check_genesis_blocks():
    """Check what genesis blocks exist in the database"""
    try:
        from app import app
        from extensions import db
        from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock
import blockchain_models
        
        # Use aliased _BlockModel to avoid conflicts
        
        print("🔍 Checking genesis blocks in database...")
        
        with app.app_context():
            # Get all blocks with index 0, 1, 2
            genesis_blocks = _BlockModel.query.filter(_BlockModel.index.in_([0, 1, 2])).order_by(_BlockModel.index.asc()).all()
            
            print(f"Found {len(genesis_blocks)} genesis blocks:")
            for block in genesis_blocks:
                print(f"  Index {block.index}: {block.block_type} - Hash: {block.hash}")
                print(f"    Timestamp: {block.timestamp}")
                print(f"    Previous Hash: {block.previous_hash}")
                print(f"    Transactions: {len(block.transactions_rel) if hasattr(block, 'transactions_rel') else 'N/A'}")
                print()
        
        return True
        
    except Exception as e:
        print(f"❌ Error checking genesis blocks: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = check_genesis_blocks()
    sys.exit(0 if success else 1)
