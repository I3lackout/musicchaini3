#!/usr/bin/env python3
"""
Check what blocks exist in the MusicChain database
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, and_, or_
from extensions import db
from blockchain_models import BlockModel
import json

def check_existing_blocks():
    """
    Check what blocks exist in the database
    """
    print("🔍 Checking existing blocks in MusicChain database...")
    
    # Import app to get application context
    from app import app
    
    with app.app_context():
        # Get total block count
        total_blocks = BlockModel.query.count()
        print(f"📊 Total blocks in database: {total_blocks}")
        
        if total_blocks == 0:
            print("❌ No blocks found in database!")
            return
        
        # Get block ID range
        min_id = db.session.query(func.min(BlockModel.id)).scalar()
        max_id = db.session.query(func.max(BlockModel.id)).scalar()
        print(f"📍 Block ID range: {min_id} to {max_id}")
        
        # Get recent blocks (last 20)
        recent_blocks = BlockModel.query.order_by(BlockModel.id.desc()).limit(20).all()
        print(f"\n📋 Recent blocks (last 20):")
        for block in reversed(recent_blocks):
            print(f"   Block #{block.id}: {block.block_type} at {block.timestamp}")
        
        # Check for listen_summary blocks specifically
        listen_blocks = BlockModel.query.filter(BlockModel.block_type == "listenings").order_by(BlockModel.id.desc()).limit(10).all()
        print(f"\n🎵 Recent listen_summary blocks (last 10):")
        for block in reversed(listen_blocks):
            print(f"   Block #{block.id}: {block.block_type} at {block.timestamp}")
            if block.data:
                try:
                    data = json.loads(block.data) if isinstance(block.data, str) else block.data
                    if isinstance(data, dict) and 'listen_summary' in data:
                        summary = data['listen_summary']
                        print(f"      └─ McCC: {summary.get('mccc', 0):.6f}, FUEL: {summary.get('fuel', 0):.6f}, GAS: {summary.get('gas', 0):.6f}")
                except Exception as e:
                    print(f"      └─ Error parsing data: {e}")
        
        # Check blocks around the target range (500-600)
        target_blocks = BlockModel.query.filter(BlockModel.id.between(500, 600)).order_by(BlockModel.id).all()
        print(f"\n🎯 Blocks in range 500-600:")
        for block in target_blocks:
            print(f"   Block #{block.id}: {block.block_type} at {block.timestamp}")
            if block.block_type == "listenings" and block.data:
                try:
                    data = json.loads(block.data) if isinstance(block.data, str) else block.data
                    if isinstance(data, dict) and 'listen_summary' in data:
                        summary = data['listen_summary']
                        print(f"      └─ McCC: {summary.get('mccc', 0):.6f}, FUEL: {summary.get('fuel', 0):.6f}, GAS: {summary.get('gas', 0):.6f}")
                except Exception as e:
                    print(f"      └─ Error parsing data: {e}")

if __name__ == "__main__":
    check_existing_blocks()
