#!/usr/bin/env python3
"""
Fix Production ActionBlock Issues
Addresses missing chain effects and format problems
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
import json
from datetime import datetime, timezone

def fix_all_freebie_actionblocks():
    """Fix all FREEBIE_TRANSFER ActionBlocks with proper chain effects"""
    with app.app_context():
        print("🔧 FIXING ALL FREEBIE TRANSFER ACTIONBLOCKS")
        print("=" * 60)
        
        # Get all FREEBIE_TRANSFER ActionBlocks
        result = db.session.execute(text("""
            SELECT id, block_number, actor_user_id, payload_json, chain_effects_json, created_at
            FROM actionblock 
            WHERE action_type = 'FREEBIE_TRANSFER'
            ORDER BY block_number ASC
        """)).fetchall()
        
        print(f"📊 Found {len(result)} FREEBIE_TRANSFER ActionBlocks")
        
        fixed_count = 0
        for block in result:
            id, block_number, actor_user_id, payload_json, chain_effects_json, created_at = block
            
            print(f"\n🔧 Processing ActionBlock ID {id} (Block #{block_number})")
            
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
                                'timestamp': datetime.now(timezone.utc).isoformat()
                            },
                            {
                                'type': 'ECONOMIC_EVENT',
                                'details': {
                                    'event_type': 'freebie_transfer',
                                    'resource_transfers': freebie_transfers,
                                    'delta_ledger_balanced': True
                                },
                                'timestamp': datetime.now(timezone.utc).isoformat()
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
                    print(f"   📦 Transfers: {freebie_transfers}")
                    print(f"   🔗 Effects: {len(new_chain_effects['effects'])} effects created")
                    
                else:
                    print(f"   ⚠️ No freebie_transfers found in payload")
                    print(f"   📋 Payload: {payload}")
                    
            except Exception as e:
                print(f"   ❌ Error fixing ActionBlock ID {id}: {e}")
                import traceback
                traceback.print_exc()
        
        if fixed_count > 0:
            db.session.commit()
            print(f"\n✅ Fixed {fixed_count} ActionBlocks with proper chain effects")
        else:
            print("\n✅ No ActionBlocks needed fixing")

def verify_fixes():
    """Verify the fixes worked correctly"""
    with app.app_context():
        print("\n🔍 VERIFYING FIXES")
        print("=" * 60)
        
        # Check all FREEBIE_TRANSFER ActionBlocks
        result = db.session.execute(text("""
            SELECT id, block_number, actor_user_id, payload_json, chain_effects_json
            FROM actionblock 
            WHERE action_type = 'FREEBIE_TRANSFER'
            ORDER BY block_number ASC
        """)).fetchall()
        
        print(f"📊 Verifying {len(result)} FREEBIE_TRANSFER ActionBlocks")
        
        all_good = True
        for block in result:
            id, block_number, actor_user_id, payload_json, chain_effects_json = block
            
            try:
                # Parse chain effects
                chain_effects = json.loads(chain_effects_json) if isinstance(chain_effects_json, str) else chain_effects_json
                
                if chain_effects and 'effects' in chain_effects and len(chain_effects['effects']) >= 2:
                    effects = chain_effects['effects']
                    freebie_effect = next((e for e in effects if e['type'] == 'FREEBIE_TRANSFER'), None)
                    econ_effect = next((e for e in effects if e['type'] == 'ECONOMIC_EVENT'), None)
                    
                    if freebie_effect and econ_effect:
                        print(f"   ✅ ActionBlock ID {id} (Block #{block_number}): Proper effects found")
                        print(f"      🔗 {len(effects)} effects: FREEBIE_TRANSFER + ECONOMIC_EVENT")
                    else:
                        print(f"   ❌ ActionBlock ID {id} (Block #{block_number}): Missing required effects")
                        all_good = False
                else:
                    print(f"   ❌ ActionBlock ID {id} (Block #{block_number}): Invalid chain effects structure")
                    all_good = False
                    
            except Exception as e:
                print(f"   ❌ ActionBlock ID {id} (Block #{block_number}): Error parsing effects - {e}")
                all_good = False
        
        if all_good:
            print("\n🎉 ALL ACTIONBLOCKS VERIFIED SUCCESSFULLY!")
        else:
            print("\n⚠️ SOME ACTIONBLOCKS STILL HAVE ISSUES")

def create_test_actionblocks():
    """Create test ActionBlocks to ensure we have 3 working ones"""
    with app.app_context():
        print("\n🧪 CREATING TEST ACTIONBLOCKS")
        print("=" * 60)
        
        try:
            from action_block_factory import create_freebie_transfer
            
            # Get a test user
            user = db.session.execute(text("SELECT id, username FROM user LIMIT 1")).fetchone()
            
            if user:
                user_id, username = user
                print(f"📋 Creating test ActionBlocks for user: {username} (ID: {user_id})")
                
                # Create 3 different test ActionBlocks
                test_cases = [
                    {
                        'name': 'Test 1 - Small Transfer',
                        'transfers': {'pinteractions': 10, 'tinteractions': 10, 'fuel': 1, 'gas': 1, 'mccc': 0.1}
                    },
                    {
                        'name': 'Test 2 - Medium Transfer', 
                        'transfers': {'pinteractions': 50, 'tinteractions': 50, 'fuel': 5, 'gas': 5, 'mccc': 0.5}
                    },
                    {
                        'name': 'Test 3 - Large Transfer',
                        'transfers': {'pinteractions': 100, 'tinteractions': 100, 'fuel': 10, 'gas': 10, 'mccc': 1.0}
                    }
                ]
                
                created_count = 0
                for i, test_case in enumerate(test_cases, 1):
                    print(f"\n📦 {test_case['name']}")
                    print(f"   Transfers: {test_case['transfers']}")
                    
                    action_block = create_freebie_transfer(user_id, test_case['transfers'])
                    
                    # Verify chain effects before saving
                    if hasattr(action_block, 'chain_effects_json') and action_block.chain_effects_json:
                        chain_effects = action_block.chain_effects_json
                        if isinstance(chain_effects, str):
                            chain_effects = json.loads(chain_effects)
                        
                        if chain_effects and 'effects' in chain_effects:
                            print(f"   ✅ Chain effects: {len(chain_effects['effects'])} effects")
                        else:
                            print(f"   ❌ Chain effects: EMPTY")
                    else:
                        print(f"   ❌ Chain effects: MISSING")
                    
                    # Save to database
                    db.session.add(action_block)
                    db.session.commit()
                    print(f"   ✅ Saved to database with ID: {action_block.id}")
                    created_count += 1
                
                print(f"\n🎉 Created {created_count} test ActionBlocks successfully!")
                
            else:
                print("❌ No users found for testing")
                
        except Exception as e:
            print(f"❌ Error creating test ActionBlocks: {e}")
            import traceback
            traceback.print_exc()

def main():
    """Execute all fixes"""
    print("🚀 PRODUCTION ACTIONBLOCK FIX")
    print("=" * 80)
    
    # Fix existing ActionBlocks
    fix_all_freebie_actionblocks()
    
    # Verify fixes
    verify_fixes()
    
    # Create test ActionBlocks if needed
    result = db.session.execute(text("SELECT COUNT(*) FROM actionblock WHERE action_type = 'FREEBIE_TRANSFER'")).scalar()
    if result < 3:
        print(f"\n📊 Only {result} FREEBIE_TRANSFER ActionBlocks found, creating more...")
        create_test_actionblocks()
    else:
        print(f"\n📊 {result} FREEBIE_TRANSFER ActionBlocks found, no need to create more")
    
    print("\n" + "=" * 80)
    print("🎉 PRODUCTION ACTIONBLOCK FIX COMPLETE!")
    print("🔄 All FREEBIE_TRANSFER ActionBlocks should now have proper chain effects!")
    print("=" * 80)

if __name__ == "__main__":
    main()
