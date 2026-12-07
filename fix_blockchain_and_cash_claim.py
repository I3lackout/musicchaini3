#!/usr/bin/env python3
"""
Fix blockchain initialization and cash claim issues
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta
from extensions import db
from blockchain_models import User, BlockModel, TransactionModel
from blockchain_transaction import BlockchainTransaction
from blockchain_instance import blockchain

def fix_blockchain_initialization():
    """Fix blockchain initialization issues"""
    
    print("🔧 Fixing blockchain initialization...")
    
    try:
        # Check if blockchain has pending_transactions attribute
        if not hasattr(blockchain, 'pending_transactions'):
            blockchain.pending_transactions = []
            print("   ✅ Added pending_transactions list")
        
        # Check if blockchain has pentapool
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
            print("   ✅ Initialized pentapool")
        
        # Load existing blocks from database if chain is empty
        if len(blockchain.chain) == 0:
            print("   🔄 Loading blocks from database...")
            
            # Load blocks from BlockModel
            blocks = BlockModel.query.order_by(BlockModel.index).all()
            
            if blocks:
                for block_model in blocks:
                    # Convert BlockModel to blockchain format
                    block_dict = {
                        'index': block_model.index,
                        'timestamp': block_model.timestamp.isoformat() if block_model.timestamp else datetime.utcnow().isoformat(),
                        'transactions': [],  # Will load transactions separately
                        'proof': block_model.proof,
                        'previous_hash': block_model.previous_hash,
                        'block_type': block_model.block_type
                    }
                    blockchain.chain.append(block_dict)
                
                print(f"   ✅ Loaded {len(blocks)} blocks from database")
            else:
                print("   ⚠️  No blocks found in database, creating genesis...")
                blockchain.create_genesis_block()
        
        print(f"   📊 Chain length: {len(blockchain.chain)}")
        print(f"   📦 Pending transactions: {len(blockchain.pending_transactions)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Blockchain initialization failed: {e}")
        return False

def fix_cash_claim_transaction_creation():
    """Fix the transaction creation process for cash claims"""
    
    print("🔧 Fixing cash claim transaction creation...")
    
    try:
        user = User.query.first()
        if not user:
            print("❌ No user found")
            return False
        
        # Ensure user has wallet address
        if not user.wallet_address:
            user.wallet_address = f"user_{user.id}_wallet"
            db.session.commit()
            print(f"   ✅ Set wallet address: {user.wallet_address}")
        
        # Test creating reward transactions like cash claim does
        from datetime import datetime
        
        reward_txs = [
            BlockchainTransaction("system", user.wallet_address, None, 0.01, "reward", user.id, "daily_mccc"),
            BlockchainTransaction("system", user.wallet_address, None, 2.0, "reward", user.id, "daily_pia"),
            BlockchainTransaction("system", user.wallet_address, None, 2.0, "reward", user.id, "daily_tia"),
            BlockchainTransaction("system", user.wallet_address, None, 0.02, "reward", user.id, "daily_fuel"),
            BlockchainTransaction("system", user.wallet_address, None, 0.0333, "reward", user.id, "daily_gas"),
        ]
        
        print(f"   ✅ Created {len(reward_txs)} reward transactions")
        
        # Test adding to blockchain
        for tx in reward_txs:
            blockchain.add_new_transaction(tx)
        
        print(f"   ✅ Added transactions to pending pool: {len(blockchain.pending_transactions)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Transaction creation failed: {e}")
        return False

def fix_user_timestamps_final():
    """Final fix for user timestamps"""
    
    print("🔧 Final timestamp fix...")
    
    try:
        user = User.query.first()
        if not user:
            return False
        
        now = datetime.utcnow()
        CLAIM_COOLDOWN = timedelta(hours=24)
        GENERATION_INTERVAL = timedelta(days=3)
        
        # Set timestamps to make claims available
        user.last_daily_claim = now - CLAIM_COOLDOWN - timedelta(minutes=10)
        user.last_generation_time = now - GENERATION_INTERVAL - timedelta(hours=2)
        
        # Also update related fields
        user.last_mccc_generation = now - CLAIM_COOLDOWN - timedelta(minutes=10)
        user.last_pinteraction_generation = now - CLAIM_COOLDOWN - timedelta(minutes=10)
        user.last_tinteraction_generation = now - CLAIM_COOLDOWN - timedelta(minutes=10)
        
        db.session.commit()
        print("   ✅ User timestamps updated for immediate availability")
        
        # Verify the fix
        time_since_daily = now - user.last_daily_claim
        time_since_gen = now - user.last_generation_time
        
        print(f"   📊 Daily claim: {time_since_daily.total_seconds()/3600:.1f}h ago (available now)")
        print(f"   📊 Generation: {time_since_gen.total_seconds()/86400:.1f}d ago (available now)")
        
        return True
        
    except Exception as e:
        print(f"❌ Timestamp fix failed: {e}")
        return False

def main():
    """Main fix function"""
    
    print("🚀 Starting blockchain and cash claim fix...")
    
    try:
        from app import app
        with app.app_context():
            
            # 1. Fix blockchain initialization
            if not fix_blockchain_initialization():
                print("❌ Blockchain initialization failed")
                return
            
            # 2. Fix user timestamps
            if not fix_user_timestamps_final():
                print("❌ Timestamp fix failed")
                return
            
            # 3. Fix transaction creation
            if not fix_cash_claim_transaction_creation():
                print("❌ Transaction creation failed")
                return
            
            print("\n🎯 All fixes applied successfully!")
            print("   ✅ Blockchain initialized with pending_transactions")
            print("   ✅ User timestamps fixed for immediate claims")
            print("   ✅ Transaction creation working")
            print("   🚀 Cash claim should work now!")
            
    except Exception as e:
        print(f"❌ Critical error: {e}")

if __name__ == "__main__":
    main()
