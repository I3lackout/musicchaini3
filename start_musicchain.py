#!/usr/bin/env python3
"""
Complete MusicChain App Startup Script
"""

import pymysql
import json
import sys
from datetime import datetime
import hashlib

def start_musicchain():
    """Complete MusicChain initialization"""
    
    print("🚀 Starting MusicChain-iThree App")
    print("=" * 50)
    
    try:
        # Connect to MySQL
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
            # 1. Check admin user
            cursor.execute("SELECT id, username, is_admin FROM user WHERE id = 1")
            admin = cursor.fetchone()
            if admin and admin['is_admin']:
                print(f"✅ Admin user found: {admin['username']} (ID: {admin['id']})")
            else:
                print("❌ Admin user not properly configured")
                return
            
            # 2. Clear and setup MusicChain entity
            print("\n🏦 Setting up MusicChain entity...")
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
            
            # 3. Clear old genesis blocks
            cursor.execute("DELETE FROM blocks WHERE `index` < 3")
            cursor.execute("DELETE FROM transactions WHERE block_id IS NULL OR block_id IN (SELECT id FROM blocks WHERE `index` < 3)")
            connection.commit()
            
            # 4. Create Genesis Block 0 - MusicChain Entity
            print("🔨 Creating Genesis Block 0 - MusicChain Entity...")
            genesis_0 = {
                "type": "genesis_musicchain",
                "message": "MusicChain Entity Creation",
                "creator": "I3LACKOUT (MusicChain Operator)",
                "balances": {"mccc": 213.0, "fuel": 103.0, "gas": 301.0, "itc": 31.0}
            }
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (0, NOW(), %s, '0', 1000, %s, 'genesis_musicchain', %s, 0)
            """, (json.dumps(genesis_0), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0)), admin['id']))
            
            block_0_id = cursor.lastrowid
            
            # MusicChain entity transactions
            entity_txs = [
                (None, None, 213.0, "genesis_mccc", {"note": "McCC for MusicChain entity"}),
                (None, None, 103.0, "genesis_fuel", {"note": "FUEL for MusicChain entity"}),
                (None, None, 301.0, "genesis_gas", {"note": "GAS for MusicChain entity"}),
                (None, None, 31.0, "genesis_itc", {"note": "ITC for MusicChain entity"})
            ]
            
            for from_user, to_user, amount, tx_type, data in entity_txs:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (from_user, to_user, amount, tx_type, json.dumps(data), admin['id'], block_0_id))
            
            # 5. Create Genesis Block 1 - Admin Setup
            print("🔨 Creating Genesis Block 1 - Admin Setup...")
            genesis_1 = {
                "type": "genesis_admin",
                "message": "I3LACKOUT Admin Setup",
                "creator": "MusicChain System",
                "operator": "I3LACKOUT"
            }
            
            cursor.execute("SELECT hash FROM blocks WHERE `index` = 0")
            prev_hash = cursor.fetchone()['hash']
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (1, NOW(), %s, %s, 1001, %s, 'genesis_admin', %s, 0)
            """, (json.dumps(genesis_1), prev_hash, compute_hash(1, datetime.utcnow(), prev_hash, 1001, json.dumps(genesis_1)), admin['id']))
            
            block_1_id = cursor.lastrowid
            
            # Admin operating resources
            admin_txs = [
                (None, admin['id'], 10.0, "admin_mccc", {"note": "Operating McCC for I3LACKOUT"}),
                (None, admin['id'], 5.0, "admin_fuel", {"note": "Operating FUEL for I3LACKOUT"}),
                (None, admin['id'], 5.0, "admin_gas", {"note": "Operating GAS for I3LACKOUT"})
            ]
            
            for from_user, to_user, amount, tx_type, data in admin_txs:
                cursor.execute("""
                    INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s)
                """, (from_user, to_user, amount, tx_type, json.dumps(data), admin['id'], block_1_id))
            
            # 6. Create Genesis Block 2 - System Ready
            print("🔨 Creating Genesis Block 2 - System Ready...")
            genesis_2 = {
                "type": "genesis_ready",
                "message": "MusicChain System Ready",
                "creator": "MusicChain System",
                "status": "operational"
            }
            
            cursor.execute("SELECT hash FROM blocks WHERE `index` = 1")
            prev_hash = cursor.fetchone()['hash']
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id, nonce)
                VALUES (2, NOW(), %s, %s, 1002, %s, 'genesis_ready', %s, 0)
            """, (json.dumps(genesis_2), prev_hash, compute_hash(2, datetime.utcnow(), prev_hash, 1002, json.dumps(genesis_2)), admin['id']))
            
            block_2_id = cursor.lastrowid
            
            cursor.execute("""
                INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id, block_id)
                VALUES (NULL, NULL, 1.0, 'system_ready', NOW(), %s, %s, %s)
            """, (json.dumps({"note": "MusicChain system operational"}), admin['id'], block_2_id))
            
            connection.commit()
            
            # 7. Verify setup
            cursor.execute("SELECT COUNT(*) as count FROM blocks")
            blocks = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM transactions")
            txs = cursor.fetchone()['count']
            
            cursor.execute("SELECT * FROM musicchain LIMIT 1")
            musicchain = cursor.fetchone()
            
            print(f"\n🎉 MusicChain startup completed!")
            print(f"📊 Genesis blocks: {blocks}")
            print(f"📊 Transactions: {txs}")
            print(f"💰 MusicChain balances:")
            print(f"   McCC: {musicchain['musicchain_balance_mccc']}")
            print(f"   FUEL: {musicchain['musicchain_balance_fuel']}")
            print(f"   GAS: {musicchain['musicchain_balance_gas']}")
            print(f"   ITC: {musicchain['musicchain_balance_itc']}")
            
            print(f"\n👥 Setup complete:")
            print(f"   🎩 Admin: {admin['username']} (ID: {admin['id']})")
            print(f"   🏦 MusicChain: Initialized")
            print(f"   🔗 Blockchain: Ready")
            
            print(f"\n🚀 START THE APP:")
            print(f"   flask run --debug")
            print(f"   🌐 Access: http://152.53.122.73:5000")
        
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
    start_musicchain()
