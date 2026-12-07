#!/usr/bin/env python3
"""
🏛️ Direct Genesis Block Creation
Use the existing blockchain infrastructure to create 3 real genesis blocks
"""

import sys
import os
import sqlite3
import hashlib
import json
from datetime import datetime, timezone

def create_genesis_blocks_directly():
    """Create genesis blocks directly using the blockchain pattern"""
    
    db_path = "instance/musicchain.db"
    if not os.path.exists(db_path):
        print(f"❌ Database not found: {db_path}")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("🏛️ Creating Real Genesis Blocks")
        print("=" * 50)
        
        # Check existing genesis blocks in _BlockModel table
        cursor.execute('SELECT COUNT(*) FROM blockmodel WHERE "index" IN (0,1,2)')
        existing_count = cursor.fetchone()[0]
        
        print(f"📊 Existing genesis blocks: {existing_count}")
        
        if existing_count >= 3:
            print("✅ Already have 3+ genesis blocks in blockmodel table!")
            
            # Show existing blocks
            cursor.execute('SELECT "index", block_type, hash, timestamp FROM blockmodel WHERE "index" IN (0,1,2) ORDER BY "index"')
            blocks = cursor.fetchall()
            
            for block in blocks:
                print(f"   Block {block[0]}: {block[1]} - {block[2][:20]}...")
            
            return True
        
        print("\n🏗️ Creating 3 genesis blocks...")
        
        # Block 0: Main Genesis Block
        print("\n📋 Creating Block 0 (Main Genesis)...")
        genesis_0_hash = hashlib.sha256(b"genesis_block_0_main").hexdigest()
        cursor.execute("""
            INSERT INTO blockmodel (
                "index", timestamp, previous_hash, proof, hash, nonce, block_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            0,  # index
            datetime.now(timezone.utc).isoformat(),  # timestamp
            "0" * 64,  # previous_hash
            100,  # proof
            genesis_0_hash,  # hash
            13,  # nonce
            "genesis"  # block_type
        ))
        
        # Block 1: Genesis Pentablock  
        print("📋 Creating Block 1 (Genesis Pentablock)...")
        genesis_1_hash = hashlib.sha256(b"genesis_block_1_pentablock").hexdigest()
        cursor.execute("""
            INSERT INTO blockmodel (
                "index", timestamp, previous_hash, proof, hash, nonce, block_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            1,  # index
            datetime.now(timezone.utc).isoformat(),  # timestamp
            genesis_0_hash,  # previous_hash
            100,  # proof
            genesis_1_hash,  # hash
            0,  # nonce
            "pentablock-genesis"  # block_type
        ))
        
        # Block 2: Genesis ITC Block
        print("📋 Creating Block 2 (Genesis ITC)...")
        genesis_2_hash = hashlib.sha256(b"genesis_block_2_itc").hexdigest()
        cursor.execute("""
            INSERT INTO blockmodel (
                "index", timestamp, previous_hash, proof, hash, nonce, block_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            2,  # index
            datetime.now(timezone.utc).isoformat(),  # timestamp
            genesis_1_hash,  # previous_hash
            100,  # proof
            genesis_2_hash,  # hash
            31,  # nonce
            "itc-genesis"  # block_type
        ))
        
        # Create transactions for each genesis block
        print("\n💰 Creating genesis transactions...")
        
        # Transactions for Block 0
        cursor.execute("SELECT id FROM blockmodel WHERE index = 0")
        block_0_id = cursor.fetchone()[0]
        
        transactions_0 = [
            (block_0_id, "genesis_reward", 31.0, "Genesis ITC Reward"),
            (block_0_id, "genesis_reward", 213.0, "Genesis McCC Reward"),
            (block_0_id, "genesis_cost", 103.0, "Genesis McCC Cost"),
            (block_0_id, "genesis_cost", 301.0, "Genesis Fuel Cost")
        ]
        
        for tx in transactions_0:
            cursor.execute("""
                INSERT INTO transactions (block_id, tx_type, amount, note)
                VALUES (?, ?, ?, ?)
            """, tx)
        
        # Transactions for Block 1
        cursor.execute("SELECT id FROM blockmodel WHERE index = 1")
        block_1_id = cursor.fetchone()[0]
        
        transactions_1 = [
            (block_1_id, "penta_seed_fuel", 31.0, "Pentablock Fuel Seed"),
            (block_1_id, "penta_seed_gas", 93.0, "Pentablock Gas Seed"),
            (block_1_id, "penta_seed_mccc", 52.0, "Pentablock McCC Seed")
        ]
        
        for tx in transactions_1:
            cursor.execute("""
                INSERT INTO transactions (block_id, tx_type, amount, note)
                VALUES (?, ?, ?, ?)
            """, tx)
        
        # Transactions for Block 2
        cursor.execute("SELECT id FROM blockmodel WHERE index = 2")
        block_2_id = cursor.fetchone()[0]
        
        transactions_2 = [
            (block_2_id, "genesis_reward", 161.0, "Remaining ITC"),
            (block_2_id, "genesis_reward", 161.0, "Remaining McCC")
        ]
        
        for tx in transactions_2:
            cursor.execute("""
                INSERT INTO transactions (block_id, tx_type, amount, note)
                VALUES (?, ?, ?, ?)
            """, tx)
        
        # Commit everything
        conn.commit()
        print("✅ Successfully created 3 genesis blocks with transactions!")
        
        # Verify creation
        cursor.execute('SELECT COUNT(*) FROM blockmodel WHERE "index" IN (0,1,2)')
        final_count = cursor.fetchone()[0]
        
        print(f"\n🔍 Verification: {final_count}/3 genesis blocks created")
        
        if final_count == 3:
            print("🎉 Perfect! All 3 genesis blocks created successfully!")
            return True
        else:
            print(f"⚠️ Expected 3, created {final_count}")
            return False
            
    except Exception as e:
        print(f"❌ Error creating genesis blocks: {e}")
        if 'conn' in locals():
            conn.rollback()
        return False
    finally:
        if 'conn' in locals():
            conn.close()

def create_server_deployment():
    """Create server deployment script"""
    
    script_content = '''#!/bin/bash
# 🚀 Deploy Direct Genesis Block Creation to Server

echo "🚀 Deploying Direct Genesis Block Creation"
echo "======================================"

# 1. Transfer script to server
echo "📤 Transferring create_genesis_direct.py..."
scp create_genesis_direct.py root@152.53.122.73:~/MusicChain-iThree/musicchaini3/

# 2. Run script on server
echo "🏛️ Creating genesis blocks..."
ssh root@152.53.122.73 'cd ~/MusicChain-iThree/musicchaini3 && python3 create_genesis_direct.py'

# 3. Verify creation
echo "🔍 Verifying genesis blocks..."
ssh root@152.53.122.73 'cd ~/MusicChain-iThree/musicchaini3 && sqlite3 instance/musicchain.db "SELECT index, block_type FROM blockmodel WHERE index IN (0,1,2) ORDER BY index;"'

# 4. Instructions
echo ""
echo "✅ Genesis Block Creation Complete!"
echo "🌐 Check your I3lockchain view: http://your-server:5000/I3lockchain"
echo ""
echo "🎯 You should now see:"
echo "   🔵 Block 0: Main Genesis Block"
echo "   🟣 Block 1: Genesis Pentablock"
echo "   🟣 Block 2: Genesis ITC Block"
'''
    
    with open('deploy_genesis_direct.sh', 'w') as f:
        f.write(script_content)
    
    os.chmod('deploy_genesis_direct.sh', 0o755)
    print("✅ Created deploy_genesis_direct.sh")

if __name__ == "__main__":
    print("🎵 MusicChain Direct Genesis Block Creator")
    print("=" * 50)
    
    if create_genesis_blocks_directly():
        print("\n🎉 Genesis blocks created successfully!")
        print("🔄 Restart your application to see them in I3lockchain view")
        
        # Create server deployment script too
        create_server_deployment()
        
        print("\n📋 Next Steps:")
        print("1. Local: Restart application")
        print("2. Server: ./deploy_genesis_direct.sh") 
        print("3. Check: Visit /I3lockchain to see the 3 genesis blocks")
    else:
        print("\n❌ Failed to create genesis blocks")
