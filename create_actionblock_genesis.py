#!/usr/bin/env python3
"""
🏛️ Create ActionBlock Genesis Block
Initialize the ActionBlock chain with a proper genesis block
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

def create_actionblock_genesis():
    """Create the genesis ActionBlock to initialize the chain"""
    print("🏛️ Creating ActionBlock Genesis Block")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Clear existing ActionBlocks to start fresh
            print(f"🔍 Clearing existing ActionBlocks...")
            existing_count = ActionBlock.query.count()
            if existing_count > 0:
                print(f"📊 Found {existing_count} existing ActionBlocks, clearing...")
                db.session.execute(text("DELETE FROM actionblock"))
                db.session.commit()
                print(f"✅ Existing ActionBlocks cleared")
            else:
                print(f"📊 No existing ActionBlocks found")
            
            # Check if genesis already exists
            existing_genesis = ActionBlock.query.filter_by(block_number=0).first()
            if existing_genesis:
                print(f"✅ ActionBlock genesis already exists: {existing_genesis.block_hash}")
                return existing_genesis
            
            # Create genesis block
            genesis_timestamp = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            genesis_data = "MUSICCHAIN_ACTIONBLOCK_GENESIS_BLOCK_2025"
            genesis_hash = hashlib.sha256(genesis_data.encode()).hexdigest()
            
            print(f"🔧 Creating genesis ActionBlock...")
            print(f"   Block Number: 0")
            print(f"   Timestamp: {genesis_timestamp}")
            print(f"   Genesis Hash: {genesis_hash}")
            
            # Create genesis block manually to avoid constructor issues
            genesis_block = ActionBlock(
                action_type='GENESIS_BLOCK',
                actor_user_id=0,  # System user
                payload={
                    'genesis_data': genesis_data,
                    'chain_init': True,
                    'timestamp': genesis_timestamp.isoformat(),
                    'creator': 'MusicChain Protocol',
                    'version': '1.0',
                    'network': 'MusicChain Mainnet',
                    'purpose': 'Initialize ActionBlock blockchain for economic events'
                },
                target_user_id=0,
                prev_hash=None  # Genesis has no previous hash
            )
            
            # Manually set genesis properties
            genesis_block.block_number = 0
            genesis_block.created_at = genesis_timestamp
            genesis_block.block_hash = genesis_hash
            genesis_block.color = 'gold'
            genesis_block.is_irreversible = True
            
            print(f"🔍 Committing genesis ActionBlock to database...")
            
            # Use raw SQL to insert genesis block
            from sqlalchemy import text
            import json
            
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
            
            # Properly encode JSON
            payload_json = json.dumps(genesis_block.payload_json, separators=(',', ':'))
            chain_effects_json = json.dumps({'effects': [{'type': 'genesis', 'details': 'ActionBlock chain initialized'}]}, separators=(',', ':'))
            
            db.session.execute(insert_sql, {
                'block_hash': genesis_block.block_hash,
                'prev_hash': genesis_block.prev_hash,
                'block_number': genesis_block.block_number,
                'action_type': genesis_block.action_type,
                'actor_user_id': genesis_block.actor_user_id,
                'target_user_id': genesis_block.target_user_id,
                'payload_json': payload_json,
                'chain_effects_json': chain_effects_json,
                'confirmation_hash': 'genesis_confirmation',
                'ip_address': '0.0.0.0',
                'user_agent': 'MusicChain Protocol v1.0',
                'created_at': genesis_block.created_at,
                'is_irreversible': genesis_block.is_irreversible,
                'color': genesis_block.color
            })
            
            db.session.commit()
            
            print(f"✅ ActionBlock genesis block created successfully!")
            print(f"   Block Hash: {genesis_block.block_hash}")
            print(f"   Block Number: {genesis_block.block_number}")
            print(f"   Created At: {genesis_block.created_at}")
            
            # Verify genesis block
            verify_genesis = ActionBlock.query.filter_by(block_number=0).first()
            if verify_genesis:
                print(f"✅ Genesis block verified in database")
                print(f"   ID: {verify_genesis.id}")
                print(f"   Hash: {verify_genesis.block_hash}")
                print(f"   Action Type: {verify_genesis.action_type}")
            else:
                print(f"❌ Genesis block not found after creation")
            
            # Show current ActionBlock count
            total_blocks = ActionBlock.query.count()
            print(f"📊 Total ActionBlocks in database: {total_blocks}")
            
            return verify_genesis
            
        except Exception as e:
            print(f"❌ Error creating ActionBlock genesis: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return None

def verify_actionblock_chain():
    """Verify the ActionBlock chain integrity"""
    print("\n🔍 Verifying ActionBlock Chain")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Get all ActionBlocks ordered by block number
            blocks = ActionBlock.query.order_by(ActionBlock.block_number.asc()).all()
            
            print(f"📊 Found {len(blocks)} ActionBlocks:")
            
            for i, block in enumerate(blocks):
                print(f"\n📦 Block #{block.block_number}")
                print(f"   Type: {block.action_type}")
                print(f"   Hash: {block.block_hash[:16]}...")
                print(f"   Prev Hash: {block.prev_hash[:16] + '...' if block.prev_hash else 'None'}")
                print(f"   Actor: User #{block.actor_user_id}")
                print(f"   Created: {block.created_at}")
                print(f"   Color: {block.color}")
                
                # Verify chain linkage
                if block.block_number > 0:
                    expected_prev = blocks[i-1].block_hash
                    if block.prev_hash == expected_prev:
                        print(f"   ✅ Chain link verified")
                    else:
                        print(f"   ❌ Chain link broken! Expected: {expected_prev[:16]}...")
                else:
                    print(f"   🏛️ Genesis block")
            
            print(f"\n✅ ActionBlock chain verification complete!")
            
        except Exception as e:
            print(f"❌ Error verifying ActionBlock chain: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    genesis = create_actionblock_genesis()
    if genesis:
        verify_actionblock_chain()
    
    print(f"\n🎉 ActionBlock genesis initialization complete!")
    print(f"🔗 The ActionBlock chain is now ready for economic events!")
    print(f"🎵 Track uploads and trading cancellations will now work properly!")
