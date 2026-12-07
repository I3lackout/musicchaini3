#!/usr/bin/env python3
"""
Recreate genesis blocks with real transactions from tx_blockchain.py specification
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
import json

def compute_block_hash(block):
    """Compute hash for a block using the same method as tx_blockchain.py"""
    block_data = {
        "index": block.index,
        "timestamp": block.timestamp.isoformat() if block.timestamp else datetime.utcnow().isoformat(),
        "previous_hash": block.previous_hash or "0",
        "proof": block.proof or 100,
        "block_type": block.block_type,
        "nonce": block.nonce
    }
    block_copy = {k: block_data[k] for k in sorted(block_data)}
    block_string = json.dumps(block_copy, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(block_string.encode("utf-8")).hexdigest()

def create_genesis_blocks():
    """Create genesis blocks with transactions matching tx_blockchain.py specification"""
    
    print("🔧 Creating genesis blocks with real transactions from tx_blockchain.py...")
    
    with app.app_context():
        try:
            # Check if blocks already exist
            existing_blocks = db.session.query(BlockModel).count()
            if existing_blocks > 0:
                print(f"⚠️  {existing_blocks} blocks already exist. Delete them first!")
                return False
            
            # ----------------- Block 0 (genesis-pentablock) -----------------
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
            genesis_block.hash = compute_block_hash(genesis_block)
            db.session.add(genesis_block)
            db.session.commit()
            print(f"  ✅ Created Genesis Block #0 with hash: {genesis_block.hash[:12]}...")
            
            # Add transactions for Block 0
            tx0 = [
                TransactionModel(tx_type="genesis_reward", amount=31.0, block_id=genesis_block.id, to_user=2),
                TransactionModel(tx_type="genesis_reward", amount=213.0, block_id=genesis_block.id, to_user=2),
                TransactionModel(tx_type="genesis_cost", amount=103.0, block_id=genesis_block.id, to_user=2),
                TransactionModel(tx_type="genesis_cost", amount=301.0, block_id=genesis_block.id, to_user=2)
            ]
            db.session.add_all(tx0)
            db.session.commit()
            print(f"  ✅ Added {len(tx0)} transactions to Block #0")
            
            # ----------------- Block 1 (pentablock) -----------------
            print("\n📦 Creating Genesis Block #1 (pentablock)...")
            genesis_pentablock = BlockModel(
                index=1,
                timestamp=datetime.utcnow(),
                previous_hash=genesis_block.hash,
                proof=100,
                block_type="pentablock",
                nonce=0,
                hash=""
            )
            genesis_pentablock.hash = compute_block_hash(genesis_pentablock)
            db.session.add(genesis_pentablock)
            db.session.commit()
            print(f"  ✅ Created Genesis Block #1 with hash: {genesis_pentablock.hash[:12]}...")
            
            # Add transactions for Block 1
            tx1 = [
                TransactionModel(tx_type="penta_seed_fuel", amount=31.0, block_id=genesis_pentablock.id, to_user=2),
                TransactionModel(tx_type="penta_seed_gas", amount=93.0, block_id=genesis_pentablock.id, to_user=2),
                TransactionModel(tx_type="penta_seed_mccc", amount=52.0, block_id=genesis_pentablock.id, to_user=2)
            ]
            db.session.add_all(tx1)
            db.session.commit()
            print(f"  ✅ Added {len(tx1)} transactions to Block #1")
            
            # ----------------- Block 2 (itc-genesis) -----------------
            print("\n📦 Creating Genesis Block #2 (itc-genesis)...")
            remaining_itc = 31.0
            remaining_mccc = 213.0 - 52.0
            
            genesis_itcblock = BlockModel(
                index=2,
                timestamp=datetime.utcnow(),
                previous_hash=genesis_pentablock.hash,
                proof=100,
                block_type="itc-genesis",
                nonce=31,
                hash=""
            )
            genesis_itcblock.hash = compute_block_hash(genesis_itcblock)
            db.session.add(genesis_itcblock)
            db.session.commit()
            print(f"  ✅ Created Genesis Block #2 with hash: {genesis_itcblock.hash[:12]}...")
            
            # Add transactions for Block 2
            tx2 = [
                TransactionModel(tx_type="genesis_reward", amount=remaining_itc, block_id=genesis_itcblock.id, to_user=2),
                TransactionModel(tx_type="genesis_reward", amount=remaining_mccc, block_id=genesis_itcblock.id, to_user=2)
            ]
            db.session.add_all(tx2)
            db.session.commit()
            print(f"  ✅ Added {len(tx2)} transactions to Block #2")
            
            print("\n✅ All genesis blocks and transactions created successfully!")
            print(f"   - Block #0: genesis-pentablock with {len(tx0)} transactions")
            print(f"   - Block #1: pentablock with {len(tx1)} transactions")
            print(f"   - Block #2: itc-genesis with {len(tx2)} transactions")
            return True
            
        except Exception as e:
            print(f"❌ Error creating genesis blocks: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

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
