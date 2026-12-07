#!/usr/bin/env python3
"""
Check for different block numbering systems and find the correct blocks
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, and_, or_
from extensions import db
from blockchain_models import BlockModel, MusicChainLog
import json

def investigate_block_numbering():
    """
    Investigate different block numbering systems
    """
    print("🔍 Investigating block numbering systems...")
    
    # Import app to get application context
    from app import app
    
    with app.app_context():
        print("\n📊 Checking BlockModel table:")
        blocks = BlockModel.query.order_by(BlockModel.id).all()
        for block in blocks:
            print(f"   ID: {block.id}, Type: {block.block_type}, Time: {block.timestamp}")
            if block.data and len(str(block.data)) < 200:
                print(f"      Data: {block.data}")
        
        print(f"\n📋 Checking MusicChainLog table (might contain block references):")
        # Check if MusicChainLog has any block references
        try:
            log_count = MusicChainLog.query.count()
            print(f"   Total MusicChainLog entries: {log_count}")
            
            if log_count > 0:
                # Get recent logs with block-like data
                recent_logs = MusicChainLog.query.order_by(MusicChainLog.id.desc()).limit(10).all()
                for log in recent_logs:
                    print(f"   Log ID: {log.id}, User: {log.user_id}, Reason: {log.reason}, Time: {log.timestamp}")
                    if log.data and len(str(log.data)) < 200:
                        print(f"      Data: {log.data}")
        except Exception as e:
            print(f"   Error accessing MusicChainLog: {e}")
        
        # Check for any tables that might contain higher numbered blocks
        print(f"\n🔍 Checking for other block-related tables:")
        inspector = db.inspect(db.engine)
        table_names = inspector.get_table_names()
        
        block_tables = [name for name in table_names if 'block' in name.lower()]
        print(f"   Block-related tables: {block_tables}")
        
        for table_name in block_tables:
            try:
                # Get row count
                count_query = f"SELECT COUNT(*) FROM {table_name}"
                count = db.session.execute(count_query).scalar()
                print(f"   {table_name}: {count} rows")
                
                if count > 0 and count < 50:  # Small tables only
                    # Show sample data
                    sample_query = f"SELECT * FROM {table_name} LIMIT 3"
                    samples = db.session.execute(sample_query).fetchall()
                    for sample in samples:
                        print(f"      Sample: {sample}")
            except Exception as e:
                print(f"   Error checking {table_name}: {e}")
        
        # Check if there are any listen_summary entries in MusicChainLog
        print(f"\n🎵 Checking for listen_summary in MusicChainLog:")
        try:
            listen_logs = MusicChainLog.query.filter(MusicChainLog.reason.like('%listen%')).limit(5).all()
            for log in listen_logs:
                print(f"   Log ID: {log.id}, Reason: {log.reason}")
                if log.data:
                    try:
                        data = json.loads(log.data) if isinstance(log.data, str) else log.data
                        if isinstance(data, dict):
                            print(f"      McCC: {data.get('mccc', 0)}, FUEL: {data.get('fuel', 0)}, GAS: {data.get('gas', 0)}")
                    except:
                        print(f"      Data: {str(log.data)[:100]}...")
        except Exception as e:
            print(f"   Error: {e}")

def search_for_listen_summaries():
    """
    Search for listen_summary data across the database
    """
    print("\n🎯 Searching for listen_summary data...")
    
    from app import app
    
    with app.app_context():
        # Search in BlockModel data
        blocks_with_summary = BlockModel.query.filter(BlockModel.data.like('%listen_summary%')).all()
        print(f"📊 Found {len(blocks_with_summary)} blocks with listen_summary:")
        
        total_mccc = 0
        total_fuel = 0
        total_gas = 0
        total_playtime = 0
        
        for block in blocks_with_summary:
            print(f"   Block #{block.id}: {block.block_type} at {block.timestamp}")
            try:
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                if isinstance(data, dict) and 'listen_summary' in data:
                    summary = data['listen_summary']
                    mccc = float(summary.get('mccc', 0))
                    fuel = float(summary.get('fuel', 0))
                    gas = float(summary.get('gas', 0))
                    playtime = float(summary.get('playtime', 0))
                    
                    total_mccc += mccc
                    total_fuel += fuel
                    total_gas += gas
                    total_playtime += playtime
                    
                    print(f"      └─ McCC: {mccc:.6f}, FUEL: {fuel:.6f}, GAS: {gas:.6f}, Playtime: {playtime:.2f}s")
            except Exception as e:
                print(f"      └─ Error parsing: {e}")
        
        print(f"\n📈 Totals from all listen_summary blocks:")
        print(f"   McCC: {total_mccc:.6f}")
        print(f"   FUEL: {total_fuel:.6f}")
        print(f"   GAS:  {total_gas:.6f}")
        print(f"   Playtime: {total_playtime:.2f} seconds ({total_playtime/60:.2f} minutes)")

if __name__ == "__main__":
    investigate_block_numbering()
    search_for_listen_summaries()
