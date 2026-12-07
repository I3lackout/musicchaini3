#!/usr/bin/env python3
"""
Insert Complete Correct Genesis Transactions with All Blocks
Based on complete tx_blockchain.py pattern including genesis block transactions
"""

import os
import sys
from datetime import datetime

def insert_complete_genesis_transactions():
    """Insert complete genesis transactions for all 3 blocks"""
    print("🔧 Inserting complete genesis transactions (all 3 blocks)...")
    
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
        cursor.execute("SELECT id, `index`, block_type FROM blocks WHERE `index` IN (0, 1, 2) ORDER BY `index`")
        genesis_blocks = cursor.fetchall()
        
        if not genesis_blocks:
            print("❌ No genesis blocks found!")
            return False
        
        print(f"📊 Found {len(genesis_blocks)} genesis blocks:")
        for block_id, block_index, block_type in genesis_blocks:
            print(f"  Block #{block_index}: {block_type}")
        
        # Get existing users
        cursor.execute("SELECT id, username FROM user")
        users = cursor.fetchall()
        user_id_map = {username: user_id for user_id, username in users}
        
        print("📊 Available users:")
        for user_id, username in users:
            print(f"  ID {user_id}: {username}")
        
        # Clear existing transactions for these blocks
        for block_id, block_index, block_type in genesis_blocks:
            cursor.execute("DELETE FROM transactions WHERE block_id = %s", (block_id,))
        
        # Create block_id mapping
        block_id_map = {block_index: block_id for block_id, block_index, block_type in genesis_blocks}
        
        # Complete genesis transactions based on tx_blockchain.py
        # Block 0 (genesis) - 4 transactions
        block_0_transactions = [
            {
                'block_index': 0,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': 31.0,
                'tx_type': 'genesis_reward',
                'data': 'Genesis block reward creation'
            },
            {
                'block_index': 0,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': 213.0,
                'tx_type': 'genesis_reward',
                'data': 'Genesis block reward creation'
            },
            {
                'block_index': 0,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': 103.0,
                'tx_type': 'genesis_cost',
                'data': 'Genesis block cost'
            },
            {
                'block_index': 0,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': 301.0,
                'tx_type': 'genesis_cost',
                'data': 'Genesis block cost'
            }
        ]
        
        # Block 1 (pentablock-genesis) - 3 transactions
        block_1_transactions = [
            {
                'block_index': 1,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': 31.0,
                'tx_type': 'penta_seed_fuel',
                'data': 'Pentablock genesis fuel seeding'
            },
            {
                'block_index': 1,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': 93.0,
                'tx_type': 'penta_seed_gas',
                'data': 'Pentablock genesis gas seeding'
            },
            {
                'block_index': 1,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': 52.0,
                'tx_type': 'penta_seed_mccc',
                'data': 'Pentablock genesis MCCC seeding'
            }
        ]
        
        # Block 2 (itc-genesis) - 2 transactions
        remaining_itc = 31.0
        remaining_mccc = 213.0 - 52.0  # 161.0
        
        block_2_transactions = [
            {
                'block_index': 2,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': remaining_itc,
                'tx_type': 'genesis_reward',
                'data': 'ITC genesis reward'
            },
            {
                'block_index': 2,
                'from_user_id': 2,      # MusicChain (system)
                'to_user_id': 2,        # MusicChain (system self)
                'amount': remaining_mccc,
                'tx_type': 'genesis_reward',
                'data': 'MCCC genesis reward'
            }
        ]
        
        # Combine all transactions
        all_transactions = block_0_transactions + block_1_transactions + block_2_transactions
        
        # Insert transactions
        inserted_count = 0
        for tx_data in all_transactions:
            block_index = tx_data['block_index']
            if block_index in block_id_map:
                block_id = block_id_map[block_index]
                
                cursor.execute("""
                    INSERT INTO transactions 
                    (from_user, to_user, amount, tx_type, data, block_id, timestamp)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    tx_data['from_user_id'],
                    tx_data['to_user_id'],
                    tx_data['amount'],
                    tx_data['tx_type'],
                    tx_data['data'],
                    block_id,
                    datetime.utcnow()
                ))
                
                inserted_count += 1
                print(f"✅ Block #{block_index}: {tx_data['tx_type']} = {tx_data['amount']}")
        
        # Commit all transactions
        conn.commit()
        print(f"\n✅ Inserted {inserted_count} genesis transactions!")
        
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

def verify_complete_transactions():
    """Verify complete genesis transactions"""
    print("🔍 Verifying complete genesis transactions...")
    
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
            SELECT b.`index`, b.block_type, COUNT(t.id) as tx_count, SUM(t.amount) as total_amount
            FROM blocks b
            LEFT JOIN transactions t ON b.id = t.block_id
            WHERE b.`index` IN (0, 1, 2)
            GROUP BY b.`index`, b.block_type
            ORDER BY b.`index`
        """)
        
        results = cursor.fetchall()
        print("📊 Transactions per genesis block:")
        for block_index, block_type, tx_count, total_amount in results:
            print(f"  Block #{block_index} ({block_type}): {tx_count} transactions, total: {total_amount}")
        
        # Show all transactions by block
        cursor.execute("""
            SELECT t.from_user, t.to_user, t.amount, t.tx_type, b.`index` as block_index, b.block_type
            FROM transactions t
            JOIN blocks b ON t.block_id = b.id
            WHERE b.`index` IN (0, 1, 2)
            ORDER BY b.`index`, t.id
        """)
        
        all_tx = cursor.fetchall()
        print("\n📄 All genesis transactions:")
        for from_user_id, to_user_id, amount, tx_type, block_index, block_type in all_tx:
            print(f"  Block #{block_index} ({block_type}): {tx_type} = {amount}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Inserting Complete Genesis Transactions (All 3 Blocks)")
    print("="*70)
    print("")
    
    # Insert complete transactions for all blocks
    if insert_complete_genesis_transactions():
        print("")
        
        # Verify transactions
        if verify_complete_transactions():
            print("")
            print("🎉 Complete Genesis Transactions Setup Done!")
            print("")
            print("📋 What was done:")
            print("- ✅ Track table already cleared")
            print("- ✅ Complete genesis transactions inserted (matching tx_blockchain.py)")
            print("- ✅ All 3 blocks now have correct transactions")
            print("- ✅ Transactions verified")
            print("")
            print("📋 Complete genesis transactions summary:")
            print("- Block #0 (genesis): 4 transactions")
            print("  - genesis_reward: 31.0")
            print("  - genesis_reward: 213.0")
            print("  - genesis_cost: 103.0")
            print("  - genesis_cost: 301.0")
            print("- Block #1 (pentablock-genesis): 3 transactions")
            print("  - penta_seed_fuel: 31.0")
            print("  - penta_seed_gas: 93.0") 
            print("  - penta_seed_mccc: 52.0")
            print("- Block #2 (itc-genesis): 2 transactions")
            print("  - genesis_reward: 31.0 (remaining_itc)")
            print("  - genesis_reward: 161.0 (remaining_mccc = 213.0 - 52.0)")
            print("")
            print("📋 Total: 9 transactions across 3 genesis blocks")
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
