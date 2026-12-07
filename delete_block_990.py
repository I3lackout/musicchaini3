#!/usr/bin/env python3
"""
Script to delete blockchain block #990
"""

from app import app
from extensions import db
from blockchain_models import BlockModel, TransactionModel

def delete_block_990():
    with app.app_context():
        # Find block #990
        block = BlockModel.query.filter_by(index=990).first()
        if block:
            print(f"Found block #990: ID={block.id}, type={block.block_type}, hash={block.hash}")
            
            # Delete associated transactions first
            transactions = TransactionModel.query.filter_by(block_id=block.id).all()
            print(f"Found {len(transactions)} transactions to delete:")
            for tx in transactions:
                print(f"  - TX: {tx.tx_type} from {tx.from_user} to {tx.to_user}")
            
            TransactionModel.query.filter_by(block_id=block.id).delete()
            
            # Delete dependent records from i3_subblock table
            try:
                from blockchain_models import I3SubBlock
                subblocks = I3SubBlock.query.filter_by(pentablock_id=block.id).all()
                print(f"Found {len(subblocks)} i3_subblock records to delete")
                I3SubBlock.query.filter_by(pentablock_id=block.id).delete()
            except ImportError:
                print("I3SubBlock model not found, skipping...")
            
            # Delete the block
            db.session.delete(block)
            db.session.commit()
            
            print("Block #990 and its dependent records have been deleted successfully")
        else:
            print("Block #990 not found")

if __name__ == "__main__":
    delete_block_990()
