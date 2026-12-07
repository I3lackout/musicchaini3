#!/usr/bin/env python3
"""
Fix blocks #44, #45, #46 with wrong previous hashes
Block #45 has correct previous hash (points to #44)
Block #46 has wrong previous hash (points to #44 instead of #45)
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db, _BlockModel
from blockchain_base import BlockchainBlock
import json

def fix_block_previous_hashes():
    """Fix the previous hashes for blocks #44, #45, #46"""
    
    with app.app_context():
        print("🔧 Fixing blocks #44, #45, #46...")
        
        # Search for blocks by type and timestamp
        from datetime import datetime
        
        # Find advertising block (Block #44)
        block_44 = _BlockModel.query.filter(
            _BlockModel.block_type == 'advertising'
        ).order_by(_BlockModel.timestamp.desc()).first()
        
        # Find LIVE_SESSION_SUMMARY block (Block #45)
        block_45 = _BlockModel.query.filter(
            _BlockModel.block_type == 'LIVE_SESSION_SUMMARY'
        ).order_by(_BlockModel.timestamp.desc()).first()
        
        # Find daily block (Block #46)
        block_46 = _BlockModel.query.filter(
            _BlockModel.block_type == 'daily'
        ).order_by(_BlockModel.timestamp.desc()).first()
        
        if not block_44 or not block_45 or not block_46:
            print("❌ Could not find all three blocks")
            print(f"   Block #44 (advertising): {'✓' if block_44 else '✗'}")
            print(f"   Block #45 (LIVE_SESSION_SUMMARY): {'✓' if block_45 else '✗'}")
            print(f"   Block #46 (daily): {'✓' if block_46 else '✗'}")
            
            # List recent blocks for debugging
            print("\n📋 Recent blocks:")
            recent_blocks = _BlockModel.query.order_by(_BlockModel.timestamp.desc()).limit(10).all()
            for b in recent_blocks:
                print(f"   ID: {b.id}, Type: {b.block_type}, Timestamp: {b.timestamp}")
            return
        
        print(f"\n📋 Current state:")
        print(f"   Block #44 ({block_44.block_type}):")
        print(f"     Hash: {block_44.hash[:16]}...")
        print(f"     Previous Hash: {block_44.previous_hash[:16]}...")
        
        print(f"\n   Block #45 ({block_45.block_type}):")
        print(f"     Hash: {block_45.hash[:16]}...")
        print(f"     Previous Hash: {block_45.previous_hash[:16]}...")
        print(f"     Expected Previous Hash: {block_44.hash[:16]}...")
        
        print(f"\n   Block #46 ({block_46.block_type}):")
        print(f"     Hash: {block_46.hash[:16]}...")
        print(f"     Previous Hash: {block_46.previous_hash[:16]}...")
        print(f"     Expected Previous Hash: {block_45.hash[:16]}...")
        
        # Check if Block #45 has correct previous hash
        if block_45.previous_hash != block_44.hash:
            print(f"\n⚠️  Block #45 has incorrect previous hash")
            print(f"   Fixing Block #45 previous hash to point to Block #44...")
            block_45.previous_hash = block_44.hash
            db.session.commit()
            print(f"   ✅ Block #45 fixed")
        else:
            print(f"\n✅ Block #45 already has correct previous hash")
        
        # Check if Block #46 has wrong previous hash
        if block_46.previous_hash != block_45.hash:
            print(f"\n⚠️  Block #46 has incorrect previous hash")
            print(f"   Current: {block_46.previous_hash[:16]}... (points to Block #44)")
            print(f"   Expected: {block_45.hash[:16]}... (should point to Block #45)")
            print(f"   Fixing Block #46 previous hash to point to Block #45...")
            block_46.previous_hash = block_45.hash
            db.session.commit()
            print(f"   ✅ Block #46 fixed")
        else:
            print(f"\n✅ Block #46 already has correct previous hash")
        
        # Recompute hashes for all three blocks to ensure chain integrity
        print(f"\n🔄 Recomputing hashes for chain integrity...")
        
        # Recompute Block #44
        temp_block_44 = BlockchainBlock(
            index=block_44.index,
            timestamp=block_44.timestamp,
            previous_hash=block_44.previous_hash,
            transactions=json.loads(block_44.data) if block_44.data else [],
            proof=block_44.proof,
            block_type=block_44.block_type,
            creator_id=block_44.creator_id,
            nonce=block_44.nonce or 0
        )
        block_44.hash = temp_block_44.compute_hash()
        db.session.commit()
        print(f"   ✅ Block #44 hash recomputed: {block_44.hash[:16]}...")
        
        # Update Block #45 previous hash to new Block #44 hash
        block_45.previous_hash = block_44.hash
        db.session.commit()
        print(f"   ✅ Block #45 previous hash updated")
        
        # Recompute Block #45
        temp_block_45 = BlockchainBlock(
            index=block_45.index,
            timestamp=block_45.timestamp,
            previous_hash=block_45.previous_hash,
            transactions=json.loads(block_45.data) if block_45.data else [],
            proof=block_45.proof,
            block_type=block_45.block_type,
            creator_id=block_45.creator_id,
            nonce=block_45.nonce or 0
        )
        block_45.hash = temp_block_45.compute_hash()
        db.session.commit()
        print(f"   ✅ Block #45 hash recomputed: {block_45.hash[:16]}...")
        
        # Update Block #46 previous hash to new Block #45 hash
        block_46.previous_hash = block_45.hash
        db.session.commit()
        print(f"   ✅ Block #46 previous hash updated")
        
        # Recompute Block #46
        temp_block_46 = BlockchainBlock(
            index=block_46.index,
            timestamp=block_46.timestamp,
            previous_hash=block_46.previous_hash,
            transactions=json.loads(block_46.data) if block_46.data else [],
            proof=block_46.proof,
            block_type=block_46.block_type,
            creator_id=block_46.creator_id,
            nonce=block_46.nonce or 0
        )
        block_46.hash = temp_block_46.compute_hash()
        db.session.commit()
        print(f"   ✅ Block #46 hash recomputed: {block_46.hash[:16]}...")
        
        print(f"\n📋 Final state:")
        print(f"   Block #44:")
        print(f"     Hash: {block_44.hash[:16]}...")
        print(f"     Previous Hash: {block_44.previous_hash[:16]}...")
        
        print(f"\n   Block #45:")
        print(f"     Hash: {block_45.hash[:16]}...")
        print(f"     Previous Hash: {block_45.previous_hash[:16]}...")
        print(f"     Matches Block #44 hash: {'✅' if block_45.previous_hash == block_44.hash else '❌'}")
        
        print(f"\n   Block #46:")
        print(f"     Hash: {block_46.hash[:16]}...")
        print(f"     Previous Hash: {block_46.previous_hash[:16]}...")
        print(f"     Matches Block #45 hash: {'✅' if block_46.previous_hash == block_45.hash else '❌'}")
        
        print(f"\n✅ All blocks fixed successfully!")

if __name__ == "__main__":
    fix_block_previous_hashes()
