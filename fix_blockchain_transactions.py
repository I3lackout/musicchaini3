#!/usr/bin/env python3
"""
Quick fix to get blockchain transactions working without relationships
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from app import app
from extensions import db
from sqlalchemy import text

def get_blockchain_with_transactions():
    """
    Get blockchain blocks with their transactions using direct SQL queries
    """
    with app.app_context():
        # Get all blocks ordered by index
        blocks_query = text("""
            SELECT id, `index`, hash, previous_hash, timestamp, data, block_type
            FROM blocks 
            ORDER BY `index` ASC
        """)
        
        blocks = db.session.execute(blocks_query).fetchall()
        
        result = []
        for block in blocks:
            # Get transactions for this block
            tx_query = text("""
                SELECT id, from_user, to_user, track_id, amount, tx_type, user_id, timestamp, data, tx_id
                FROM transactions 
                WHERE block_id = :block_id
                ORDER BY id ASC
            """)
            
            transactions = db.session.execute(tx_query, {"block_id": block.id}).fetchall()
            
            # Convert to list of dicts
            tx_list = []
            for tx in transactions:
                tx_dict = {
                    'id': tx[0],
                    'from_user': tx[1],
                    'to_user': tx[2], 
                    'track_id': tx[3],
                    'amount': tx[4],
                    'tx_type': tx[5],
                    'user_id': tx[6],
                    'timestamp': tx[7],
                    'data': tx[8],
                    'tx_id': tx[9]
                }
                tx_list.append(tx_dict)
            
            # Create block dict with transactions
            block_dict = {
                'id': block[0],
                'index': block[1], 
                'hash': block[2],
                'previous_hash': block[3],
                'timestamp': block[4],
                'data': block[5],
                'block_type': block[6],
                'transactions_rel': tx_list  # Add transactions manually
            }
            result.append(block_dict)
        
        return result

if __name__ == "__main__":
    blocks = get_blockchain_with_transactions()
    print(f"📊 Found {len(blocks)} blocks with transactions")
    
    for block in blocks:
        print(f"\n🎧 Block #{block['index']} ({block['block_type']})")
        print(f"   Hash: {block['hash']}")
        print(f"   Transactions: {len(block['transactions_rel'])}")
        
        for tx in block['transactions_rel']:
            print(f"   📄 {tx['tx_type']}: {tx['from_user']} → {tx['to_user']} ({tx['amount']})")
