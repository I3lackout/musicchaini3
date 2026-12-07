#!/usr/bin/env python3
"""
🔍 Debug ActionBlock Creation
Add extensive logging to track down NoneType errors
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import ActionBlock, User
from action_block_factory import ActionBlockFactory
from datetime import datetime, timezone
import traceback

def debug_actionblock_creation():
    """Debug ActionBlock creation with extensive logging"""
    print("🔍 Debug ActionBlock Creation")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Get test user
            user = User.query.first()
            if not user:
                print("❌ No users found!")
                return
            
            print(f"👤 Using user: {user.username} (ID: {user.id})")
            
            # Test 1: Create ActionBlock directly
            print("\n🧪 Test 1: Direct ActionBlock creation")
            
            try:
                action_block = ActionBlock(
                    action_type='UPLOAD_TRACK',
                    actor_user_id=user.id,
                    payload={
                        'track_id': 1001,
                        'track_title': 'Debug Test Track',
                        'test': True
                    }
                )
                
                print(f"✅ ActionBlock created successfully")
                print(f"   ID: {action_block.id}")
                print(f"   Block Number: {action_block.block_number}")
                print(f"   Block Hash: {action_block.block_hash}")
                print(f"   Created At: {action_block.created_at}")
                print(f"   Action Type: {action_block.action_type}")
                print(f"   Payload: {action_block.payload_json}")
                
                # Don't commit to avoid affecting production
                
            except Exception as e:
                print(f"❌ Direct ActionBlock creation failed: {e}")
                traceback.print_exc()
            
            # Test 2: Create via ActionBlockFactory
            print("\n🧪 Test 2: ActionBlockFactory creation")
            
            try:
                factory_block = ActionBlockFactory.create_upload_track_block(
                    user_id=user.id,
                    track_id=1002,
                    track_title='Factory Test Track',
                    cost_breakdown={
                        'pia_paid': 3.0,
                        'tia_paid': 3.0,
                        'fuel_consumed': 0.5,
                        'gas_received': 2.25,
                        'tier': 'Iron'
                    },
                    resource_deltas={
                        'pinteraction': -3.0,
                        'tinteraction': -3.0,
                        'fuel': -0.5,
                        'gas': 2.25
                    },
                    effects={
                        'track_minted': True,
                        'chain_entry_created': True,
                        'tier_applied': 'Iron'
                    }
                )
                
                print(f"✅ Factory ActionBlock created successfully")
                print(f"   ID: {factory_block.id}")
                print(f"   Block Number: {factory_block.block_number}")
                print(f"   Block Hash: {factory_block.block_hash}")
                print(f"   Created At: {factory_block.created_at}")
                print(f"   Action Type: {factory_block.action_type}")
                print(f"   Payload: {factory_block.payload_json}")
                
                # Don't commit to avoid affecting production
                
            except Exception as e:
                print(f"❌ Factory ActionBlock creation failed: {e}")
                traceback.print_exc()
            
            # Test 3: Test commit process
            print("\n🧪 Test 3: Commit process")
            
            try:
                test_block = ActionBlock(
                    action_type='DEBUG_TEST',
                    actor_user_id=user.id,
                    payload={'test': True, 'timestamp': datetime.now(timezone.utc).isoformat()}
                )
                
                print("🔄 Attempting to commit ActionBlock...")
                success, committed_block, error = ActionBlockFactory.commit_action_block(test_block)
                
                if success:
                    print(f"✅ ActionBlock committed successfully")
                    print(f"   ID: {committed_block.id}")
                    print(f"   Block Number: {committed_block.block_number}")
                else:
                    print(f"❌ ActionBlock commit failed: {error}")
                    
            except Exception as e:
                print(f"❌ Commit process failed: {e}")
                traceback.print_exc()
            
        except Exception as e:
            print(f"❌ Debug session failed: {e}")
            traceback.print_exc()

def debug_database_state():
    """Check database state for potential issues"""
    print("\n🗄️ Database State Check")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Check ActionBlock table
            actionblock_count = db.session.execute("SELECT COUNT(*) FROM actionblock").scalar()
            print(f"📊 ActionBlock records: {actionblock_count}")
            
            if actionblock_count > 0:
                latest_block = db.session.execute("""
                    SELECT id, action_type, block_number, created_at, payload_json 
                    FROM actionblock 
                    ORDER BY created_at DESC 
                    LIMIT 1
                """).fetchone()
                
                print(f"📋 Latest ActionBlock:")
                print(f"   ID: {latest_block[0]}")
                print(f"   Type: {latest_block[1]}")
                print(f"   Block Number: {latest_block[2]}")
                print(f"   Created At: {latest_block[3]}")
                print(f"   Payload: {latest_block[4]}")
            
            # Check Track table
            track_count = db.session.execute("SELECT COUNT(*) FROM track").scalar()
            print(f"📊 Track records: {track_count}")
            
            # Check User table
            user_count = db.session.execute("SELECT COUNT(*) FROM user").scalar()
            print(f"📊 User records: {user_count}")
            
        except Exception as e:
            print(f"❌ Database check failed: {e}")
            traceback.print_exc()

if __name__ == "__main__":
    debug_database_state()
    debug_actionblock_creation()
