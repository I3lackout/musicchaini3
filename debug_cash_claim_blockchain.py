from blockchain_models import _BlockModel as _BlockModel
#!/usr/bin/env python3
"""
Debug script for cash claim blockchain commit issues.
This script will help identify where the blockchain commit is failing.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, timedelta
from decimal import Decimal

# Create Flask app context
from flask import Flask
app = Flask(__name__)

# Load config manually
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///instance/musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

from extensions import db
from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock, MusicChainLog  # MusicChainLog now using stub class
import blockchain_models
from i3_blockchain_pipeline import I3SubBlock
from blockchain_base import BlockchainBlock

def debug_cash_claim_blockchain():
    """Debug the cash claim blockchain commit process"""
    
    print("🔍 Debugging Cash Claim Blockchain Commit Issues")
    print("=" * 60)
    
    with app.app_context():
        try:
            # Test 1: Check database connection
            print("1. Testing database connection...")
            db.engine.execute("SELECT 1")
            print("✅ Database connection OK")
            
            # Test 2: Check if required tables exist
            print("\n2. Checking table structure...")
            
            # Check blocks table
            try:
                result = db.engine.execute("DESCRIBE blocks")
                print("✅ blocks table exists")
                columns = [row[0] for row in result]
                print(f"   Columns: {columns}")
            except Exception as e:
                print(f"❌ blocks table issue: {e}")
                
            # Check i3_subblock table
            try:
                result = db.engine.execute("DESCRIBE i3_subblock")
                print("✅ i3_subblock table exists")
                columns = [row[0] for row in result]
                print(f"   Columns: {columns}")
            except Exception as e:
                print(f"❌ i3_subblock table issue: {e}")
                
            # Test 3: Check foreign key constraints
            print("\n3. Checking foreign key constraints...")
            try:
                # Check if blocks.id exists and is proper type
                result = db.engine.execute("SELECT id FROM blocks LIMIT 1")
                print("✅ blocks.id accessible")
            except Exception as e:
                print(f"❌ blocks.id access issue: {e}")
                
            # Test 4: Try to create a minimal test block
            print("\n4. Testing minimal block creation...")
            try:
                now = datetime.utcnow()
                
                # Get last block index
                last_block = db.session.query(blockchain_models._BlockModel).order_by(blockchain_models._BlockModel.index.desc()).first()
                new_index = (last_block.index + 1) if last_block else 1
                
                # Create minimal block
                test_block = _BlockModel(
                    index=new_index,
                    timestamp=now,
                    previous_hash="test_hash",
                    proof="test_proof",
                    hash="test_hash",
                    block_type="test",
                    creator_id=1  # Assuming user ID 1 exists
                )
                
                db.session.add(test_block)
                db.session.flush()  # Test flush without commit
                print("✅ Block creation flush successful")
                
                # Test 5: Try to create I3SubBlock
                print("\n5. Testing I3SubBlock creation...")
                test_subblock = I3SubBlock(
                    pentablock_id=test_block.id,
                    mc_used=Decimal("0.01"),
                    fuel_used=Decimal("0.01"),
                    gas_used=Decimal("0.01"),
                    meta={"test": True}
                )
                
                db.session.add(test_subblock)
                db.session.flush()
                print("✅ I3SubBlock creation flush successful")
                
                # Test 6: Try to create blockchain_models.TransactionModel
                print("\n6. Testing blockchain_models.TransactionModel creation...")
                test_transaction = blockchain_models.TransactionModel(
                    from_user=0,
                    to_user=1,
                    track_id=None,
                    amount=Decimal("0.01"),
                    tx_type="test_reward",
                    user_id=1,
                    block_id=test_block.id,
                    data='{"test": true}',
                    timestamp=now
                )
                
                db.session.add(test_transaction)
                db.session.flush()
                print("✅ blockchain_models.TransactionModel creation flush successful")
                
                # Test 7: Try to create MusicChainLog
                print("\n7. Testing MusicChainLog creation...")
                test_log = MusicChainLog(
                    user_id=1,
                    track_id=None,
                    fuel_delta=0.01,
                    gas_delta=0.01,
                    mccc_delta=0.01,
                    itc_delta=0.0,
                    reason='test_reward',
                    timestamp=now
                )
                
                db.session.add(test_log)
                db.session.flush()
                print("✅ MusicChainLog creation flush successful")
                
                # Test 8: Try full commit
                print("\n8. Testing full commit...")
                db.session.commit()
                print("✅ Full commit successful!")
                
                # Clean up test data
                print("\n9. Cleaning up test data...")
                db.session.delete(test_transaction)
                db.session.delete(test_subblock)
                db.session.delete(test_log)
                db.session.delete(test_block)
                db.session.commit()
                print("✅ Cleanup successful!")
                
            except Exception as e:
                db.session.rollback()
                print(f"❌ Block creation/commit failed: {e}")
                print(f"   Error type: {type(e).__name__}")
                import traceback
                traceback.print_exc()
                
        except Exception as e:
            print(f"❌ General error: {e}")
            import traceback
            traceback.print_exc()

def check_user_constraints():
    """Check user table constraints that might affect cash claims"""
    print("\n🔍 Checking User Table Constraints")
    print("=" * 40)
    
    with app.app_context():
        try:
            # Check user table structure
            result = db.engine.execute("DESCRIBE user")
            columns = {row[0]: row for row in result}
            
            # Check for critical columns
            critical_columns = [
                'id', 'mccc_balance', 'fuel_balance', 'gas_balance',
                'pinteraction_balance', 'tinteraction_balance',
                'last_daily_claim', 'last_generation_time',
                'count_one_day', 'count_three_days', 'badge'
            ]
            
            for col in critical_columns:
                if col in columns:
                    col_info = columns[col]
                    print(f"✅ {col}: {col_info[1]} {col_info[2]} {'NOT NULL' if col_info[3] == 'NO' else 'NULL'}")
                else:
                    print(f"❌ {col}: MISSING")
                    
        except Exception as e:
            print(f"❌ User table check failed: {e}")

if __name__ == "__main__":
    debug_cash_claim_blockchain()
    check_user_constraints()
    print("\n🏁 Debug complete!")
# Use aliased blockchain_models._BlockModel to avoid conflicts
