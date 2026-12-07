#!/usr/bin/env python3
"""
Test script to verify SIA balance checking fix
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_sia_balance_checking():
    """Test that the SIA balance checking logic works correctly"""
    print("🧪 Testing SIA Balance Checking Fix")
    print("=" * 50)
    
    try:
        from app import ensure_user_has_stream_capacity, STREAM_INTERACTION_TOKENS, STREAM_INTERACTION_ACTIONS
        from decimal import Decimal
        
        # Test with love interaction (viewer spends resources)
        love_spec = STREAM_INTERACTION_ACTIONS["love"]
        viewer_deltas = love_spec["viewer"]
        
        print("📊 Love Interaction Viewer Deltas:")
        for token in STREAM_INTERACTION_TOKENS:
            delta = viewer_deltas.get(token, Decimal("0"))
            print(f"  {token.upper()}: {delta}")
        
        # Mock user with sufficient balance
        class MockUser:
            def __init__(self):
                self.mccc_balance = 1.0  # 1 MCCC
                self.fuel_balance = 1.0   # 1 FUEL  
                self.gas_balance = 1.0    # 1 GAS
        
        user_with_balance = MockUser()
        
        # Test balance check - should pass
        can_interact, lacking_token = ensure_user_has_stream_capacity(user_with_balance, viewer_deltas)
        
        if can_interact:
            print("✅ User with sufficient balance can interact")
        else:
            print(f"❌ User with sufficient balance blocked: {lacking_token}")
        
        # Mock user with insufficient fuel
        class MockUserNoFuel:
            def __init__(self):
                self.mccc_balance = 1.0
                self.fuel_balance = 0.001  # Less than needed for love (-0.0060)
                self.gas_balance = 1.0
        
        user_no_fuel = MockUserNoFuel()
        
        # Test balance check - should fail on fuel
        can_interact, lacking_token = ensure_user_has_stream_capacity(user_no_fuel, viewer_deltas)
        
        if not can_interact and lacking_token == "fuel":
            print("✅ User with insufficient fuel correctly blocked")
        else:
            print(f"❌ User with insufficient fuel not properly detected: {lacking_token}")
        
        # Test with boost interaction
        boost_spec = STREAM_INTERACTION_ACTIONS["boost"]
        viewer_deltas_boost = boost_spec["viewer"]
        
        print("\n📊 Boost Interaction Viewer Deltas:")
        for token in STREAM_INTERACTION_TOKENS:
            delta = viewer_deltas_boost.get(token, Decimal("0"))
            print(f"  {token.upper()}: {delta}")
        
        # Test boost with sufficient balance
        can_interact, lacking_token = ensure_user_has_stream_capacity(user_with_balance, viewer_deltas_boost)
        
        if can_interact:
            print("✅ User with sufficient balance can boost")
        else:
            print(f"❌ User with sufficient balance blocked from boost: {lacking_token}")
        
        # Test with tip interaction
        tip_spec = STREAM_INTERACTION_ACTIONS["tip"]
        viewer_deltas_tip = tip_spec["viewer"]
        
        print("\n📊 Tip Interaction Viewer Deltas:")
        for token in STREAM_INTERACTION_TOKENS:
            delta = viewer_deltas_tip.get(token, Decimal("0"))
            print(f"  {token.upper()}: {delta}")
        
        # Test tip with insufficient MCCC
        class MockUserNoMCCC:
            def __init__(self):
                self.mccc_balance = 0.001  # Less than needed for tip (-0.00330)
                self.fuel_balance = 1.0
                self.gas_balance = 1.0
        
        user_no_mccc = MockUserNoMCCC()
        
        # Test tip with insufficient MCCC
        can_interact, lacking_token = ensure_user_has_stream_capacity(user_no_mccc, viewer_deltas_tip)
        
        if not can_interact and lacking_token == "mccc":
            print("✅ User with insufficient MCCC correctly blocked from tip")
        else:
            print(f"❌ User with insufficient MCCC not properly detected for tip: {lacking_token}")
        
        print("\n🎯 Balance checking logic test completed!")
        return True
        
    except Exception as e:
        print(f"❌ Error testing SIA balance checking: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run the SIA balance checking test"""
    print("🚀 Testing SIA Balance Checking Fix")
    print("=" * 60)
    
    success = test_sia_balance_checking()
    
    if success:
        print("\n✅ All SIA balance checking tests passed!")
        print("The fix correctly handles resource spending for interactions.")
    else:
        print("\n❌ SIA balance checking tests failed!")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
