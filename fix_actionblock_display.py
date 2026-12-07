#!/usr/bin/env python3
"""
Fix ActionBlock Display Issues
Fixes chain effects counting and display problems in the I3lockchain view
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import app, db
from sqlalchemy import text
import json

def check_actionblock_data():
    """Check ActionBlock data structure in database"""
    with app.app_context():
        print("🔍 CHECKING ACTIONBLOCK DATA STRUCTURE")
        print("=" * 60)
        
        # Get the ActionBlock
        result = db.session.execute(text("""
            SELECT id, block_number, action_type, actor_user_id, 
                   payload_json, chain_effects_json, created_at
            FROM actionblock 
            WHERE action_type = 'FREEBIE_TRANSFER'
            ORDER BY block_number ASC
        """)).fetchall()
        
        print(f"📊 Found {len(result)} FREEBIE_TRANSFER ActionBlocks")
        
        for block in result:
            id, block_number, action_type, actor_user_id, payload_json, chain_effects_json, created_at = block
            
            print(f"\n🔵 ActionBlock ID {id} (Block #{block_number})")
            print(f"   Actor User ID: {actor_user_id}")
            print(f"   Created: {created_at}")
            
            # Check payload
            try:
                payload = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
                print(f"   ✅ Payload valid: {len(payload)} keys")
                if 'freebie_transfers' in payload:
                    transfers = payload['freebie_transfers']
                    print(f"   📦 Freebie transfers: {transfers}")
            except Exception as e:
                print(f"   ❌ Payload invalid: {e}")
            
            # Check chain effects - THIS IS THE KEY
            print(f"   🔗 Chain Effects Raw: {chain_effects_json}")
            
            try:
                chain_effects = json.loads(chain_effects_json) if isinstance(chain_effects_json, str) else chain_effects_json
                
                if chain_effects and 'effects' in chain_effects:
                    effects = chain_effects['effects']
                    print(f"   ✅ Chain Effects: {len(effects)} effects found")
                    for i, effect in enumerate(effects, 1):
                        print(f"      Effect {i}: {effect.get('type', 'Unknown')}")
                        if effect.get('type') == 'FREEBIE_TRANSFER':
                            details = effect.get('details', {})
                            print(f"         User ID: {details.get('user_id')}")
                            print(f"         Transfers: {details.get('transfers')}")
                        elif effect.get('type') == 'ECONOMIC_EVENT':
                            details = effect.get('details', {})
                            print(f"         Event Type: {details.get('event_type')}")
                            print(f"         Resource Transfers: {details.get('resource_transfers')}")
                else:
                    print(f"   ❌ Chain Effects: No 'effects' key found")
                    print(f"   🔍 Available keys: {list(chain_effects.keys()) if chain_effects else 'None'}")
                    
            except Exception as e:
                print(f"   ❌ Chain Effects parsing error: {e}")

def test_actionblock_wrapper():
    """Test the ActionBlockWrapper logic from the I3lockchain view"""
    with app.app_context():
        print("\n🧪 TESTING ACTIONBLOCK WRAPPER LOGIC")
        print("=" * 60)
        
        # Get the ActionBlock
        action_block = db.session.execute(text("""
            SELECT id, block_number, action_type, actor_user_id, 
                   payload_json, chain_effects_json, created_at
            FROM actionblock 
            WHERE action_type = 'FREEBIE_TRANSFER'
            LIMIT 1
        """)).fetchone()
        
        if not action_block:
            print("❌ No FREEBIE_TRANSFER ActionBlocks found")
            return
        
        id, block_number, action_type, actor_user_id, payload_json, chain_effects_json, created_at = action_block
        
        # Simulate the ActionBlockWrapper class logic
        class TestActionBlockWrapper:
            def __init__(self, action_block_data):
                self.id = action_block_data[0]
                self.block_number = action_block_data[1]
                self.action_type = action_block_data[2]
                self.actor_user_id = action_block_data[3]
                self.payload_json = action_block_data[4]
                self.chain_effects_json = action_block_data[5]
                self.created_at = action_block_data[6]
                
                # Count transactions and chain effects
                self.transaction_count = 0
                self.chain_effects_count = 0
                
                # Count chain effects - EXACT LOGIC FROM APP.PY
                if self.chain_effects_json:
                    if isinstance(self.chain_effects_json, dict):
                        if 'effects' in self.chain_effects_json:
                            self.chain_effects_count = len(self.chain_effects_json['effects'])
                        else:
                            # Count all keys in the chain_effects_json dict
                            self.chain_effects_count = len(self.chain_effects_json)
                    elif isinstance(self.chain_effects_json, list):
                        self.chain_effects_count = len(self.chain_effects_json)
                    else:
                        self.chain_effects_count = 1  # At least one effect exists
                else:
                    self.chain_effects_count = 0
        
        wrapper = TestActionBlockWrapper(action_block)
        
        print(f"📊 Wrapper Results:")
        print(f"   ID: {wrapper.id}")
        print(f"   Block Number: {wrapper.block_number}")
        print(f"   Action Type: {wrapper.action_type}")
        print(f"   Chain Effects Count: {wrapper.chain_effects_count}")
        print(f"   Transaction Count: {wrapper.transaction_count}")
        
        # Show what the template would see
        print(f"\n📋 Template Variables:")
        print(f"   block.chain_effects_count: {wrapper.chain_effects_count}")
        print(f"   block.chain_effects_json: {wrapper.chain_effects_json}")
        
        # Test template conditions
        print(f"\n🔍 Template Logic Tests:")
        print(f"   block.chain_effects_json and block.chain_effects_json.effects: {wrapper.chain_effects_json and (isinstance(wrapper.chain_effects_json, dict) and 'effects' in wrapper.chain_effects_json)}")
        
        if wrapper.chain_effects_json and isinstance(wrapper.chain_effects_json, dict) and 'effects' in wrapper.chain_effects_json:
            effects = wrapper.chain_effects_json['effects']
            print(f"   Effects found: {len(effects)}")
            for effect in effects:
                print(f"      - {effect.get('type', 'Unknown')}")
        else:
            print(f"   No effects found in template logic")

def fix_template_if_needed():
    """Create a fixed template if needed"""
    print("\n🔧 CREATING FIXED TEMPLATE")
    print("=" * 60)
    
    # Read current template
    template_path = "/home/i3lackout/Documents/musicchaini3_backup_extracted/templates/I3lockchain_view.html"
    
    try:
        with open(template_path, 'r') as f:
            template_content = f.read()
        
        # Find the problematic section
        lines = template_content.split('\n')
        
        # Look for the transaction count section
        for i, line in enumerate(lines):
            if 'ce_count = block.chain_effects_count' in line:
                print(f"📍 Found chain_effects_count line at {i}: {line.strip()}")
                
                # Show surrounding context
                start = max(0, i-3)
                end = min(len(lines), i+8)
                print(f"📋 Context (lines {start}-{end}):")
                for j in range(start, end):
                    marker = ">>> " if j == i else "    "
                    print(f"{marker}{j}: {lines[j]}")
                break
        else:
            print("❌ Could not find chain_effects_count line in template")
            
    except Exception as e:
        print(f"❌ Error reading template: {e}")

def main():
    """Execute ActionBlock display diagnosis and fixes"""
    print("🚀 ACTIONBLOCK DISPLAY FIX")
    print("=" * 80)
    
    # Check ActionBlock data
    check_actionblock_data()
    
    # Test wrapper logic
    test_actionblock_wrapper()
    
    # Check template
    fix_template_if_needed()
    
    print("\n" + "=" * 80)
    print("🎉 ACTIONBLOCK DISPLAY DIAGNOSIS COMPLETE!")
    print("🔄 Review the output above to identify the exact issue")
    print("=" * 80)

if __name__ == "__main__":
    main()
