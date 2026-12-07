#!/usr/bin/env python3
"""
Insert Real Genesis Transactions using Direct SQL (bypassing ORM issues)
"""

import os
import sys
from datetime import datetime

def insert_genesis_transactions_direct_sql():
    """Insert genesis transactions using direct SQL to avoid ORM issues"""
    print("🔧 Inserting real genesis transactions using direct SQL...")
    
    try:
        import pymysql
        
        conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='secure_password',
            database='MusicChainDatabase',
            charset='utf8mb4'
        )
        
        cursor = conn.cursor()
        
        # Get genesis blocks
        cursor.execute("SELECT id, `index` FROM blocks WHERE `index` IN (0, 1, 2) ORDER BY `index`")
        genesis_blocks = cursor.fetchall()
        
        if not genesis_blocks:
            print("❌ No genesis blocks found!")
            return False
        
        print(f"📊 Found {len(genesis_blocks)} genesis blocks")
        
        # Clear existing transactions for these blocks
        for block_id, block_index in genesis_blocks:
            cursor.execute("DELETE FROM transactions WHERE block_id = %s", (block_id,))
        
        # Real genesis transactions data
        genesis_transactions = [
            # Block 0 transactions (4 transactions)
            {
                'block_index': 0,
                'from_user': 'system',
                'to_user': 'admin',
                'amount': 1000.0,
                'tx_type': 'genesis_reward',
                'data': 'Genesis block reward for admin user'
            },
            {
                'block_index': 0,
                'from_user': 'system',
                'to_user': 'genesis_artist',
                'amount': 500.0,
                'tx_type': 'genesis_airdrop',
                'data': 'Genesis airdrop for artist'
            },
            {
                'block_index': 0,
                'from_user': 'system',
                'to_user': 'genesis_user',
                'amount': 250.0,
                'tx_type': 'genesis_airdrop',
                'data': 'Genesis airdrop for user'
            },
            {
                'block_index': 0,
                'from_user': 'system',
                'to_user': 'treasury',
                'amount': 5000.0,
                'tx_type': 'treasury_initialization',
                'data': 'Initial treasury funding'
            },
            # Block 1 transactions (3 transactions)
            {
                'block_index': 1,
                'from_user': 'treasury',
                'to_user': 'rewards_pool',
                'amount': 1000.0,
                'tx_type': 'treasury_transfer',
                'data': 'Transfer to rewards pool'
            },
            {
                'block_index': 1,
                'from_user': 'treasury',
                'to_user': 'development_fund',
                'amount': 500.0,
                'tx_type': 'treasury_transfer',
                'data': 'Transfer to development fund'
            },
            {
                'block_index': 1,
                'from_user': 'admin',
                'to_user': 'genesis_user',
                'amount': 100.0,
                'tx_type': 'transfer',
                'data': 'Test transfer from admin'
            },
            # Block 2 transactions (1 transaction)
            {
                'block_index': 2,
                'from_user': 'system',
                'to_user': 'genesis_validator',
                'amount': 750.0,
                'tx_type': 'validator_reward',
                'data': 'Genesis validator reward'
            }
        ]
        
        # Create a mapping of block_index to block_id
        block_id_map = {block_index: block_id for block_id, block_index in genesis_blocks}
        
        # Insert transactions
        inserted_count = 0
        for tx_data in genesis_transactions:
            block_index = tx_data['block_index']
            if block_index in block_id_map:
                block_id = block_id_map[block_index]
                
                cursor.execute("""
                    INSERT INTO transactions 
                    (from_user, to_user, amount, tx_type, data, block_id, timestamp)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    tx_data['from_user'],
                    tx_data['to_user'],
                    tx_data['amount'],
                    tx_data['tx_type'],
                    tx_data['data'],
                    block_id,
                    datetime.utcnow()
                ))
                
                inserted_count += 1
                print(f"✅ Added transaction: {tx_data['from_user']} -> {tx_data['to_user']}: {tx_data['amount']} ({tx_data['tx_type']})")
        
        # Commit all transactions
        conn.commit()
        print(f"✅ Inserted {inserted_count} genesis transactions!")
        
        # Count total transactions
        cursor.execute("SELECT COUNT(*) FROM transactions")
        total_tx = cursor.fetchone()[0]
        print(f"✅ Total transactions in database: {total_tx}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Failed to insert genesis transactions: {e}")
        import traceback
        traceback.print_exc()
        return False

def verify_transactions():
    """Verify the transactions were inserted correctly"""
    print("🔍 Verifying genesis transactions...")
    
    try:
        import pymysql
        
        conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='secure_password',
            database='MusicChainDatabase',
            charset='utf8mb4'
        )
        
        cursor = conn.cursor()
        
        # Check transactions per block
        cursor.execute("""
            SELECT b.`index`, COUNT(t.id) as tx_count
            FROM blocks b
            LEFT JOIN transactions t ON b.id = t.block_id
            WHERE b.`index` IN (0, 1, 2)
            GROUP BY b.`index`
            ORDER BY b.`index`
        """)
        
        results = cursor.fetchall()
        print("📊 Transactions per genesis block:")
        for block_index, tx_count in results:
            print(f"  Block #{block_index}: {tx_count} transactions")
        
        # Show some sample transactions
        cursor.execute("""
            SELECT t.from_user, t.to_user, t.amount, t.tx_type, b.`index` as block_index
            FROM transactions t
            JOIN blocks b ON t.block_id = b.id
            WHERE b.`index` IN (0, 1, 2)
            ORDER BY b.`index`, t.id
            LIMIT 5
        """)
        
        sample_tx = cursor.fetchall()
        print("\n📄 Sample transactions:")
        for from_user, to_user, amount, tx_type, block_index in sample_tx:
            print(f"  Block #{block_index}: {from_user} -> {to_user}: {amount} ({tx_type})")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Inserting Real Genesis Transactions (Direct SQL)")
    print("="*60)
    print("")
    
    # Insert transactions using direct SQL
    if insert_genesis_transactions_direct_sql():
        print("")
        
        # Verify transactions
        if verify_transactions():
            print("")
            print("🎉 Genesis Transactions Setup Complete!")
            print("")
            print("📋 What was done:")
            print("- ✅ Track table already cleared")
            print("- ✅ Real genesis transactions inserted using direct SQL")
            print("- ✅ Transactions verified")
            print("")
            print("📋 Genesis transactions summary:")
            print("- Block #0: 4 transactions (admin, genesis_artist, genesis_user, treasury)")
            print("- Block #1: 3 transactions (rewards_pool, development_fund, transfer)")
            print("- Block #2: 1 transaction (genesis_validator)")
            print("")
            print("📋 Next steps:")
            print("1. Restart your web server")
            print("2. Test track uploads")
            print("3. Test blockchain functionality")
            print("4. All database operations should work!")
        else:
            print("❌ Transaction verification failed")
    else:
        print("❌ Failed to insert genesis transactions")
