#!/usr/bin/env python3
"""
🏛️ Fixed Server Genesis Block Creator
Creates necessary tables and genesis blocks with proper column handling
"""

import sqlite3
import os
import hashlib
import json
from datetime import datetime, timezone

def create_tables_and_genesis_blocks():
    """Create necessary tables and genesis blocks"""
    
    db_path = "instance/musicchain.db"
    if not os.path.exists(db_path):
        print(f"❌ Database not found: {db_path}")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("🏛️ Fixed Server Genesis Block Creator")
        print("=" * 50)
        
        # Step 1: Check existing table structures
        print("\n🔍 Checking existing table structures...")
        
        # Check _BlockModel table
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='_BlockModel'")
        blockmodel_exists = cursor.fetchone()
        
        if not blockmodel_exists:
            print("📋 Creating _BlockModel table...")
            cursor.execute('''
                CREATE TABLE _BlockModel (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    "index" INTEGER UNIQUE NOT NULL,
                    timestamp TEXT NOT NULL,
                    previous_hash TEXT,
                    proof INTEGER DEFAULT 100,
                    hash TEXT UNIQUE NOT NULL,
                    nonce INTEGER DEFAULT 0,
                    block_type TEXT NOT NULL,
                    data TEXT
                )
            ''')
            print("✅ _BlockModel table created")
        else:
            print("✅ _BlockModel table already exists")
        
        # Check transactions table structure
        cursor.execute("PRAGMA table_info(transactions)")
        columns = [row[1] for row in cursor.fetchall()]
        print(f"📊 Transactions table columns: {columns}")
        
        # Add note column if it doesn't exist
        if 'note' not in columns:
            print("📋 Adding 'note' column to transactions table...")
            cursor.execute("ALTER TABLE transactions ADD COLUMN note TEXT")
            print("✅ Added note column")
        
        # Add from_user and to_user columns if they don't exist
        if 'from_user' not in columns:
            cursor.execute("ALTER TABLE transactions ADD COLUMN from_user INTEGER")
            print("✅ Added from_user column")
        
        if 'to_user' not in columns:
            cursor.execute("ALTER TABLE transactions ADD COLUMN to_user INTEGER")
            print("✅ Added to_user column")
        
        # Step 2: Check existing genesis blocks
        print("\n🔍 Checking existing genesis blocks...")
        
        try:
            cursor.execute('SELECT COUNT(*) FROM _BlockModel WHERE "index" IN (0,1,2)')
            existing_count = cursor.fetchone()[0]
            print(f"📊 Existing genesis blocks: {existing_count}")
            
            if existing_count >= 3:
                print("✅ Already have 3+ genesis blocks!")
                
                cursor.execute('SELECT "index", block_type, hash FROM _BlockModel WHERE "index" IN (0,1,2) ORDER BY "index"')
                blocks = cursor.fetchall()
                
                for block in blocks:
                    print(f"   Block {block[0]}: {block[1]} - {block[2][:20]}...")
                
                return True
        except Exception as e:
            print(f"⚠️ Could not check existing blocks: {e}")
        
        # Step 3: Create 3 genesis blocks
        print("\n🏗️ Creating 3 genesis blocks...")
        
        # Block 0: Main Genesis Block
        print("\n📋 Creating Block 0 (Main Genesis)...")
        genesis_0_hash = hashlib.sha256(b"genesis_block_0_main_musicchain").hexdigest()
        cursor.execute('''
            INSERT INTO _BlockModel (
                "index", timestamp, previous_hash, proof, hash, nonce, block_type, data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            0,  # index
            datetime.now(timezone.utc).isoformat(),  # timestamp
            "0" * 64,  # previous_hash
            100,  # proof
            genesis_0_hash,  # hash
            13,  # nonce
            "genesis",  # block_type
            json.dumps({"type": "main_genesis", "description": "MusicChain Main Genesis Block"})  # data
        ))
        
        # Block 1: Genesis Pentablock  
        print("📋 Creating Block 1 (Genesis Pentablock)...")
        genesis_1_hash = hashlib.sha256(b"genesis_block_1_pentablock_musicchain").hexdigest()
        cursor.execute('''
            INSERT INTO _BlockModel (
                "index", timestamp, previous_hash, proof, hash, nonce, block_type, data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            1,  # index
            datetime.now(timezone.utc).isoformat(),  # timestamp
            genesis_0_hash,  # previous_hash
            100,  # proof
            genesis_1_hash,  # hash
            0,  # nonce
            "pentablock-genesis",  # block_type
            json.dumps({"type": "pentablock_genesis", "description": "MusicChain Pentablock Genesis"})  # data
        ))
        
        # Block 2: Genesis ITC Block
        print("📋 Creating Block 2 (Genesis ITC)...")
        genesis_2_hash = hashlib.sha256(b"genesis_block_2_itc_musicchain").hexdigest()
        cursor.execute('''
            INSERT INTO _BlockModel (
                "index", timestamp, previous_hash, proof, hash, nonce, block_type, data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            2,  # index
            datetime.now(timezone.utc).isoformat(),  # timestamp
            genesis_1_hash,  # previous_hash
            100,  # proof
            genesis_2_hash,  # hash
            31,  # nonce
            "itc-genesis",  # block_type
            json.dumps({"type": "itc_genesis", "description": "MusicChain ITC Genesis"})  # data
        ))
        
        # Step 4: Create transactions for each genesis block
        print("\n💰 Creating genesis transactions...")
        
        # Get block IDs
        block_0_id = cursor.fetchone()[0]
        
        block_1_id = cursor.fetchone()[0]
        
        block_2_id = cursor.fetchone()[0]
        
        # Transactions for Block 0
        transactions_0 = [
            (block_0_id, "genesis_reward", 31.0, "Genesis ITC Reward", 0, 0),
            (block_0_id, "genesis_reward", 213.0, "Genesis McCC Reward", 0, 0),
            (block_0_id, "genesis_cost", 103.0, "Genesis McCC Cost", 0, 0),
            (block_0_id, "genesis_cost", 301.0, "Genesis Fuel Cost", 0, 0)
        ]
        
        for tx in transactions_0:
            cursor.execute('''
                INSERT INTO transactions (block_id, tx_type, amount, note, from_user, to_user)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', tx)
        
        # Transactions for Block 1
        transactions_1 = [
            (block_1_id, "penta_seed_fuel", 31.0, "Pentablock Fuel Seed", 0, 0),
            (block_1_id, "penta_seed_gas", 93.0, "Pentablock Gas Seed", 0, 0),
            (block_1_id, "penta_seed_mccc", 52.0, "Pentablock McCC Seed", 0, 0)
        ]
        
        for tx in transactions_1:
            cursor.execute('''
                INSERT INTO transactions (block_id, tx_type, amount, note, from_user, to_user)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', tx)
        
        # Transactions for Block 2
        transactions_2 = [
            (block_2_id, "genesis_reward", 161.0, "Remaining ITC", 0, 0),
            (block_2_id, "genesis_reward", 161.0, "Remaining McCC", 0, 0)
        ]
        
        for tx in transactions_2:
            cursor.execute('''
                INSERT INTO transactions (block_id, tx_type, amount, note, from_user, to_user)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', tx)
        
        # Commit everything
        conn.commit()
        print("✅ Successfully created 3 genesis blocks with transactions!")
        
        # Step 5: Verify creation
        cursor.execute('SELECT COUNT(*) FROM _BlockModel WHERE "index" IN (0,1,2)')
        final_count = cursor.fetchone()[0]
        
        print(f"\n🔍 Verification: {final_count}/3 genesis blocks created")
        
        if final_count == 3:
            print("🎉 Perfect! All 3 genesis blocks created successfully!")
            
            # Show final state
            cursor.execute('SELECT "index", block_type, hash FROM _BlockModel WHERE "index" IN (0,1,2) ORDER BY "index"')
            blocks = cursor.fetchall()
            
            print("\n📋 Created Genesis Blocks:")
            for block in blocks:
                print(f"   Block {block[0]}: {block[1]} - {block[2][:20]}...")
            
            # Show transactions count
            cursor.execute('SELECT COUNT(*) FROM transactions WHERE block_id IN (SELECT id FROM _BlockModel WHERE "index" IN (0,1,2))')
            tx_count = cursor.fetchone()[0]
            print(f"\n💰 Created {tx_count} genesis transactions")
            
            return True
        else:
            print(f"⚠️ Expected 3, created {final_count}")
            return False
            
    except Exception as e:
        print(f"❌ Error creating genesis blocks: {e}")
        import traceback
        traceback.print_exc()
        if 'conn' in locals():
            conn.rollback()
        return False
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    print("🎵 MusicChain Fixed Server Genesis Block Creator")
    print("=" * 50)
    
    if create_tables_and_genesis_blocks():
        print("\n🎉 Genesis blocks and tables created successfully!")
        print("🔄 Restart your application to see them in I3lockchain view")
        print("\n🌐 Visit: http://your-server:5000/I3lockchain")
        print("👀 You should see 3 genesis blocks at the top!")
    else:
        print("\n❌ Failed to create genesis blocks")
