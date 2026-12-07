#!/usr/bin/env python3
"""
Create genesis blocks with proper transactions and MusicChain balance
"""

import pymysql
import json
import sys
from datetime import datetime
import hashlib

def create_genesis_with_transactions():
    """Create genesis blocks with transactions and initialize MusicChain"""
    
    print("🔧 Creating Genesis Blocks with Transactions")
    print("=" * 50)
    
    try:
        # Connect directly to MySQL
        connection = pymysql.connect(
            host='localhost',
            user='MusicChainiThreeUser',
            password='TestZ123',
            database='MusicChainDatabase',
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        
        print("✅ Connected to MySQL database")
        
        with connection.cursor() as cursor:
            # Clear existing genesis blocks if any
            cursor.execute("DELETE FROM blocks WHERE `index` < 3")
            cursor.execute("DELETE FROM transactions WHERE block_id IS NULL OR block_id IN (SELECT id FROM blocks WHERE `index` < 3)")
            connection.commit()
            
            # Initialize MusicChain balance
            print("\n🔍 Initializing MusicChain Balance...")
            cursor.execute("""
                INSERT INTO musicchain (musicchain_balance_mccc, musicchain_balance_fuel, musicchain_balance_gas, musicchain_interaction)
                VALUES (213.0, 103.0, 301.0, 103.0)
                ON DUPLICATE KEY UPDATE
                musicchain_balance_mccc = 213.0,
                musicchain_balance_fuel = 103.0,
                musicchain_balance_gas = 301.0,
                musicchain_interaction = 103.0
            """)
            connection.commit()
            print("  ✅ MusicChain balance initialized")
            
            # Genesis Block 0 - System Creation
            print("\n🔍 Creating Genesis Block 0 - System Creation...")
            genesis_0_data = {
                "type": "genesis_system",
                "message": "MusicChain-iThree System Creation",
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System",
                "initial_balances": {
                    "mccc": 213.0,
                    "fuel": 103.0, 
                    "gas": 301.0
                }
            }
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (0, NOW(), %s, '0', 1000, %s, 'genesis_system', 1, 0)
            """, (json.dumps(genesis_0_data), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0_data))))
            
            cursor.execute("SELECT LAST_INSERT_ID() as block_id")
            block_0_id = cursor.fetchone()['block_id']
            
            # System creation transactions
            transactions_0 = [
                {
                    "from_user": None,
                    "to_user": 0,
                    "amount": 213.0,
                    "tx_type": "genesis_mccc",
                    "data": {"note": "Genesis McCC creation", "type": "system_creation"},
                    "user_id": 0
                },
                {
                    "from_user": None, 
                    "to_user": 0,
                    "amount": 103.0,
                    "tx_type": "genesis_fuel",
                    "data": {"note": "Genesis FUEL creation", "type": "system_creation"},
                    "user_id": 0
                },
                {
                    "from_user": None,
                    "to_user": 0, 
                    "amount": 301.0,
                    "tx_type": "genesis_gas",
                    "data": {"note": "Genesis GAS creation", "type": "system_creation"},
                    "user_id": 0
                }
            ]
            
            for tx in transactions_0:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (tx['from_user'], tx['to_user'], tx['amount'], tx['tx_type'], 
                      json.dumps(tx['data']), tx['user_id'], block_0_id))
            
            print("  ✅ Genesis Block 0 created with system transactions")
            
            # Genesis Block 1 - User Rewards
            print("\n🔍 Creating Genesis Block 1 - User Rewards...")
            genesis_1_data = {
                "type": "genesis_rewards",
                "message": "User Genesis Rewards Distribution", 
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System"
            }
            
            # Get previous hash
            cursor.execute("SELECT hash FROM blocks WHERE `index` = 0")
            prev_hash = cursor.fetchone()['hash']
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (1, NOW(), %s, %s, 1001, %s, 'genesis_rewards', 1, 0)
            """, (json.dumps(genesis_1_data), prev_hash, 
                  compute_hash(1, datetime.utcnow(), prev_hash, 1001, json.dumps(genesis_1_data))))
            
            cursor.execute("SELECT LAST_INSERT_ID() as block_id")
            block_1_id = cursor.fetchone()['block_id']
            
            # User reward transactions
            transactions_1 = [
                {
                    "from_user": None,
                    "to_user": 1,  # I3LACKOUT
                    "amount": 31.0,
                    "tx_type": "genesis_reward",
                    "data": {"note": "Genesis ITC reward for I3LACKOUT", "type": "user_reward"},
                    "user_id": 1
                },
                {
                    "from_user": None,
                    "to_user": 1,  # I3LACKOUT
                    "amount": 10.0,
                    "tx_type": "genesis_mccc",
                    "data": {"note": "Genesis McCC for I3LACKOUT", "type": "user_reward"},
                    "user_id": 1
                },
                {
                    "from_user": None,
                    "to_user": 1,  # I3LACKOUT
                    "amount": 5.0,
                    "tx_type": "genesis_fuel", 
                    "data": {"note": "Genesis FUEL for I3LACKOUT", "type": "user_reward"},
                    "user_id": 1
                },
                {
                    "from_user": None,
                    "to_user": 1,  # I3LACKOUT
                    "amount": 5.0,
                    "tx_type": "genesis_gas",
                    "data": {"note": "Genesis GAS for I3LACKOUT", "type": "user_reward"},
                    "user_id": 1
                }
            ]
            
            for tx in transactions_1:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (tx['from_user'], tx['to_user'], tx['amount'], tx['tx_type'],
                      json.dumps(tx['data']), tx['user_id'], block_1_id))
            
            print("  ✅ Genesis Block 1 created with user rewards")
            
            # Genesis Block 2 - System Setup Complete
            print("\n🔍 Creating Genesis Block 2 - System Setup Complete...")
            genesis_2_data = {
                "type": "genesis_complete",
                "message": "MusicChain System Setup Complete",
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System",
                "status": "ready_for_operations"
            }
            
            # Get previous hash
            cursor.execute("SELECT hash FROM blocks WHERE `index` = 1")
            prev_hash = cursor.fetchone()['hash']
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (2, NOW(), %s, %s, 1002, %s, 'genesis_complete', 1, 0)
            """, (json.dumps(genesis_2_data), prev_hash,
                  compute_hash(2, datetime.utcnow(), prev_hash, 1002, json.dumps(genesis_2_data))))
            
            cursor.execute("SELECT LAST_INSERT_ID() as block_id")
            block_2_id = cursor.fetchone()['block_id']
            
            # System completion transactions
            transactions_2 = [
                {
                    "from_user": 0,
                    "to_user": None,  # System burn
                    "amount": 1.0,
                    "tx_type": "setup_cost",
                    "data": {"note": "Setup cost: FUEL burn", "type": "system_cost"},
                    "user_id": 0
                },
                {
                    "from_user": 0,
                    "to_user": None,  # System burn
                    "amount": 1.0,
                    "tx_type": "setup_cost",
                    "data": {"note": "Setup cost: GAS burn", "type": "system_cost"},
                    "user_id": 0
                }
            ]
            
            for tx in transactions_2:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (tx['from_user'], tx['to_user'], tx['amount'], tx['tx_type'],
                      json.dumps(tx['data']), tx['user_id'], block_2_id))
            
            print("  ✅ Genesis Block 2 created with setup costs")
            
            connection.commit()
            
            # Verify creation
            cursor.execute("SELECT COUNT(*) as count FROM blocks")
            final_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM transactions")
            tx_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT musicchain_balance_mccc, musicchain_balance_fuel, musicchain_balance_gas FROM musicchain")
            musicchain_balance = cursor.fetchone()
            
            print(f"\n🎉 Genesis blocks with transactions created successfully!")
            print(f"📊 Total blocks: {final_count}")
            print(f"📊 Total transactions: {tx_count}")
            print(f"💰 MusicChain Balance:")
            print(f"  McCC: {musicchain_balance['musicchain_balance_mccc']}")
            print(f"  FUEL: {musicchain_balance['musicchain_balance_fuel']}")
            print(f"  GAS: {musicchain_balance['musicchain_balance_gas']}")
            
            print("\n📋 Genesis Summary:")
            cursor.execute("SELECT `index`, block_type, hash FROM blocks ORDER BY `index` ASC LIMIT 3")
            blocks = cursor.fetchall()
            for block in blocks:
                cursor.execute("SELECT COUNT(*) as tx_count FROM transactions WHERE block_id = (SELECT id FROM blocks WHERE `index` = %s)", (block['index'],))
                tx_count = cursor.fetchone()['tx_count']
                print(f"  Block {block['index']}: {block['block_type']} ({tx_count} transactions)")
            
            print("🚀 Blockchain is now ready for playtime commitments!")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def compute_hash(index, timestamp, previous_hash, proof, data):
    """Compute block hash"""
    content = f"{index}{timestamp}{previous_hash}{proof}{data}"
    return hashlib.sha256(content.encode()).hexdigest()

if __name__ == "__main__":
    create_genesis_with_transactions()
