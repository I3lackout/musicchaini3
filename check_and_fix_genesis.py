#!/usr/bin/env python3
"""
Check current blocks and recreate genesis blocks if needed
"""
import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import BlockModel, TransactionModel
from datetime import datetime

def check_blocks():
    """Check what blocks currently exist"""
    with app.app_context():
        blocks = db.session.query(BlockModel).order_by(BlockModel.index).all()
        print(f"Total blocks in database: {len(blocks)}")
        
        block_info = []
        for block in blocks:
            # Access attributes before session closes
            info = {
                'index': block.index,
                'block_type': block.block_type,
                'hash': block.hash[:12] + "..."
            }
            block_info.append(info)
            print(f"  Block #{info['index']}: {info['block_type']} - hash: {info['hash']}")
        
        return block_info

def recreate_genesis():
    """Recreate genesis blocks with correct types"""
    with app.app_context():
        # Delete existing blocks and transactions
        print("\n🗑️  Deleting existing blocks and transactions...")
        db.session.query(TransactionModel).delete()
        db.session.query(BlockModel).delete()
        db.session.commit()
        
        # Create Block #0 (genesis-pentablock)
        print("\n📦 Creating Genesis Block #0 (genesis-pentablock)...")
        genesis_block = BlockModel(
            index=0,
            timestamp=datetime.utcnow(),
            previous_hash="0",
            proof=100,
            block_type="genesis-pentablock",
            nonce=13,
            hash=""
        )
        db.session.add(genesis_block)
        db.session.flush()
        
        # Calculate hash
        genesis_block.hash = genesis_block.calculate_hash()
        db.session.commit()
        
        # Add transactions to Block #0
        tx0 = [
            TransactionModel(tx_type="genesis_reward", amount=31.0, block_id=genesis_block.id, to_user=2),
            TransactionModel(tx_type="genesis_reward", amount=213.0, block_id=genesis_block.id, to_user=2),
            TransactionModel(tx_type="genesis_cost", amount=103.0, block_id=genesis_block.id, to_user=2),
            TransactionModel(tx_type="genesis_cost", amount=301.0, block_id=genesis_block.id, to_user=2)
        ]
        for tx in tx0:
            db.session.add(tx)
        db.session.commit()
        
        print(f"  ✅ Created Genesis Block #0 with hash: {genesis_block.hash[:12]}...")
        print(f"  ✅ Added {len(tx0)} transactions to Block #0")
        
        # Create Block #1 (pentablock)
        print("\n📦 Creating Genesis Block #1 (pentablock)...")
        block1 = BlockModel(
            index=1,
            timestamp=datetime.utcnow(),
            previous_hash=genesis_block.hash,
            proof=200,
            block_type="pentablock",
            nonce=7,
            hash=""
        )
        db.session.add(block1)
        db.session.flush()
        block1.hash = block1.calculate_hash()
        db.session.commit()
        
        # Add transactions to Block #1
        tx1 = [
            TransactionModel(tx_type="system_init", amount=50.0, block_id=block1.id, to_user=2),
            TransactionModel(tx_type="system_init", amount=100.0, block_id=block1.id, to_user=2),
            TransactionModel(tx_type="system_init", amount=75.0, block_id=block1.id, to_user=2)
        ]
        for tx in tx1:
            db.session.add(tx)
        db.session.commit()
        
        print(f"  ✅ Created Genesis Block #1 with hash: {block1.hash[:12]}...")
        print(f"  ✅ Added {len(tx1)} transactions to Block #1")
        
        # Create Block #2 (itc-genesis)
        print("\n📦 Creating Genesis Block #2 (itc-genesis)...")
        block2 = BlockModel(
            index=2,
            timestamp=datetime.utcnow(),
            previous_hash=block1.hash,
            proof=300,
            block_type="itc-genesis",
            nonce=3,
            hash=""
        )
        db.session.add(block2)
        db.session.flush()
        block2.hash = block2.calculate_hash()
        db.session.commit()
        
        # Add transactions to Block #2
        tx2 = [
            TransactionModel(tx_type="itc_allocation", amount=1000.0, block_id=block2.id, to_user=2),
            TransactionModel(tx_type="itc_allocation", amount=500.0, block_id=block2.id, to_user=2)
        ]
        for tx in tx2:
            db.session.add(tx)
        db.session.commit()
        
        print(f"  ✅ Created Genesis Block #2 with hash: {block2.hash[:12]}...")
        print(f"  ✅ Added {len(tx2)} transactions to Block #2")
        
        print("\n✅ All genesis blocks and transactions created successfully!")
        print(f"   - Block #0: genesis-pentablock with {len(tx0)} transactions")
        print(f"   - Block #1: pentablock with {len(tx1)} transactions")
        print(f"   - Block #2: itc-genesis with {len(tx2)} transactions")

if __name__ == "__main__":
    print("=" * 60)
    print("GENESIS BLOCK CHECK AND FIX")
    print("=" * 60)
    
    block_info = check_blocks()
    
    # Check if we have the correct genesis blocks
    has_genesis_pentablock = any(b['block_type'] == "genesis-pentablock" for b in block_info)
    has_pentablock = any(b['block_type'] == "pentablock" for b in block_info)
    has_itc_genesis = any(b['block_type'] == "itc-genesis" for b in block_info)
    
    print(f"\n📊 Genesis Block Status:")
    print(f"  - genesis-pentablock: {'✅' if has_genesis_pentablock else '❌'}")
    print(f"  - pentablock: {'✅' if has_pentablock else '❌'}")
    print(f"  - itc-genesis: {'✅' if has_itc_genesis else '❌'}")
    
    if not (has_genesis_pentablock and has_pentablock and has_itc_genesis):
        print("\n⚠️  Missing genesis blocks! Recreating...")
        recreate_genesis()
    else:
        print("\n✅ All genesis blocks present!")
