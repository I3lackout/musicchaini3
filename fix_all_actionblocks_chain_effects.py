#!/usr/bin/env python3
"""
Fix All ActionBlocks Chain Effects - Apply to all action, upload, governance blocks
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
import json

def fix_all_actionblocks():
    """Fix chain effects for all ActionBlocks"""
    with app.app_context():
        print("🔧 Fixing All ActionBlocks Chain Effects...")
        print("=" * 60)
        
        # Get all ActionBlocks
        result = db.session.execute(text("""
            SELECT id, action_type, actor_user_id, 
                   payload_json, chain_effects_json, created_at
            FROM actionblock 
            ORDER BY created_at DESC
        """)).fetchall()
        
        print(f"📊 Found {len(result)} ActionBlocks")
        
        fixed_count = 0
        for block in result:
            id, action_type, actor_user_id, payload_json, chain_effects_json, created_at = block
            
            print(f"\n🔵 ActionBlock ID {id} ({action_type})")
            
            # Check if chain effects need fixing
            try:
                chain_effects = json.loads(chain_effects_json) if isinstance(chain_effects_json, str) else chain_effects_json
                
                if not chain_effects:
                    print(f"   ❌ Empty chain effects - creating default structure")
                    
                    # Create default chain effects based on action type
                    if action_type == 'FREEBIE_TRANSFER':
                        # Parse payload to get transfer details
                        payload = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
                        freebie_transfers = payload.get('freebie_transfers', {})
                        
                        new_chain_effects = {
                            "effects": [
                                {
                                    "type": "FREEBIE_TRANSFER",
                                    "details": {
                                        "user_id": actor_user_id,
                                        "transfers": freebie_transfers,
                                        "total_transferred": sum(freebie_transfers.values()) if freebie_transfers else 0,
                                        "permanent": True
                                    },
                                    "timestamp": created_at.isoformat() if created_at else None
                                },
                                {
                                    "type": "ECONOMIC_EVENT",
                                    "details": {
                                        "event_type": "freebie_transfer",
                                        "resource_transfers": freebie_transfers,
                                        "delta_ledger_balanced": True
                                    },
                                    "timestamp": created_at.isoformat() if created_at else None
                                }
                            ]
                        }
                        
                    elif action_type in ['UPLOAD_TRACK', 'UPDATE_TRACK', 'LIVE_SESSION_SAVE', 'BOOST_TRACK']:
                        # Upload blocks get track creation effects
                        payload = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
                        
                        new_chain_effects = {
                            "effects": [
                                {
                                    "type": "TRACK_CREATION",
                                    "details": {
                                        "user_id": actor_user_id,
                                        "track_id": payload.get('track_id'),
                                        "action_type": action_type
                                    },
                                    "timestamp": created_at.isoformat() if created_at else None
                                }
                            ]
                        }
                        
                    elif action_type in ['ACCOUNT_DELETE', 'SESSION_TERMINATE']:
                        # Account actions get system effects
                        new_chain_effects = {
                            "effects": [
                                {
                                    "type": "SYSTEM_EVENT",
                                    "details": {
                                        "user_id": actor_user_id,
                                        "action_type": action_type
                                    },
                                    "timestamp": created_at.isoformat() if created_at else None
                                }
                            ]
                        }
                        
                    elif action_type in ['STAKE_ITC', 'UNSTAKE_ITC', 'MEMBERSHIP_UPGRADE']:
                        # Governance actions get governance effects
                        payload = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
                        
                        new_chain_effects = {
                            "effects": [
                                {
                                    "type": "GOVERNANCE_EVENT",
                                    "details": {
                                        "user_id": actor_user_id,
                                        "action_type": action_type,
                                        "payload": payload
                                    },
                                    "timestamp": created_at.isoformat() if created_at else None
                                }
                            ]
                        }
                        
                    else:
                        # Default effect for unknown action types
                        new_chain_effects = {
                            "effects": [
                                {
                                    "type": "ACTION_EVENT",
                                    "details": {
                                        "user_id": actor_user_id,
                                        "action_type": action_type
                                    },
                                    "timestamp": created_at.isoformat() if created_at else None
                                }
                            ]
                        }
                    
                    # Update the ActionBlock with new chain effects
                    db.session.execute(text("""
                        UPDATE actionblock 
                        SET chain_effects_json = :chain_effects
                        WHERE id = :id
                    """), {
                        'chain_effects': json.dumps(new_chain_effects),
                        'id': id
                    })
                    
                    print(f"   ✅ Created and applied default chain effects structure")
                    fixed_count += 1
                    
                elif isinstance(chain_effects, dict) and 'effects' not in chain_effects:
                    print(f"   ⚠️ Chain effects exist but no 'effects' key - restructuring")
                    
                    # Restructure to proper format
                    effects_list = []
                    for key, value in chain_effects.items():
                        if key != 'effects':
                            effects_list.append({
                                "type": key,
                                "details": value,
                                "timestamp": created_at.isoformat() if created_at else None
                            })
                    
                    new_chain_effects = {"effects": effects_list}
                    
                    # Update the ActionBlock
                    db.session.execute(text("""
                        UPDATE actionblock 
                        SET chain_effects_json = :chain_effects
                        WHERE id = :id
                    """), {
                        'chain_effects': json.dumps(new_chain_effects),
                        'id': id
                    })
                    
                    print(f"   ✅ Restructured chain effects to proper format")
                    fixed_count += 1
                    
                elif isinstance(chain_effects, dict) and 'effects' in chain_effects:
                    effects = chain_effects['effects']
                    print(f"   ✅ Chain Effects: {len(effects)} effects found")
                    for i, effect in enumerate(effects, 1):
                        print(f"      Effect {i}: {effect.get('type', 'Unknown')}")
                        
            except Exception as e:
                print(f"   ❌ Chain Effects parsing error: {e}")
                
                # Try to fix by creating basic structure
                basic_chain_effects = {
                    "effects": [
                        {
                            "type": "ACTION_EVENT",
                            "details": {
                                "user_id": actor_user_id,
                                "action_type": action_type
                            },
                            "timestamp": created_at.isoformat() if created_at else None
                        }
                    ]
                }
                
                try:
                    db.session.execute(text("""
                        UPDATE actionblock 
                        SET chain_effects_json = :chain_effects
                        WHERE id = :id
                    """), {
                        'chain_effects': json.dumps(basic_chain_effects),
                        'id': id
                    })
                    print(f"   ✅ Applied basic chain effects structure")
                    fixed_count += 1
                except Exception as e2:
                    print(f"   ❌ Failed to apply basic structure: {e2}")
        
        # Commit all changes
        try:
            db.session.commit()
            print(f"\n✅ Successfully fixed {fixed_count} ActionBlocks")
            return True
        except Exception as e:
            print(f"\n❌ Failed to commit changes: {e}")
            db.session.rollback()
            return False

def main():
    """Execute all ActionBlocks chain effects fix"""
    print("🚀 ALL ACTIONBLOCKS CHAIN EFFECTS FIX")
    print("=" * 80)
    
    success = fix_all_actionblocks()
    
    print("\n" + "=" * 80)
    if success:
        print("🎉 ALL ACTIONBLOCKS CHAIN EFFECTS FIX COMPLETE!")
        print("🔄 All action, upload, and governance blocks should now show correct chain effects!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 80)

if __name__ == "__main__":
    main()
