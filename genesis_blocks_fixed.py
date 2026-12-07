#!/usr/bin/env python3
"""
Create proper genesis blocks for MusicChain blockchain (fixed SQL)
"""

import pymysql
import json
import sys
from datetime import datetime
import hashlib

def create_genesis_blocks():
    """Create the 3 genesis blocks needed for MusicChain"""
    
    print("🔧 Creating Genesis Blocks (Fixed)")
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
            # Check existing blocks
            cursor.execute("SELECT COUNT(*) as count FROM blocks")
            block_count = cursor.fetchone()['count']
            print(f"📋 Current block count: {block_count}")
            
            if block_count >= 3:
                print("✅ Genesis blocks already exist")
                return
            
            # Create genesis block 0 - System initialization
            print("\n🔍 Creating Genesis Block 0...")
            genesis_0_data = {
                "type": "genesis_system",
                "message": "MusicChain-iThree System Initialization",
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System"
            }
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id)
                VALUES (0, NOW(), %s, '0', 1000, %s, 'genesis_system', 1)
            """, (json.dumps(genesis_0_data), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0_data))))
            
            # Create genesis block 1 - User system initialization  
            print("\n🔍 Creating Genesis Block 1...")
            genesis_1_data = {
                "type": "genesis_users",
                "message": "User System Initialization",
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System"
            }
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id)
                VALUES (1, NOW(), %s, %s, 1001, %s, 'genesis_users', 1)
            """, (json.dumps(genesis_1_data), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0_data)), 
                  compute_hash(1, datetime.utcnow(), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0_data)), 1001, json.dumps(genesis_1_data))))
            
            # Create genesis block 2 - Track system initialization
            print("\n🔍 Creating Genesis Block 2...")
            genesis_2_data = {
                "type": "genesis_tracks", 
                "message": "Track System Initialization",
                "timestamp": datetime.utcnow().isoformat(),
                "creator": "MusicChain System"
            }
            
            cursor.execute("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, proof, hash, block_type, creator_id)
                VALUES (2, NOW(), %s, %s, 1002, %s, 'genesis_tracks', 1)
            """, (json.dumps(genesis_2_data), 
                  compute_hash(1, datetime.utcnow(), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0_data)), 1001, json.dumps(genesis_1_data)),
                  compute_hash(2, datetime.utcnow(), compute_hash(1, datetime.utcnow(), compute_hash(0, datetime.utcnow(), '0', 1000, json.dumps(genesis_0_data)), 1001, json.dumps(genesis_1_data)), 1002, json.dumps(genesis_2_data))))
            
            # Create system reward transaction
            print("\n🔍 Creating System Reward Transaction...")
            cursor.execute("""
                INSERT INTO transactions (from_user, to_user, amount, tx_type, timestamp, data, user_id)
                VALUES (NULL, 1, 31, 'reward', NOW(), %s, 1)
            """, json.dumps({
                "message": "One-time ITC reward for chain creation",
                "type": "genesis_reward"
            }))
            
            connection.commit()
            
            # Verify creation
            cursor.execute("SELECT COUNT(*) as count FROM blocks")
            final_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT `index`, block_type, hash FROM blocks ORDER BY `index` ASC LIMIT 3")
            blocks = cursor.fetchall()
            
            print(f"\n🎉 Genesis blocks created successfully!")
            print(f"📊 Total blocks: {final_count}")
            print("📋 Created blocks:")
            for block in blocks:
                print(f"  Block {block['index']}: {block['block_type']} (hash: {block['hash'][:16]}...)")
            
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
    create_genesis_blocks()
