#!/usr/bin/env python3
"""
Script to fix existing LIVE_SESSION_SUMMARY blocks:
1. Fix empty previous_hash
2. Recalculate aggregated data from SIA and watchtime blocks
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import BlockModel as _BlockModel
from live_session_blockchain import get_session_totals_for_summary
from blockchain_base import BlockchainBlock
from datetime import datetime
import json

def fix_live_session_summary_blocks():
    """Fix all LIVE_SESSION_SUMMARY blocks with empty previous_hash"""
    with app.app_context():
        print("🔍 Finding LIVE_SESSION_SUMMARY blocks to fix...")
        
        # Find all LIVE_SESSION_SUMMARY blocks
        summary_blocks = _BlockModel.query.filter(
            _BlockModel.block_type == 'LIVE_SESSION_SUMMARY'
        ).all()
        
        print(f"📊 Found {len(summary_blocks)} LIVE_SESSION_SUMMARY blocks")
        
        fixed_count = 0
        for summary_block in summary_blocks:
            try:
                print(f"\n🔧 Processing block #{summary_block.index}")
                
                # Fix previous_hash if empty
                if not summary_block.previous_hash or summary_block.previous_hash == "":
                    # Get the previous block's hash
                    previous_block = _BlockModel.query.filter(
                        _BlockModel.index < summary_block.index
                    ).order_by(_BlockModel.index.desc()).first()
                    
                    if previous_block:
                        summary_block.previous_hash = previous_block.hash
                        print(f"  ✅ Fixed previous_hash: {previous_block.hash[:16]}...")
                    else:
                        summary_block.previous_hash = ""
                        print(f"  ⚠️  No previous block found, keeping empty")
                else:
                    print(f"  ℹ️  previous_hash already set: {summary_block.previous_hash[:16]}...")
                
                # Recalculate aggregated data from session blocks
                block_data = json.loads(summary_block.data) if summary_block.data else []
                
                print(f"  🔍 Block data type: {type(block_data)}")
                print(f"  🔍 Block data length: {len(block_data) if isinstance(block_data, list) else 'N/A'}")
                
                # Handle block data structure (could be list or dict)
                if isinstance(block_data, dict):
                    block_data_list = [block_data]
                elif isinstance(block_data, list):
                    block_data_list = block_data
                else:
                    block_data_list = []
                
                # Get session_id from transactions (search all transactions)
                session_id = None
                if block_data_list and len(block_data_list) > 0:
                    print(f"  🔍 Searching {len(block_data_list)} transactions for session_id")
                    for i, tx in enumerate(block_data_list):
                        if isinstance(tx, dict):
                            if i == 0:
                                print(f"  🔍 First transaction keys: {list(tx.keys())[:15]}")
                            session_id = tx.get('session_id')
                            if session_id:
                                print(f"  🔍 Found session_id in transaction {i}: {session_id}")
                                break
                    if not session_id:
                        print(f"  ⚠️  session_id not found in any transaction")
                
                if session_id:
                    print(f"  🔍 Recalculating data for session {session_id}")
                    
                    # Get fresh session totals
                    session_stats = get_session_totals_for_summary(session_id)
                    
                    # Update block data with recalculated values
                    if isinstance(block_data, list) and len(block_data) > 0:
                        block_data[0].update({
                            'mccc': str(session_stats.get('total_host_mccc', 0)),
                            'fuel': str(session_stats.get('total_host_fuel', 0)),
                            'gas': str(session_stats.get('total_host_gas', 0)),
                            'burned': {
                                'mccc': str(session_stats.get('total_chain_mccc', 0)),
                                'fuel': str(session_stats.get('total_chain_fuel', 0)),
                                'gas': str(session_stats.get('total_chain_gas', 0))
                            },
                            'seconds': float(session_stats.get('session_duration_seconds', 0)),
                            'rewards': {
                                'viewer': {
                                    'mccc': str(session_stats.get('total_viewer_mccc', 0)),
                                    'fuel': str(session_stats.get('total_viewer_fuel', 0)),
                                    'gas': str(session_stats.get('total_viewer_gas', 0))
                                },
                                'host': {
                                    'mccc': str(session_stats.get('total_host_mccc', 0)),
                                    'fuel': str(session_stats.get('total_host_fuel', 0)),
                                    'gas': str(session_stats.get('total_host_gas', 0))
                                },
                                'chain': {
                                    'mccc': str(session_stats.get('total_chain_mccc', 0)),
                                    'fuel': str(session_stats.get('total_chain_fuel', 0)),
                                    'gas': str(session_stats.get('total_chain_gas', 0))
                                }
                            },
                            'sia_points': float(session_stats.get('total_interactions', 0)),
                            'total_viewers': session_stats.get('total_viewers', 0),
                            'peak_viewers': session_stats.get('peak_viewers', 0),
                            'total_watch_time': session_stats.get('total_watch_time', 0),
                            'interaction_breakdown': session_stats.get('interaction_breakdown', {})
                        })
                        
                        summary_block.data = json.dumps(block_data)
                        print(f"  ✅ Updated aggregated data")
                        print(f"     - Host MCCC: {session_stats.get('total_host_mccc', 0)}")
                        print(f"     - Viewer MCCC: {session_stats.get('total_viewer_mccc', 0)}")
                        print(f"     - Chain MCCC: {session_stats.get('total_chain_mccc', 0)}")
                        print(f"     - Interactions: {session_stats.get('total_interactions', 0)}")
                        print(f"     - Watch time: {session_stats.get('total_watch_time', 0)}s")
                    else:
                        print(f"  ⚠️  Block data structure unexpected, skipping data update")
                else:
                    print(f"  ⚠️  No session_id found in block data")
                
                # Recompute hash using BlockchainBlock class
                temp_block = BlockchainBlock(
                    index=summary_block.index,
                    timestamp=summary_block.timestamp,
                    previous_hash=summary_block.previous_hash,
                    transactions=json.loads(summary_block.data) if summary_block.data else [],
                    proof=summary_block.proof,
                    block_type=summary_block.block_type,
                    creator_id=summary_block.creator_id,
                    nonce=summary_block.nonce or 0
                )
                summary_block.hash = temp_block.compute_hash()
                print(f"  ✅ Recomputed hash: {summary_block.hash[:16]}...")
                
                fixed_count += 1
                
            except Exception as e:
                print(f"  ❌ Error processing block #{summary_block.index}: {e}")
                import traceback
                traceback.print_exc()
        
        # Commit all changes
        if fixed_count > 0:
            try:
                db.session.commit()
                print(f"\n✅ Successfully fixed {fixed_count} LIVE_SESSION_SUMMARY blocks")
            except Exception as e:
                db.session.rollback()
                print(f"\n❌ Failed to commit changes: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"\nℹ️  No blocks needed fixing")

if __name__ == '__main__':
    print("🚀 Starting LIVE_SESSION_SUMMARY block fix script...")
    fix_live_session_summary_blocks()
    print("🏁 Script completed")
