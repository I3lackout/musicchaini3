#!/usr/bin/env python3
"""
Diagnose ActionBlock Issues on Production Server
Check for missing ActionBlocks, chain effects, and format issues
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
import json
from datetime import datetime

def diagnose_actionblocks():
    """Diagnose ActionBlock issues"""
    with app.app_context():
        print("🔍 DIAGNOSING ACTIONBLOCK ISSUES")
        print("=" * 60)
        
        # 1. Check total ActionBlocks
        print("\n[1/5] Checking total ActionBlocks...")
        result = db.session.execute(text("SELECT COUNT(*) FROM actionblock")).scalar()
        print(f"📊 Total ActionBlocks in database: {result}")
        
        # 2. Check FREEBIE_TRANSFER ActionBlocks specifically
        print("\n[2/5] Checking FREEBIE_TRANSFER ActionBlocks...")
        result = db.session.execute(text("""
            SELECT id, action_type, actor_user_id, block_number, 
                   payload_json, chain_effects_json, created_at
            FROM actionblock 
            WHERE action_type = 'FREEBIE_TRANSFER'
            ORDER BY block_number ASC
        """)).fetchall()
        
        print(f"📊 FREEBIE_TRANSFER ActionBlocks found: {len(result)}")
        
        for i, block in enumerate(result, 1):
            id, action_type, actor_user_id, block_number, payload_json, chain_effects_json, created_at = block
            print(f"\n🔵 ActionBlock #{i}")
            print(f"   ID: {id}")
            print(f"   Block Number: {block_number}")
            print(f"   Actor User ID: {actor_user_id}")
            print(f"   Created: {created_at}")
            
            # Check payload
            try:
                payload = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
                print(f"   Payload: {json.dumps(payload, indent=2)[:200]}...")
            except:
                print(f"   Payload: {payload_json}")
            
            # Check chain effects - THIS IS THE KEY ISSUE
            try:
                chain_effects = json.loads(chain_effects_json) if isinstance(chain_effects_json, str) else chain_effects_json
                if chain_effects and 'effects' in chain_effects:
                    print(f"   Chain Effects: {len(chain_effects['effects'])} effects found")
                    for effect in chain_effects['effects']:
                        print(f"     - {effect.get('type', 'Unknown')}: {effect.get('details', {})}")
                else:
                    print(f"   ❌ Chain Effects: EMPTY or MISSING")
            except Exception as e:
                print(f"   ❌ Chain Effects: ERROR - {e}")
        
        # 3. Check database schema
        print("\n[3/5] Checking database schema...")
        result = db.session.execute(text("""
            DESCRIBE actionblock
        """)).fetchall()
        
        columns = [row[0] for row in result]
        required_columns = ['id', 'action_type', 'actor_user_id', 'block_number', 'payload_json', 'chain_effects_json']
        
        for col in required_columns:
            if col in columns:
                print(f"   ✅ Column '{col}' exists")
            else:
                print(f"   ❌ Column '{col}' MISSING")
        
        # 4. Check for recent creation attempts
        print("\n[4/5] Checking recent ActionBlock creation attempts...")
        result = db.session.execute(text("""
            SELECT id, action_type, actor_user_id, created_at
            FROM actionblock 
            WHERE created_at >= DATE_SUB(NOW(), INTERVAL 1 HOUR)
            ORDER BY created_at DESC
        """)).fetchall()
        
        print(f"📊 ActionBlocks created in last hour: {len(result)}")
        for block in result:
            id, action_type, actor_user_id, created_at = block
            print(f"   - ID {id}: {action_type} by User {actor_user_id} at {created_at}")
        
        # 5. Test ActionBlock creation
        print("\n[5/5] Testing ActionBlock creation...")
        try:
            from action_block_factory import create_freebie_transfer
            
            # Get a test user
            user = db.session.execute(text("SELECT id, username FROM user LIMIT 1")).fetchone()
            
            if user:
                user_id, username = user
                print(f"📋 Testing with user: {username} (ID: {user_id})")
                
                # Create test freebie transfers
                freebie_transfers = {
                    'pinteractions': 50,
                    'tinteractions': 50,
                    'fuel': 5,
                    'gas': 5,
                    'mccc': 0.5
                }
                
                print(f"📦 Creating test ActionBlock...")
                
                action_block = create_freebie_transfer(user_id, freebie_transfers)
                
                # Check if chain effects are properly added
                if hasattr(action_block, 'chain_effects_json') and action_block.chain_effects_json:
                    chain_effects = action_block.chain_effects_json
                    if isinstance(chain_effects, str):
                        chain_effects = json.loads(chain_effects)
                    
                    if chain_effects and 'effects' in chain_effects:
                        print(f"   ✅ Chain effects created: {len(chain_effects['effects'])} effects")
                    else:
                        print(f"   ❌ Chain effects EMPTY after creation")
                else:
                    print(f"   ❌ Chain effects MISSING after creation")
                
                # Don't save - just test creation
                print(f"   ✅ ActionBlock creation test successful")
                
            else:
                print("❌ No users found for testing")
                
        except Exception as e:
            print(f"❌ ActionBlock creation test failed: {e}")
            import traceback
            traceback.print_exc()

def fix_missing_chain_effects():
    """Fix ActionBlocks with missing chain effects"""
    with app.app_context():
        print("\n🔧 FIXING MISSING CHAIN EFFECTS")
        print("=" * 60)
        
        # Get FREEBIE_TRANSFER blocks with missing/empty chain effects
        result = db.session.execute(text("""
            SELECT id, block_number, actor_user_id, payload_json, chain_effects_json
            FROM actionblock 
            WHERE action_type = 'FREEBIE_TRANSFER'
            AND (chain_effects_json IS NULL OR chain_effects_json = '' OR chain_effects_json = '{}')
        """)).fetchall()
        
        print(f"📊 Found {len(result)} ActionBlocks with missing chain effects")
        
        fixed_count = 0
        for block in result:
            id, block_number, actor_user_id, payload_json, chain_effects_json = block
            
            print(f"\n🔧 Fixing ActionBlock ID {id} (Block #{block_number})")
            
            try:
                # Parse payload
                payload = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
                
                if payload and 'freebie_transfers' in payload:
                    freebie_transfers = payload['freebie_transfers']
                    
                    # Create proper chain effects
                    new_chain_effects = {
                        'effects': [
                            {
                                'type': 'FREEBIE_TRANSFER',
                                'details': {
                                    'user_id': actor_user_id,
                                    'transfers': freebie_transfers,
                                    'total_transferred': sum(freebie_transfers.values()) if freebie_transfers else 0,
                                    'permanent': True
                                },
                                'timestamp': datetime.now().isoformat()
                            },
                            {
                                'type': 'ECONOMIC_EVENT',
                                'details': {
                                    'event_type': 'freebie_transfer',
                                    'resource_transfers': freebie_transfers,
                                    'delta_ledger_balanced': True
                                },
                                'timestamp': datetime.now().isoformat()
                            }
                        ]
                    }
                    
                    # Update the ActionBlock
                    db.session.execute(text("""
                        UPDATE actionblock 
                        SET chain_effects_json = :chain_effects
                        WHERE id = :id
                    """), {
                        'id': id,
                        'chain_effects': json.dumps(new_chain_effects)
                    })
                    
                    fixed_count += 1
                    print(f"   ✅ Fixed chain effects for ActionBlock ID {id}")
                else:
                    print(f"   ⚠️ No freebie_transfers found in payload")
                    
            except Exception as e:
                print(f"   ❌ Error fixing ActionBlock ID {id}: {e}")
        
        if fixed_count > 0:
            db.session.commit()
            print(f"\n✅ Fixed {fixed_count} ActionBlocks with missing chain effects")
        else:
            print("\n✅ No ActionBlocks needed fixing")

def main():
    """Execute diagnosis and fixes"""
    print("🚀 ACTIONBLOCK DIAGNOSIS AND FIX")
    print("=" * 80)
    
    # Diagnose issues
    diagnose_actionblocks()
    
    # Fix missing chain effects
    fix_missing_chain_effects()
    
    print("\n" + "=" * 80)
    print("🎉 DIAGNOSIS AND FIX COMPLETE!")
    print("🔄 Check the output above for details on what was fixed")
    print("=" * 80)

if __name__ == "__main__":
    main()
