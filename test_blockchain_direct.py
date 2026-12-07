#!/usr/bin/env python3
"""
Direct test of blockchain scoreboard functionality
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import text
import json

def test_blockchain_function_directly():
    """
    Test the blockchain scoreboard function directly
    """
    print("🧪 Testing blockchain scoreboard function directly...")
    
    # Import app to get application context
    from app import app
    
    with app.app_context():
        # Test 1: Specific blocks #584-#588
        print("\n📊 Test 1: Blocks #584-#588")
        try:
            from app import get_blockchain_scoreboard_data
            result = get_blockchain_scoreboard_data(start_block_id=584, end_block_id=588)
            
            print(f"✅ Results:")
            print(f"   McCC: {result['mccc']:.10f}")
            print(f"   FUEL: {result['fuel']:.10f}")
            print(f"   GAS:  {result['gas']:.10f}")
            print(f"   Listens: {result['listens']}")
            print(f"   Playtime: {result['playtime']:.2f}s")
            
            # Compare with user's expected values
            print(f"\n🔍 Comparison with user's analysis:")
            print(f"   Expected McCC: 0.0001564987")
            print(f"   Calculated McCC: {result['mccc']:.10f}")
            print(f"   Difference: {abs(result['mccc'] - 0.0001564987):.10f}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
        
        # Test 2: Today's data
        print(f"\n📊 Test 2: Today's blockchain data")
        try:
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            today_end = today_start + timedelta(days=1)
            result = get_blockchain_scoreboard_data(start_time=today_start, end_time=today_end)
            
            print(f"✅ Today's results:")
            print(f"   McCC: {result['mccc']:.10f}")
            print(f"   FUEL: {result['fuel']:.10f}")
            print(f"   GAS:  {result['gas']:.10f}")
            print(f"   Listens: {result['listens']}")
            print(f"   Playtime: {result['playtime']:.2f}s")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()

def check_database_directly():
    """
    Check database directly for blocks #584-#588
    """
    print(f"\n🔍 Checking database directly...")
    
    from app import app
    
    with app.app_context():
        try:
            # Check BlockModel
            from extensions import db
            from blockchain_models import BlockModel
            
            total_blocks = BlockModel.query.count()
            max_id = db.session.execute(text("SELECT MAX(id) FROM blocks")).scalar()
            print(f"📊 BlockModel: {total_blocks} blocks, max ID: {max_id}")
            
            # Check blocks table
            blocks_count = db.session.execute(text("SELECT COUNT(*) FROM blocks")).scalar()
            blocks_max = db.session.execute(text("SELECT MAX(id) FROM blocks")).scalar()
            print(f"📊 blocks table: {blocks_count} blocks, max ID: {blocks_max}")
            
            # Check blockchain_transaction
            try:
                tx_count = db.session.execute(text("SELECT COUNT(*) FROM blockchain_transaction")).scalar()
                tx_max = db.session.execute(text("SELECT MAX(id) FROM blockchain_transaction")).scalar()
                print(f"📊 blockchain_transaction: {tx_count} transactions, max ID: {tx_max}")
            except:
                print(f"📊 blockchain_transaction: table doesn't exist or no access")
            
            # Look for any listen_summary data
            listen_summary_count = db.session.execute(text("SELECT COUNT(*) FROM blocks WHERE data LIKE '%listen_summary%'")).scalar()
            print(f"📊 listen_summary entries: {listen_summary_count}")
            
            if listen_summary_count > 0:
                # Get some sample listen_summary blocks
                samples = db.session.execute(text("SELECT id, data FROM blocks WHERE data LIKE '%listen_summary%' ORDER BY id DESC LIMIT 3")).fetchall()
                print(f"📋 Sample listen_summary blocks:")
                for sample in samples:
                    try:
                        data = json.loads(sample.data) if isinstance(sample.data, str) else sample.data
                        if 'listen_summary' in data:
                            summary = data['listen_summary']
                            print(f"   Block #{sample.id}: McCC={summary.get('mccc', 0):.6f}, FUEL={summary.get('fuel', 0):.6f}, GAS={summary.get('gas', 0):.6f}")
                    except:
                        pass
            
        except Exception as e:
            print(f"❌ Database error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    print("🚀 Testing blockchain scoreboard functionality...")
    test_blockchain_function_directly()
    check_database_directly()
    print(f"\n🎯 Test completed!")
