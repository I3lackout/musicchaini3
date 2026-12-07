#!/usr/bin/env python3
"""
Fix cash claim blockchain commitment issues
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta
from extensions import db
from blockchain_models import User, BlockModel, TransactionModel
from blockchain_transaction import BlockchainTransaction
from blockchain_instance import blockchain

def fix_user_timestamps_properly():
    """Properly fix user timestamps by setting them to make claims available"""
    
    print("🔧 Properly fixing user timestamps...")
    
    user = User.query.first()
    if not user:
        print("❌ No users found")
        return False
    
    now = datetime.utcnow()
    CLAIM_COOLDOWN = timedelta(hours=24)
    GENERATION_INTERVAL = timedelta(days=3)
    
    # Set timestamps to make claims available NOW
    # Subtract slightly more than the cooldown/interval to ensure availability
    user.last_daily_claim = now - CLAIM_COOLDOWN - timedelta(minutes=5)
    user.last_generation_time = now - GENERATION_INTERVAL - timedelta(hours=1)
    
    # Also fix related timestamps
    user.last_mccc_generation = now - CLAIM_COOLDOWN - timedelta(minutes=5)
    user.last_pinteraction_generation = now - CLAIM_COOLDOWN - timedelta(minutes=5)
    user.last_tinteraction_generation = now - CLAIM_COOLDOWN - timedelta(minutes=5)
    
    try:
        db.session.commit()
        print("✅ User timestamps fixed properly")
        return True
    except Exception as e:
        print(f"❌ Failed to fix timestamps: {e}")
        db.session.rollback()
        return False

def check_blockchain_state():
    """Check blockchain initialization and state"""
    
    print("🔍 Checking blockchain state...")
    
    try:
        # Check if blockchain instance exists
        if not blockchain:
            print("❌ Blockchain instance not found")
            return False
        
        print(f"✅ Blockchain instance found")
        print(f"   Chain length: {len(blockchain.chain)}")
        print(f"   Pending transactions: {len(blockchain.pending_transactions)}")
        
        # Check pentapool
        if hasattr(blockchain, 'pentapool'):
            print(f"   Pentapool exists: {type(blockchain.pentapool)}")
            if isinstance(blockchain.pentapool, dict):
                for key, value in blockchain.pentapool.items():
                    print(f"     {key}: {len(value) if isinstance(value, list) else type(value)}")
        else:
            print("   ❌ No pentapool found")
        
        return True
        
    except Exception as e:
        print(f"❌ Blockchain check failed: {e}")
        return False

def initialize_blockchain_if_needed():
    """Initialize blockchain if needed"""
    
    print("🔧 Checking blockchain initialization...")
    
    try:
        # Check if blockchain has genesis blocks
        if len(blockchain.chain) == 0:
            print("   ❌ Empty blockchain - initializing...")
            
            # Create genesis block
            blockchain.create_genesis_block()
            print("   ✅ Genesis block created")
        else:
            print(f"   ✅ Blockchain has {len(blockchain.chain)} blocks")
        
        # Initialize pentapool if needed
        if not hasattr(blockchain, 'pentapool') or not isinstance(blockchain.pentapool, dict):
            blockchain.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": [],
                "advertising": [],
                "live_sessions": [],
            }
            print("   ✅ Pentapool initialized")
        
        return True
        
    except Exception as e:
        print(f"❌ Blockchain initialization failed: {e}")
        return False

def test_transaction_creation():
    """Test creating a blockchain transaction"""
    
    print("🧪 Testing transaction creation...")
    
    try:
        user = User.query.first()
        if not user:
            print("❌ No user found for testing")
            return False
        
        # Create a test transaction
        test_tx = BlockchainTransaction(
            "system", 
            user.wallet_address or f"user_{user.id}",
            None, 
            0.01, 
            "test", 
            user.id, 
            "test_transaction"
        )
        
        print(f"✅ Test transaction created: {test_tx.to_dict()}")
        
        # Test adding to blockchain
        blockchain.add_new_transaction(test_tx)
        print(f"✅ Transaction added to pending pool")
        print(f"   Pending pool size: {len(blockchain.pending_transactions)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Transaction test failed: {e}")
        return False

def check_database_models():
    """Check database models for blockchain"""
    
    print("🔍 Checking database models...")
    
    try:
        # Check BlockModel table
        block_count = BlockModel.query.count()
        print(f"   BlockModel records: {block_count}")
        
        # Check TransactionModel table  
        tx_count = TransactionModel.query.count()
        print(f"   TransactionModel records: {tx_count}")
        
        # Check BlockchainTransaction table
        from blockchain_transaction import BlockchainTransaction as BT
        bt_count = BT.query.count()
        print(f"   BlockchainTransaction records: {bt_count}")
        
        return True
        
    except Exception as e:
        print(f"❌ Database model check failed: {e}")
        return False

def main():
    """Main fix function"""
    
    print("🚀 Starting comprehensive cash claim fix...")
    
    try:
        from app import app
        with app.app_context():
            
            # 1. Fix user timestamps properly
            if not fix_user_timestamps_properly():
                print("❌ Failed to fix timestamps")
                return
            
            # 2. Check blockchain state
            if not check_blockchain_state():
                print("❌ Blockchain state check failed")
                return
            
            # 3. Initialize blockchain if needed
            if not initialize_blockchain_if_needed():
                print("❌ Blockchain initialization failed")
                return
            
            # 4. Test transaction creation
            if not test_transaction_creation():
                print("❌ Transaction test failed")
                return
            
            # 5. Check database models
            if not check_database_models():
                print("❌ Database model check failed")
                return
            
            print("\n🎯 All checks passed! Cash claim should work now.")
            print("   - User timestamps fixed")
            print("   - Blockchain initialized") 
            print("   - Transaction creation working")
            print("   - Database models accessible")
            
    except Exception as e:
        print(f"❌ Critical error: {e}")

if __name__ == "__main__":
    main()
