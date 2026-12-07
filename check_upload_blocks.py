#!/usr/bin/env python3
"""
Check Upload Blocks Chain Effects
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
import json

def check_upload_blocks():
    """Check upload blocks chain effects"""
    with app.app_context():
        print("🔍 CHECKING UPLOAD BLOCKS")
        print("=" * 60)
        
        # Get upload blocks
        result = db.session.execute(text("""
            SELECT id, action_type, actor_user_id, 
                   payload_json, chain_effects_json, created_at
            FROM actionblock 
            WHERE action_type IN ('UPLOAD_TRACK', 'UPDATE_TRACK', 'LIVE_SESSION_SAVE', 'BOOST_TRACK')
            ORDER BY created_at DESC
            LIMIT 5
        """)).fetchall()
        
        print(f"📊 Found {len(result)} upload blocks")
        
        for block in result:
            id, action_type, actor_user_id, payload_json, chain_effects_json, created_at = block
            
            print(f"\n🟨 Upload Block ID {id}")
            print(f"   Action Type: {action_type}")
            print(f"   Actor User ID: {actor_user_id}")
            print(f"   Created: {created_at}")
            
            # Check chain effects
            print(f"   🔗 Chain Effects Raw: {chain_effects_json}")
            
            try:
                chain_effects = json.loads(chain_effects_json) if isinstance(chain_effects_json, str) else chain_effects_json
                
                if chain_effects and 'effects' in chain_effects:
                    effects = chain_effects['effects']
                    print(f"   ✅ Chain Effects: {len(effects)} effects found")
                    for i, effect in enumerate(effects, 1):
                        print(f"      Effect {i}: {effect.get('type', 'Unknown')}")
                elif chain_effects:
                    print(f"   ⚠️ Chain Effects: {len(chain_effects)} items but no 'effects' key")
                    print(f"   🔍 Available keys: {list(chain_effects.keys())}")
                else:
                    print(f"   ❌ Chain Effects: EMPTY")
                    
            except Exception as e:
                print(f"   ❌ Chain Effects parsing error: {e}")

def main():
    """Execute upload blocks check"""
    print("🚀 UPLOAD BLOCKS DIAGNOSIS")
    print("=" * 80)
    
    check_upload_blocks()
    
    print("\n" + "=" * 80)
    print("🎉 UPLOAD BLOCKS DIAGNOSIS COMPLETE!")
    print("🔄 Review output above to identify exact issue")
    print("=" * 80)

if __name__ == "__main__":
    main()
