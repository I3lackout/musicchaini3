#!/usr/bin/env python3
"""
Recreate genesis blocks with proper transactions after blockchain reset
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import BlockModel, TransactionModel
from sqlalchemy import text
from datetime import datetime
import hashlib

def compute_hash_function(block):
    """Compute hash for a block"""
    block_data = {
        "index": block.index,
        "timestamp": block.timestamp.isoformat() if block.timestamp else datetime.utcnow().isoformat(),
        "previous_hash": block.previous_hash or "0",
        "proof": block.proof or 100,
        "block_type": getattr(block, 'block_type', None) or getattr(block, 'type', None),
        "creator_id": block.creator_id
    }
    block_json = str(block_data).encode()
    return hashlib.sha256(block_json).hexdigest()

def create_genesis_blocks():
    """Create genesis blocks with proper transactions"""
    
    print("🔧 Creating genesis blocks with proper transactions...")
    
    with app.app_context():
        try:
            # Check if blocks already exist
            existing_blocks = db.session.query(BlockModel).count()
            if existing_blocks > 0:
                print(f"⚠️  {existing_blocks} blocks already exist. Delete them first!")
                return False
            
            # Create genesis block #0 (ithree-genesis)
            print("\n📦 Creating Genesis Block #0 (ithree-genesis)...")
            genesis_0 = BlockModel(
                index=0,
                timestamp=datetime.utcnow(),
                previous_hash="0",
                proof=100,
                nonce=0,
                block_type="ithree-genesis",
                creator_id=0,
                hash=""
            )
            genesis_0.hash = compute_hash_function(genesis_0)
            db.session.add(genesis_0)
            db.session.commit()
            print(f"  ✅ Created Genesis Block #0 with hash: {genesis_0.hash[:12]}...")
            
            # Add transactions for genesis block #0
            add_genesis_transactions(genesis_0, 0)
            
            # Create genesis block #1 (pentablock-genesis)
            print("\n📦 Creating Genesis Block #1 (pentablock-genesis)...")
            genesis_1 = BlockModel(
                index=1,
                timestamp=datetime.utcnow(),
                previous_hash=genesis_0.hash,
                proof=133,
                nonce=13,
                block_type="genesispentablock",
                creator_id=0,
                hash=""
            )
            genesis_1.hash = compute_hash_function(genesis_1)
            db.session.add(genesis_1)
            db.session.commit()
            print(f"  ✅ Created Genesis Block #1 with hash: {genesis_1.hash[:12]}...")
            
            # Add transactions for genesis block #1
            add_genesis_transactions(genesis_1, 1)
            
            # Create genesis block #2 (itc-genesis)
            print("\n📦 Creating Genesis Block #2 (itc-genesis)...")
            genesis_2 = BlockModel(
                index=2,
                timestamp=datetime.utcnow(),
                previous_hash=genesis_1.hash,
                proof=200,
                nonce=31,
                block_type="itc-genesis",
                creator_id=0,
                hash=""
            )
            genesis_2.hash = compute_hash_function(genesis_2)
            db.session.add(genesis_2)
            db.session.commit()
            print(f"  ✅ Created Genesis Block #2 with hash: {genesis_2.hash[:12]}...")
            
            # Add transactions for genesis block #2
            add_genesis_transactions(genesis_2, 2)
            
            print("\n✅ All genesis blocks created successfully!")
            return True
            
        except Exception as e:
            print(f"❌ Error creating genesis blocks: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

def add_genesis_transactions(block, block_index):
    """Add transactions to a genesis block"""
    
    print(f"  📝 Adding transactions to Block #{block_index}...")
    
    try:
        # Get next transaction ID
        result = db.session.execute(text("SELECT COALESCE(MAX(id), 0) FROM transactions"))
        next_tx_id = result.scalar() + 1
        
        transactions = []
        
        if block_index == 0:  # ithree-genesis
            transactions = [
                TransactionModel(
                    id=next_tx_id,
                    tx_type="genesis_reward",
                    from_user="system",
                    to_user="musicchain",
                    amount=1000000,
                    timestamp=datetime.utcnow(),
                    block_id=block.id,
                    block_type="ithree-genesis"
                )
            ]
            next_tx_id += 1
            
        elif block_index == 1:  # pentablock-genesis
            transactions = [
                TransactionModel(
                    id=next_tx_id,
                    tx_type="genesis_reward",
                    from_user="system",
                    to_user="musicchain",
                    amount=500000,
                    timestamp=datetime.utcnow(),
                    block_id=block.id,
                    block_type="pentablock-genesis"
                )
            ]
            next_tx_id += 1
            
        elif block_index == 2:  # itc-genesis
            transactions = [
                TransactionModel(
                    id=next_tx_id,
                    tx_type="genesis_reward",
                    from_user="system",
                    to_user="musicchain",
                    amount=1000000,
                    timestamp=datetime.utcnow(),
                    block_id=block.id,
                    block_type="itc-genesis"
                ),
                TransactionModel(
                    id=next_tx_id + 1,
                    tx_type="genesis_mint",
                    from_user="system",
                    to_user="itc_treasury",
                    amount=10000000,
                    timestamp=datetime.utcnow(),
                    block_id=block.id,
                    block_type="itc-genesis"
                )
            ]
        
        for tx in transactions:
            db.session.add(tx)
        
        db.session.commit()
        print(f"    ✅ Added {len(transactions)} transaction(s)")
        
    except Exception as e:
        print(f"    ❌ Error adding transactions: {e}")
        import traceback
        traceback.print_exc()
        db.session.rollback()

if __name__ == '__main__':
    try:
        success = create_genesis_blocks()
        if success:
            print("\n🎉 Genesis blocks recreated successfully!")
            sys.exit(0)
        else:
            print("\n❌ Failed to recreate genesis blocks")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
