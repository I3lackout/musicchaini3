#!/usr/bin/env python3
"""
Test script for ActionBlock account deletion functionality
"""

import sys
import os
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

def test_action_block_factory():
    """Test the ActionBlock factory for account deletion"""
    print("🧪 Testing ActionBlock Factory for Account Deletion...")
    
    try:
        from action_block_factory import create_account_deletion
        print("✅ ActionBlock factory imported successfully")
        
        # Mock user object
        class MockUser:
            def __init__(self):
                self.id = 1
                self.username = "testuser"
                self.email = "test@example.com"
                self.money_balance = 100.0
                self.money_usd_balance = 50.0
                self.mccc_balance = 25.5
                self.itc_balance = 10.0
                self.mc_balance = 5.0
                self.fuel_balance = 3.0
                self.gas_balance = 2.0
        
        user = MockUser()
        confirmation_text = "DELETE MY ACCOUNT"
        positive_balances = {
            'money': 100.0,
            'mccc': 25.5,
            'fuel': 3.0,
            'gas': 2.0
        }
        deleted_track_ids = [1, 2, 3]
        total_resources = 130.5
        
        print("🔧 Creating ActionBlock...")
        action_block = create_account_deletion(
            user=user,
            confirmation_text=confirmation_text,
            positive_balances=positive_balances,
            deleted_track_ids=deleted_track_ids,
            total_resources=total_resources
        )
        
        print(f"✅ ActionBlock created successfully!")
        print(f"   Block Hash: {action_block.block_hash}")
        print(f"   Action Type: {action_block.action_type}")
        print(f"   Actor User ID: {action_block.actor_user_id}")
        print(f"   Payload keys: {list(action_block.payload_json.keys()) if action_block.payload_json else 'None'}")
        print(f"   Chain Effects: {len(action_block.chain_effects_json.get('effects', [])) if action_block.chain_effects_json else 0}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing ActionBlock factory: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_action_block_enrichment():
    """Test the ActionBlock enrichment for account deletion"""
    print("\n🧪 Testing ActionBlock Enrichment for Account Deletion...")
    
    try:
        from action_block_factory import create_account_deletion
        from action_block_transactions import enrich_action_block_with_transactions
        
        # Mock user object
        class MockUser:
            def __init__(self):
                self.id = 2
                self.username = "testuser2"
                self.email = "test2@example.com"
                self.money_balance = 200.0
                self.money_usd_balance = 100.0
                self.mccc_balance = 50.0
                self.itc_balance = 20.0
                self.mc_balance = 10.0
                self.fuel_balance = 5.0
                self.gas_balance = 3.0
        
        user = MockUser()
        confirmation_text = "DELETE MY ACCOUNT"
        positive_balances = {
            'money': 200.0,
            'mccc': 50.0,
            'itc': 20.0
        }
        deleted_track_ids = [4, 5, 6, 7]
        total_resources = 270.0
        
        print("🔧 Creating ActionBlock...")
        action_block = create_account_deletion(
            user=user,
            confirmation_text=confirmation_text,
            positive_balances=positive_balances,
            deleted_track_ids=deleted_track_ids,
            total_resources=total_resources
        )
        
        print("🔧 Enriching ActionBlock with transaction data...")
        additional_data = {
            'username': user.username,
            'email': user.email,
            'positive_balances': positive_balances,
            'deleted_track_ids': deleted_track_ids,
            'total_resources': total_resources
        }
        
        success = enrich_action_block_with_transactions(action_block, additional_data)
        
        if success:
            print("✅ ActionBlock enrichment completed successfully!")
            print(f"   Chain Effects: {len(action_block.chain_effects_json.get('effects', [])) if action_block.chain_effects_json else 0}")
            
            # Print some chain effects for verification
            if action_block.chain_effects_json and 'effects' in action_block.chain_effects_json:
                for i, effect in enumerate(action_block.chain_effects_json['effects'][:3]):  # Show first 3
                    print(f"   Effect {i+1}: {effect.get('type', 'Unknown')}")
        else:
            print("❌ ActionBlock enrichment failed")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing ActionBlock enrichment: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests"""
    print("🚀 Starting ActionBlock Account Deletion Tests\n")
    
    factory_success = test_action_block_factory()
    enrichment_success = test_action_block_enrichment()
    
    print(f"\n📊 Test Results:")
    print(f"   Factory Test: {'✅ PASSED' if factory_success else '❌ FAILED'}")
    print(f"   Enrichment Test: {'✅ PASSED' if enrichment_success else '❌ FAILED'}")
    
    if factory_success and enrichment_success:
        print("\n🎉 All tests passed! ActionBlock account deletion is working correctly.")
        return 0
    else:
        print("\n💥 Some tests failed. Please check the implementation.")
        return 1

if __name__ == '__main__':
    sys.exit(main())
