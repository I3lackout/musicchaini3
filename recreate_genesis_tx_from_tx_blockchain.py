#!/usr/bin/env python3
"""
Recreate Genesis Block Transactions from TxBlockchain
- Delete existing transactions for genesis blocks
- Recreate transactions using tx_blockchain.create_genesis_blocks()
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import BlockModel, TransactionModel
from tx_blockchain import TxBlockchain

def recreate_genesis_transactions():
    """Recreate genesis block transactions using tx_blockchain"""
    with app.app_context():
        print("=" * 60)
        print("RECREATING GENESIS BLOCK TRANSACTIONS")
        print("=" * 60)
        
        # Get first 3 blocks
        blocks = db.session.query(BlockModel).order_by(BlockModel.index).limit(3).all()
        
        print("\nCurrent genesis blocks:")
        for block in blocks:
            tx_count = db.session.query(TransactionModel).filter_by(block_id=block.id).count()
            print(f"  Block #{block.index} ({block.block_type}): {tx_count} transactions")
        
        # Delete existing transactions for genesis blocks
        print("\nDeleting existing transactions for genesis blocks...")
        for block in blocks:
            txs = db.session.query(TransactionModel).filter_by(block_id=block.id).all()
            if txs:
                print(f"  Deleting {len(txs)} transactions from Block #{block.index}")
                for tx in txs:
                    db.session.delete(tx)
        
        db.session.commit()
        print("✅ Existing transactions deleted")
        
        # Recreate transactions using tx_blockchain
        print("\nRecreating transactions using tx_blockchain.create_genesis_blocks()...")
        tx_blockchain = TxBlockchain(use_db=True, db_session=db.session)
        
        # Call create_genesis_blocks which will add transactions
        try:
            genesis_block, genesis_pentablock, genesis_itcblock = tx_blockchain.create_genesis_blocks()
            print("\n✅ Genesis transactions recreated successfully!")
        except Exception as e:
            print(f"\n❌ Error recreating genesis transactions: {e}")
            import traceback
            traceback.print_exc()
            return
        
        # Verify transactions
        print("\n" + "=" * 60)
        print("Verifying new transactions:")
        print("=" * 60)
        
        blocks = db.session.query(BlockModel).order_by(BlockModel.index).limit(3).all()
        for block in blocks:
            txs = db.session.query(TransactionModel).filter_by(block_id=block.id).all()
            print(f"\nBlock #{block.index} ({block.block_type}): {len(txs)} transactions")
            for tx in txs:
                print(f"  - {tx.tx_type}: {tx.amount}")
        
        print("\n✅ All genesis block transactions recreated successfully!")

if __name__ == "__main__":
    recreate_genesis_transactions()
