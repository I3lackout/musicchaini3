#!/usr/bin/env python3
"""
Blockchain diagnostic script to identify and fix pentablock commit issues
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from extensions import db
from blockchain_models import MusicChain, BlockModel, TransactionModel
from sqlalchemy import text, inspect
import traceback

def diagnose_blockchain():
    """Diagnose blockchain issues"""
    
    print("🔍 Starting blockchain diagnostics...")
    
    try:
        # Check database connection
        print("📡 Testing database connection...")
        db.session.execute(text("SELECT 1"))
        print("✅ Database connection OK")
        
        # Check table schemas
        inspector = inspect(db.engine)
        
        print("\n📋 Checking table schemas...")
        
        # MusicChain table
        musicchain_columns = inspector.get_columns('musicchain')
        print("📊 MusicChain table columns:")
        for col in musicchain_columns:
            print(f"  - {col['name']}: {col['type']}")
            
        # BlockModel table  
        block_columns = inspector.get_columns('block')
        print("\n📊 Block table columns:")
        for col in block_columns:
            print(f"  - {col['name']}: {col['type']}")
            
        # TransactionModel table
        tx_columns = inspector.get_columns('transaction')
        print("\n📊 Transaction table columns:")
        for col in tx_columns:
            print(f"  - {col['name']}: {col['type']}")
        
        # Check data integrity
        print("\n🔍 Checking data integrity...")
        
        # Check MusicChain record
        musicchain = MusicChain.query.first()
        if musicchain:
            print(f"✅ MusicChain record found (ID: {musicchain.id})")
            print(f"   - musicchain_interaction: {musicchain.musicchain_interaction} (type: {type(musicchain.musicchain_interaction)})")
            print(f"   - musicchain_balance_itc: {musicchain.musicchain_balance_itc}")
        else:
            print("⚠️  No MusicChain record found")
            
        # Check block count
        block_count = BlockModel.query.count()
        print(f"📦 Total blocks: {block_count}")
        
        # Check recent blocks for issues
        recent_blocks = BlockModel.query.order_by(BlockModel.timestamp.desc()).limit(5).all()
        print("\n📋 Recent blocks:")
        for block in recent_blocks:
            print(f"  - Block #{block.index}: {block.block_type} at {block.timestamp}")
            if block.data:
                try:
                    import json
                    data = json.loads(block.data)
                    if 'transactions' in data:
                        print(f"    Transactions: {len(data['transactions'])}")
                except:
                    print(f"    ⚠️  Invalid JSON in data field")
                    
        # Check transaction count
        tx_count = TransactionModel.query.count()
        print(f"💱 Total transactions: {tx_count}")
        
        # Test a simple pentablock creation
        print("\n🧪 Testing pentablock creation...")
        try:
            from app import store_pentablock
            
            test_event = {
                "pentablock_type": "TEST_DIAGNOSTIC",
                "source_user": 1,
                "mccc": 1.0,
                "fuel": 1.0,
                "gas": 1.0,
                "emoji": "🧪"
            }
            
            # This will test the pentablock creation process
            print("📝 Attempting to create test pentablock...")
            # Note: We won't actually create it to avoid affecting production
            print("⚠️  Test pentablock creation skipped to avoid affecting production")
            
        except Exception as e:
            print(f"❌ Pentablock creation test failed: {e}")
            traceback.print_exc()
            
        # Check for database locks
        print("\n🔒 Checking for potential database issues...")
        try:
            # Test a simple commit
            test_record = MusicChain.query.first()
            if test_record:
                old_value = test_record.musicchain_generation
                test_record.musicchain_generation = old_value + 0.001
                db.session.commit()
                test_record.musicchain_generation = old_value
                db.session.commit()
                print("✅ Database commit test passed")
            else:
                print("⚠️  No MusicChain record to test commit")
                
        except Exception as e:
            print(f"❌ Database commit test failed: {e}")
            db.session.rollback()
            
    except Exception as e:
        print(f"❌ Diagnostic failed: {e}")
        traceback.print_exc()

def check_blockchain_logic():
    """Check blockchain-specific logic"""
    
    print("\n🔗 Checking blockchain logic...")
    
    try:
        # Check blockchain instance
        from app import app
        with app.app_context():
            blockchain = getattr(app, 'blockchain', None)
            if blockchain:
                print("✅ Blockchain instance found")
                try:
                    last_block = blockchain.get_last_block()
                    print(f"📦 Last block: #{last_block.index if last_block else 'None'}")
                except Exception as e:
                    print(f"⚠️  Error getting last block: {e}")
            else:
                print("⚠️  No blockchain instance found")
                
    except Exception as e:
        print(f"❌ Blockchain logic check failed: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    diagnose_blockchain()
    check_blockchain_logic()
    print("\n🎉 Diagnostic completed!")
