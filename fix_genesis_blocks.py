#!/usr/bin/env python3
"""
Fix genesis blocks with proper names and transactions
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
import traceback

def fix_genesis_blocks():
    """Fix genesis blocks with proper names and transactions"""
    
    print("🔧 Fixing genesis blocks with proper names and transactions...")
    
    with app.app_context():
        try:
            # Get existing blocks
            blocks = db.session.query(BlockModel).order_by(BlockModel.index).all()
            
            if not blocks:
                print("❌ No blocks found. Run comprehensive_blockchain_fix.py first!")
                return False
            
            print(f"📦 Found {len(blocks)} blocks")
            
            # Fix each genesis block
            for i, block in enumerate(blocks):
                print(f"\n🔧 Fixing Block #{block.index}...")
                
                # Update block type
                if block.index == 0:
                    block.block_type = "ithree-genesis"
                    print(f"  ✅ Set block_type to 'ithree-genesis'")
                elif block.index == 1:
                    block.block_type = "pentablock-genesis"
                    print(f"  ✅ Set block_type to 'pentablock-genesis'")
                elif block.index == 2:
                    block.block_type = "itc-genesis"
                    print(f"  ✅ Set block_type to 'itc-genesis'")
                
                # Update hash if needed
                if not block.hash or block.hash == "":
                    import hashlib
                    block_data = {
                        "index": block.index,
                        "timestamp": block.timestamp.isoformat() if block.timestamp else datetime.utcnow().isoformat(),
                        "previous_hash": block.previous_hash or "0",
                        "proof": block.proof or 100,
                        "block_type": block.block_type,
                        "creator_id": block.creator_id
                    }
                    block_json = str(block_data).encode()
                    block.hash = hashlib.sha256(block_json).hexdigest()
                    print(f"  ✅ Updated hash: {block.hash[:12]}...")
                
                db.session.commit()
                
                # Add transactions for this block
                add_block_transactions(block)
            
            print("\n✅ All genesis blocks fixed!")
            return True
            
        except Exception as e:
            print(f"❌ Error fixing genesis blocks: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def add_block_transactions(block):
    """Add transactions to a genesis block"""
    
    print(f"  📝 Adding transactions to Block #{block.index}...")
    
    try:
        # Check if transactions already exist for this block
        existing_tx = db.session.query(TransactionModel).filter_by(block_id=block.id).count()
        if existing_tx > 0:
            print(f"    ℹ️  {existing_tx} transactions already exist")
            return
        
        # Get next transaction ID
        result = db.session.execute(text("SELECT COALESCE(MAX(id), 0) FROM transactions"))
        next_tx_id = result.scalar() + 1
        
        transactions = []
        
        if block.index == 0:  # ithree-genesis
            transactions = [
                TransactionModel(
                    id=next_tx_id,
                    tx_type="genesis_reward",
                    amount=31.0,
                    from_user=None,
                    to_user=1,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"GENESIS_REWARD-{next_tx_id}",
                    data='{"type": "genesis_reward", "source": "ithree-genesis"}',
                    user_id=1,
                    block_id=block.id
                ),
                TransactionModel(
                    id=next_tx_id + 1,
                    tx_type="genesis_reward",
                    amount=213.0,
                    from_user=None,
                    to_user=1,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"GENESIS_REWARD-{next_tx_id + 1}",
                    data='{"type": "genesis_reward", "source": "ithree-genesis"}',
                    user_id=1,
                    block_id=block.id
                ),
                TransactionModel(
                    id=next_tx_id + 2,
                    tx_type="genesis_cost",
                    amount=103.0,
                    from_user=1,
                    to_user=None,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"GENESIS_COST-{next_tx_id + 2}",
                    data='{"type": "genesis_cost", "source": "ithree-genesis"}',
                    user_id=1,
                    block_id=block.id
                ),
                TransactionModel(
                    id=next_tx_id + 3,
                    tx_type="genesis_cost",
                    amount=301.0,
                    from_user=1,
                    to_user=None,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"GENESIS_COST-{next_tx_id + 3}",
                    data='{"type": "genesis_cost", "source": "ithree-genesis"}',
                    user_id=1,
                    block_id=block.id
                )
            ]
            
        elif block.index == 1:  # pentablock-genesis
            transactions = [
                TransactionModel(
                    id=next_tx_id,
                    tx_type="penta_seed_fuel",
                    amount=31.0,
                    from_user=None,
                    to_user=1,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"PENTA_SEED_FUEL-{next_tx_id}",
                    data='{"type": "penta_seed_fuel", "source": "pentablock-genesis"}',
                    user_id=1,
                    block_id=block.id
                ),
                TransactionModel(
                    id=next_tx_id + 1,
                    tx_type="penta_seed_gas",
                    amount=93.0,
                    from_user=None,
                    to_user=1,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"PENTA_SEED_GAS-{next_tx_id + 1}",
                    data='{"type": "penta_seed_gas", "source": "pentablock-genesis"}',
                    user_id=1,
                    block_id=block.id
                ),
                TransactionModel(
                    id=next_tx_id + 2,
                    tx_type="penta_seed_mccc",
                    amount=52.0,
                    from_user=None,
                    to_user=1,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"PENTA_SEED_MCCC-{next_tx_id + 2}",
                    data='{"type": "penta_seed_mccc", "source": "pentablock-genesis"}',
                    user_id=1,
                    block_id=block.id
                )
            ]
            
        elif block.index == 2:  # itc-genesis
            remaining_itc = 31.0
            remaining_mccc = 213.0 - 52.0
            
            transactions = [
                TransactionModel(
                    id=next_tx_id,
                    tx_type="genesis_reward",
                    amount=remaining_itc,
                    from_user=None,
                    to_user=1,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"GENESIS_REWARD_ITC-{next_tx_id}",
                    data='{"type": "genesis_reward", "source": "itc-genesis", "token": "itc"}',
                    user_id=1,
                    block_id=block.id
                ),
                TransactionModel(
                    id=next_tx_id + 1,
                    tx_type="genesis_reward",
                    amount=remaining_mccc,
                    from_user=None,
                    to_user=1,
                    track_id=None,
                    timestamp=datetime.utcnow(),
                    tx_id=f"GENESIS_REWARD_MCCC-{next_tx_id + 1}",
                    data='{"type": "genesis_reward", "source": "itc-genesis", "token": "mccc"}',
                    user_id=1,
                    block_id=block.id
                )
            ]
        
        # Add transactions
        for tx in transactions:
            db.session.add(tx)
        
        db.session.commit()
        print(f"    ✅ Added {len(transactions)} transactions")
        
    except Exception as e:
        print(f"    ❌ Error adding transactions: {e}")
        traceback.print_exc()
        db.session.rollback()

def verify_genesis_blocks():
    """Verify genesis blocks are fixed"""
    
    print("\n🔍 Verifying genesis blocks...")
    
    with app.app_context():
        try:
            blocks = db.session.query(BlockModel).order_by(BlockModel.index).all()
            
            for block in blocks:
                tx_count = db.session.query(TransactionModel).filter_by(block_id=block.id).count()
                print(f"📦 Block #{block.index} ({block.block_type}): {tx_count} transactions")
                
                if tx_count > 0:
                    transactions = db.session.query(TransactionModel).filter_by(block_id=block.id).all()
                    for tx in transactions[:3]:  # Show first 3
                        print(f"    💱 {tx.tx_type}: {tx.amount}")
                    if tx_count > 3:
                        print(f"    ... and {tx_count - 3} more")
            
            print("✅ Genesis blocks verification completed!")
            
        except Exception as e:
            print(f"❌ Error verifying genesis blocks: {e}")
            traceback.print_exc()

def main():
    """Main function"""
    
    print("🚀 Starting genesis blocks fix...")
    
    # Fix genesis blocks
    blocks_fixed = fix_genesis_blocks()
    
    # Verify fixes
    verify_genesis_blocks()
    
    if blocks_fixed:
        print("\n🎉 Genesis blocks fix completed!")
        print("💡 Now you can run add_real_transactions.py to add more transactions.")
    else:
        print("\n⚠️  Some issues occurred. Check the logs above.")

if __name__ == "__main__":
    main()
