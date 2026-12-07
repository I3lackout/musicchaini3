#!/usr/bin/env python3
"""
🏛️ Simple ActionBlock Genesis Creation
Create genesis block with minimal complexity
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import ActionBlock
from datetime import datetime, timezone
from sqlalchemy import text
import hashlib
import json

def create_simple_genesis():
    """Create a simple genesis ActionBlock"""
    print("🏛️ Creating Simple ActionBlock Genesis")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Clear existing ActionBlocks
            print("🔍 Clearing existing ActionBlocks...")
            db.session.execute(text("DELETE FROM actionblock"))
            db.session.commit()
            print("✅ Existing ActionBlocks cleared")
            
            # Create genesis data
            genesis_hash = hashlib.sha256(b"MUSICCHAIN_ACTIONBLOCK_GENESIS_2025").hexdigest()
            genesis_timestamp = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            # Insert genesis block directly
            insert_sql = text("""
                INSERT INTO actionblock (
                    block_hash, prev_hash, block_number, action_type,
                    actor_user_id, target_user_id, payload_json,
                    chain_effects_json, confirmation_hash, ip_address,
                    user_agent, created_at, is_irreversible, color
                ) VALUES (
                    :block_hash, :prev_hash, :block_number, :action_type,
                    :actor_user_id, :target_user_id, :payload_json,
                    :chain_effects_json, :confirmation_hash, :ip_address,
                    :user_agent, :created_at, :is_irreversible, :color
                )
            """)
            
            payload = {
                "genesis_data": "MUSICCHAIN_ACTIONBLOCK_GENESIS_2025",
                "chain_init": True,
                "creator": "MusicChain Protocol",
                "version": "1.0"
            }
            
            chain_effects = {
                "effects": [
                    {
                        "type": "genesis",
                        "details": "ActionBlock chain initialized"
                    }
                ]
            }
            
            db.session.execute(insert_sql, {
                'block_hash': genesis_hash,
                'prev_hash': None,
                'block_number': 0,
                'action_type': 'GENESIS_BLOCK',
                'actor_user_id': 0,
                'target_user_id': 0,
                'payload_json': json.dumps(payload),
                'chain_effects_json': json.dumps(chain_effects),
                'confirmation_hash': 'genesis_confirmation',
                'ip_address': '0.0.0.0',
                'user_agent': 'MusicChain Protocol v1.0',
                'created_at': genesis_timestamp,
                'is_irreversible': True,
                'color': 'gold'
            })
            
            db.session.commit()
            
            print("✅ Genesis ActionBlock created successfully!")
            print(f"   Hash: {genesis_hash}")
            print(f"   Block Number: 0")
            print(f"   Created: {genesis_timestamp}")
            
            # Verify
            genesis = ActionBlock.query.filter_by(block_number=0).first()
            if genesis:
                print(f"✅ Genesis verified: {genesis.block_hash}")
            else:
                print("❌ Genesis not found")
            
            return genesis
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return None

if __name__ == "__main__":
    create_simple_genesis()
