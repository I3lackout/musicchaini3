#!/usr/bin/env python3
"""
Correct MusicChain setup - I3LACKOUT admin operates MusicChain entity
"""

import pymysql
import json
import sys
from datetime import datetime
import hashlib

def setup_musicchain_correct():
    """Setup MusicChain correctly - I3LACKOUT admin operates MusicChain entity"""
    
    print("🔧 Setting Up MusicChain Correctly")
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
            # Check current users
            cursor.execute("SELECT id, username, is_admin FROM user ORDER BY id")
            users = cursor.fetchall()
            print(f"📋 Current users: {users}")
            
            # Find I3LACKOUT admin
            admin_user = None
            for user in users:
                if user['username'] == 'I3LACKOUT' or (user['id'] == 1 and user['is_admin']):
                    admin_user = user
                    break
            
            if not admin_user:
                print("❌ I3LACKOUT admin user not found!")
                return
            
            print(f"👤 Admin User: {admin_user['username']} (ID: {admin_user['id']})")
            
            # Clear existing genesis blocks
            cursor.execute("DELETE FROM blocks WHERE `index` < 3")
            cursor.execute("DELETE FROM transactions WHERE block_id IS NULL OR block_id IN (SELECT id FROM blocks WHERE `index` < 3)")
            connection.commit()
            
            # Initialize MusicChain entity with proper balances
            print("\n🔍 Initializing MusicChain Entity...")
            cursor.execute("""
                INSERT INTO musicchain (
                    musicchain_balance_mccc, 
                    musicchain_balance_fuel, 
                    musicchain_balance_gas, 
                    musicchain_balance_itc,
                    musicchain_interaction,
                    musicchain_genesis_rewarded,
                    last_updated
                ) VALUES (
                    213.0, 
                    103.0, 
                    301.0, 
                    31.0,
                    103.0,
                    TRUE,
                    NOW()
                )
                ON DUPLICATE KEY UPDATE
                musicchain_balance_mccc = 213.0,
                musicchain_balance_fuel = 103.0,
                musicchain_balance_gas = 301.0,
                musicchain_balance_itc = 31.0,
                musicchain_interaction = 103.0,
                musicchain_genesis_rewarded = TRUE,
                last_updated = NOW()
            """)
            connection.commit()
            print("  ✅ MusicChain entity initialized with balances")
            
            # Check MusicChain balance
            cursor.execute("SELECT * FROM musicchain LIMIT 1")
            musicchain = cursor.fetchone()
            print(f"  💰 MusicChain Balances:")
            print(f"     McCC: {musicchain['musicchain_balance_mccc']}")
            print(f"     FUEL: {musicchain['musicchain_balance_fuel']}")
            print(f"     GAS: {musicchain['musicchain_balance_gas']}")
            print(f"     ITC: {musicchain['musicchain_balance_itc']}")
            
            # Genesis Block 0 - MusicChain Entity Creation
            print("\n🔍 Creating Genesis Block 0 - MusicChain Entity Creation...")
            genesis_0_data = {
                "type": "genesis_musicchain_entity",
                "message": "MusicChain Entity Creation",
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "I3LACKOUT (MusicChain Operator)",
                "musicchain_balances": {
                    "mccc": musicchain['musicchain_balance_mccc'],
                    "fuel": musicchain['musicchain_balance_fuel'],
                    "gas": musicchain['musicchain_balance_gas'],
                    "itc": musicchain['musicchain_balance_itc']
                },
                "operator": "I3LACKOUT"
            }
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (0, NOW(), %s, '0', 1000, %s, 'genesis_musicchain', %s, 0)
            """, (json.dumps(genesis_0_data), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0_data)), admin_user['id']))
            
            cursor.execute("SELECT LAST_INSERT_ID() as block_id")
            block_0_id = cursor.fetchone()['block_id']
            
            # MusicChain entity creation transactions (to_user = NULL for entity)
            transactions_0 = [
                {
                    "from_user": None,
                    "to_user": None,  # MusicChain entity (NULL represents system/entity)
                    "amount": musicchain['musicchain_balance_mccc'],
                    "tx_type": "genesis_mccc_entity",
                    "data": {"note": "Genesis McCC creation for MusicChain entity", "type": "entity_creation"},
                    "user_id": admin_user['id']
                },
                {
                    "from_user": None, 
                    "to_user": None,  # MusicChain entity
                    "amount": musicchain['musicchain_balance_fuel'],
                    "tx_type": "genesis_fuel_entity",
                    "data": {"note": "Genesis FUEL creation for MusicChain entity", "type": "entity_creation"},
                    "user_id": admin_user['id']
                },
                {
                    "from_user": None,
                    "to_user": None,  # MusicChain entity
                    "amount": musicchain['musicchain_balance_gas'],
                    "tx_type": "genesis_gas_entity",
                    "data": {"note": "Genesis GAS creation for MusicChain entity", "type": "entity_creation"},
                    "user_id": admin_user['id']
                },
                {
                    "from_user": None,
                    "to_user": None,  # MusicChain entity
                    "amount": musicchain['musicchain_balance_itc'],
                    "tx_type": "genesis_itc_entity",
                    "data": {"note": "Genesis ITC creation for MusicChain entity", "type": "entity_creation"},
                    "user_id": admin_user['id']
                }
            ]
            
            for tx in transactions_0:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (tx['from_user'], tx['to_user'], tx['amount'], tx['tx_type'], 
                      json.dumps(tx['data']), tx['user_id'], block_0_id))
            
            print("  ✅ Genesis Block 0 created - MusicChain entity initialized")
            
            # Genesis Block 1 - Admin Operating Setup
            print("\n🔍 Creating Genesis Block 1 - Admin Operating Setup...")
            genesis_1_data = {
                "type": "genesis_admin_setup",
                "message": "I3LACKOUT Admin Operating Setup", 
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System",
                "admin_operator": "I3LACKOUT",
                "permissions": ["trade", "mint", "burn", "distribute"]
            }
            
            cursor.execute("SELECT hash FROM blocks WHERE `index` = 0")
            prev_hash = cursor.fetchone()['hash']
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (1, NOW(), %s, %s, 1001, %s, 'genesis_admin_setup', %s, 0)
            """, (json.dumps(genesis_1_data), prev_hash, 
                  compute_hash(1, datetime.utcnow(), prev_hash, 1001, json.dumps(genesis_1_data)), admin_user['id']))
            
            cursor.execute("SELECT LAST_INSERT_ID() as block_id")
            block_1_id = cursor.fetchone()['block_id']
            
            # Admin setup transactions (I3LACKOUT gets operating resources from MusicChain)
            transactions_1 = [
                {
                    "from_user": None,  # From MusicChain entity
                    "to_user": admin_user['id'],  # To I3LACKOUT (operator)
                    "amount": 10.0,
                    "tx_type": "admin_operating_mccc",
                    "data": {"note": "Operating McCC for I3LACKOUT admin", "type": "admin_setup"},
                    "user_id": admin_user['id']
                },
                {
                    "from_user": None,  # From MusicChain entity
                    "to_user": admin_user['id'],  # To I3LACKOUT (operator)
                    "amount": 5.0,
                    "tx_type": "admin_operating_fuel",
                    "data": {"note": "Operating FUEL for I3LACKOUT admin", "type": "admin_setup"},
                    "user_id": admin_user['id']
                },
                {
                    "from_user": None,  # From MusicChain entity
                    "to_user": admin_user['id'],  # To I3LACKOUT (operator)
                    "amount": 5.0,
                    "tx_type": "admin_operating_gas",
                    "data": {"note": "Operating GAS for I3LACKOUT admin", "type": "admin_setup"},
                    "user_id": admin_user['id']
                }
            ]
            
            for tx in transactions_1:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (tx['from_user'], tx['to_user'], tx['amount'], tx['tx_type'],
                      json.dumps(tx['data']), tx['user_id'], block_1_id))
            
            print("  ✅ Genesis Block 1 created - I3LACKOUT admin setup with operating resources")
            
            # Genesis Block 2 - System Ready
            print("\n🔍 Creating Genesis Block 2 - System Ready...")
            genesis_2_data = {
                "type": "genesis_system_ready",
                "message": "MusicChain System Ready for Operations",
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System",
                "status": "ready",
                "admin_operator": "I3LACKOUT",
                "musicchain_entity": "initialized",
                "balances": {
                    "musicchain_entity": {
                        "mccc": musicchain['musicchain_balance_mccc'],
                        "fuel": musicchain['musicchain_balance_fuel'],
                        "gas": musicchain['musicchain_balance_gas'],
                        "itc": musicchain['musicchain_balance_itc']
                    },
                    "admin_operator": {
                        "operating_mccc": 10.0,
                        "operating_fuel": 5.0,
                        "operating_gas": 5.0
                    }
                }
            }
            
            cursor.execute("SELECT hash FROM blocks WHERE `index` = 1")
            prev_hash = cursor.fetchone()['hash']
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (2, NOW(), %s, %s, 1002, %s, 'genesis_ready', %s, 0)
            """, (json.dumps(genesis_2_data), prev_hash,
                  compute_hash(2, datetime.utcnow(), prev_hash, 1002, json.dumps(genesis_2_data)), admin_user['id']))
            
            cursor.execute("SELECT LAST_INSERT_ID() as block_id")
            block_2_id = cursor.fetchone()['block_id']
            
            # System ready transaction
            transactions_2 = [
                {
                    "from_user": None,
                    "to_user": None,
                    "amount": 1.0,
                    "tx_type": "system_ready",
                    "data": {"note": "MusicChain system ready for operations", "type": "system_status"},
                    "user_id": admin_user['id']
                }
            ]
            
            for tx in transactions_2:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (tx['from_user'], tx['to_user'], tx['amount'], tx['tx_type'],
                      json.dumps(tx['data']), tx['user_id'], block_2_id))
            
            print("  ✅ Genesis Block 2 created - system ready")
            
            connection.commit()
            
            # Verify final setup
            cursor.execute("SELECT COUNT(*) as count FROM blocks")
            block_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM transactions")
            tx_count = cursor.fetchone()['count']
            
            print(f"\n🎉 MusicChain setup completed successfully!")
            print(f"📊 Total blocks: {block_count}")
            print(f"📊 Total transactions: {tx_count}")
            
            print(f"\n💰 Final Balances:")
            cursor.execute("SELECT * FROM musicchain LIMIT 1")
            final_musicchain = cursor.fetchone()
            print(f"  🏦 MusicChain Entity:")
            print(f"     McCC: {final_musicchain['musicchain_balance_mccc']}")
            print(f"     FUEL: {final_musicchain['musicchain_balance_fuel']}")
            print(f"     GAS: {final_musicchain['musicchain_balance_gas']}")
            print(f"     ITC: {final_musicchain['musicchain_balance_itc']}")
            
            print(f"\n👥 Setup Summary:")
            print(f"  🎩 Admin Operator: {admin_user['username']} (ID: {admin_user['id']})")
            print(f"  🏦 MusicChain Entity: Initialized with balances")
            print(f"  🔗 Blockchain: Ready for operations")
            
            print("🚀 MusicChain is ready for I3LACKOUT admin operations!")
        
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
    setup_musicchain_correct()
