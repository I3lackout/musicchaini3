#!/usr/bin/env python3
"""
Check the other block tables for the higher numbered blocks
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, and_, or_, text
from extensions import db
from blockchain_models import BlockModel, MusicChainLog
import json

def check_other_block_tables():
    """
    Check other block tables for blocks #584-#588
    """
    print("🔍 Checking other block tables for blocks #584-#588...")
    
    # Import app to get application context
    from app import app
    
    with app.app_context():
        # List of block tables to check
        block_tables = [
            'blocks', 'i3_block', 'i3_main_block', 'i3_subblock', 
            'itc_subblock', 'musicchain_global_chain_block',
            'trackblock', 'tracksubblock', 'user_active_chain_block', 
            'user_passive_chain_block'
        ]
        
        for table_name in block_tables:
            try:
                # Check if table exists and get row count
                count_query = text(f"SELECT COUNT(*) FROM {table_name}")
                count = db.session.execute(count_query).scalar()
                print(f"\n📊 {table_name}: {count} rows")
                
                if count > 0:
                    # Check for blocks around our target range
                    range_query = text(f"SELECT COUNT(*) FROM {table_name} WHERE id BETWEEN 580 AND 590")
                    range_count = db.session.execute(range_query).scalar()
                    
                    if range_count > 0:
                        print(f"   🎯 Found {range_count} blocks in range 580-590!")
                        
                        # Get the actual blocks
                        blocks_query = text(f"SELECT * FROM {table_name} WHERE id BETWEEN 584 AND 588 ORDER BY id")
                        blocks = db.session.execute(blocks_query).fetchall()
                        
                        for block in blocks:
                            print(f"      Block {block}: {dict(block._mapping)}")
                    
                    # Show min/max IDs
                    min_query = text(f"SELECT MIN(id) FROM {table_name}")
                    max_query = text(f"SELECT MAX(id) FROM {table_name}")
                    min_id = db.session.execute(min_query).scalar()
                    max_id = db.session.execute(max_query).scalar()
                    print(f"   📍 ID range: {min_id} to {max_id}")
                    
                    # Show recent blocks
                    if count <= 20:
                        recent_query = text(f"SELECT * FROM {table_name} ORDER BY id DESC LIMIT 5")
                        recent = db.session.execute(recent_query).fetchall()
                        print(f"   📋 Recent blocks:")
                        for block in recent:
                            print(f"      {dict(block._mapping)}")
                    
            except Exception as e:
                print(f"   ❌ Error checking {table_name}: {e}")

def check_for_listen_summaries_in_all_tables():
    """
    Search for listen_summary data across all block tables
    """
    print("\n🎵 Searching for listen_summary data across all tables...")
    
    from app import app
    
    with app.app_context():
        block_tables = [
            'blocks', 'i3_block', 'i3_main_block', 'i3_subblock', 
            'itc_subblock', 'musicchain_global_chain_block',
            'trackblock', 'tracksubblock'
        ]
        
        for table_name in block_tables:
            try:
                # Check for listen_summary in data columns
                if table_name in ['blocks', 'i3_block', 'i3_main_block']:
                    # These likely have a data column
                    try:
                        summary_query = text(f"SELECT COUNT(*) FROM {table_name} WHERE data LIKE '%listen_summary%'")
                        summary_count = db.session.execute(summary_query).scalar()
                        
                        if summary_count > 0:
                            print(f"   🎵 {table_name}: Found {summary_count} listen_summary entries")
                            
                            # Get the actual entries
                            entries_query = text(f"SELECT id, data FROM {table_name} WHERE data LIKE '%listen_summary%' ORDER BY id DESC LIMIT 5")
                            entries = db.session.execute(entries_query).fetchall()
                            
                            for entry in entries:
                                print(f"      Block {entry.id}: {str(entry.data)[:200]}...")
                    except Exception as e:
                        print(f"      Error checking listen_summary in {table_name}: {e}")
                        
            except Exception as e:
                print(f"   ❌ Error with {table_name}: {e}")

if __name__ == "__main__":
    check_other_block_tables()
    check_for_listen_summaries_in_all_tables()
