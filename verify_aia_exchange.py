"""
Verify AIA Exchange Economics
Test the AIA exchange functionality against real app.py behavior.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def verify_aia_exchange():
    """Verify AIA exchange calculations match app.py behavior."""
    
    print("🔍 VERIFYING AIA EXCHANGE ECONOMICS")
    print("=" * 60)
    print("Testing AIA exchange against real app.py implementation...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        print("\n📊 AIA EXCHANGE TESTS")
        print("=" * 60)
        
        # Test 1: Basic viewer exchange
        print("\n🔹 Test 1: Basic Viewer Exchange (1000 AIA)")
        result = kernel.compute_aia_exchange(1000.0, role="viewer", user_tier="Iron")
        
        if "error" in result:
            print(f"❌ Error: {result['error']}")
            return False
        
        print(f"  Used AIA: {result['used_aia']}")
        print(f"  Exchanges: {result['exchanges']}")
        print(f"  Total Seconds: {result['total_seconds']}")
        print(f"  Weights: {result['weights']}")
        print(f"  Burn Ratio: {result['burn_ratio']}")
        
        print(f"\n  Net Results (Viewer receives):")
        print(f"    MCCC: {result['net']['mccc']:.8f}")
        print(f"    Fuel: {result['net']['fuel']:.8f}")
        print(f"    Gas:  {result['net']['gas']:.8f}")
        
        print(f"\n  Burn Amounts (Chain receives):")
        print(f"    MCCC: {result['burn']['mccc']:.8f}")
        print(f"    Fuel: {result['burn']['fuel']:.8f}")
        print(f"    Gas:  {result['burn']['gas']:.8f}")
        
        # Test 2: Creator exchange
        print("\n🔹 Test 2: Creator Exchange (1000 AIA)")
        result_creator = kernel.compute_aia_exchange(1000.0, role="creator", user_tier="Iron")
        
        print(f"  Creator Weights: {result_creator['weights']}")
        print(f"\n  Net Results (Creator receives):")
        print(f"    MCCC: {result_creator['net']['mccc']:.8f}")
        print(f"    Fuel: {result_creator['net']['fuel']:.8f}")
        print(f"    Gas:  {result_creator['net']['gas']:.8f}")
        
        # Test 3: Insufficient AIA
        print("\n🔹 Test 3: Insufficient AIA (500 AIA)")
        result_insufficient = kernel.compute_aia_exchange(500.0, role="viewer", user_tier="Iron")
        
        if "error" in result_insufficient:
            print(f"  ✅ Correctly rejected: {result_insufficient['error']}")
        else:
            print(f"  ❌ Should have rejected insufficient AIA")
            return False
        
        # Test 4: Multiple exchanges
        print("\n🔹 Test 4: Multiple Exchanges (3500 AIA)")
        result_multiple = kernel.compute_aia_exchange(3500.0, role="viewer", user_tier="Iron")
        
        print(f"  Used AIA: {result_multiple['used_aia']}")
        print(f"  Exchanges: {result_multiple['exchanges']}")
        print(f"  Net MCCC: {result_multiple['net']['mccc']:.8f}")
        
        # Test 5: Tier multiplier effects
        print("\n🔹 Test 5: Tier Multiplier Effects")
        tiers = ['Iron', 'Bronze', 'Gold', 'Pearl']
        
        for tier in tiers:
            result_tier = kernel.compute_aia_exchange(1000.0, role="viewer", user_tier=tier)
            print(f"  {tier:8} Net MCCC: {result_tier['net']['mccc']:.8f}")
        
        print("\n🎯 VERIFICATION RESULTS")
        print("=" * 60)
        
        # Verify weight distributions are correct
        viewer_weights = result['weights']
        expected_viewer = {"mccc": 2/5, "fuel": 2/5, "gas": 1/5}
        
        weights_match = (
            abs(viewer_weights['mccc'] - expected_viewer['mccc']) < 0.001 and
            abs(viewer_weights['fuel'] - expected_viewer['fuel']) < 0.001 and
            abs(viewer_weights['gas'] - expected_viewer['gas']) < 0.001
        )
        
        print(f"✅ Viewer weight distribution: {'PASS' if weights_match else 'FAIL'}")
        
        # Verify burn ratio
        burn_ratio_correct = abs(result['burn_ratio'] - 0.18) < 0.001
        print(f"✅ Burn ratio (18%): {'PASS' if burn_ratio_correct else 'FAIL'}")
        
        # Verify AIA per exchange
        aia_per_exchange_correct = result['used_aia'] == 1000.0
        print(f"✅ AIA per exchange (1000): {'PASS' if aia_per_exchange_correct else 'FAIL'}")
        
        # Verify seconds per exchange
        seconds_per_exchange_correct = result['total_seconds'] == 4000.0
        print(f"✅ Seconds per exchange (4000): {'PASS' if seconds_per_exchange_correct else 'FAIL'}")
        
        # Verify creator gets different weights
        creator_weights = result_creator['weights']
        expected_creator = {"mccc": 2/11, "fuel": 3/11, "gas": 6/11}
        
        creator_weights_match = (
            abs(creator_weights['mccc'] - expected_creator['mccc']) < 0.001 and
            abs(creator_weights['fuel'] - expected_creator['fuel']) < 0.001 and
            abs(creator_weights['gas'] - expected_creator['gas']) < 0.001
        )
        
        print(f"✅ Creator weight distribution: {'PASS' if creator_weights_match else 'FAIL'}")
        
        # Verify creators don't get burned
        creator_no_burn = (
            abs(result_creator['net']['mccc'] - result_creator['tiered']['mccc']) < 0.000001 and
            abs(result_creator['net']['fuel'] - result_creator['tiered']['fuel']) < 0.000001 and
            abs(result_creator['net']['gas'] - result_creator['tiered']['gas']) < 0.000001
        )
        
        print(f"✅ Creator no burn: {'PASS' if creator_no_burn else 'FAIL'}")
        
        # Verify viewers get burned
        viewer_burned = (
            abs(result['net']['mccc'] - (result['tiered']['mccc'] - result['burn']['mccc'])) < 0.000001 and
            abs(result['net']['fuel'] - (result['tiered']['fuel'] - result['burn']['fuel'])) < 0.000001 and
            abs(result['net']['gas'] - (result['tiered']['gas'] - result['burn']['gas'])) < 0.000001
        )
        
        print(f"✅ Viewer burn applied: {'PASS' if viewer_burned else 'FAIL'}")
        
        all_tests_pass = (
            weights_match and burn_ratio_correct and aia_per_exchange_correct and
            seconds_per_exchange_correct and creator_weights_match and
            creator_no_burn and viewer_burned
        )
        
        return all_tests_pass
        
    except ImportError as e:
        print(f"❌ Could not import kernel: {e}")
        return False
    except Exception as e:
        print(f"❌ Error during verification: {e}")
        import traceback
        traceback.print_exc()
        return False

def show_aia_breakdown():
    """Show detailed AIA exchange breakdown."""
    print("\n📋 DETAILED AIA EXCHANGE BREAKDOWN")
    print("=" * 60)
    
    print("🎯 AIA EXCHANGE CONSTANTS (from app.py):")
    print("=" * 60)
    print("• AIA_PER_EXCHANGE: 1000.0 AIA points")
    print("• AIA_SECONDS: 4000.0 seconds (~66.7 minutes)")
    print("• CHAIN_BURN_RATIO: 0.18 (18% goes to chain)")
    
    print("\n📊 ROLE WEIGHT DISTRIBUTIONS:")
    print("=" * 60)
    print("Viewer (Listener):")
    print("  • MCCC: 2/5 (40%)")
    print("  • Fuel: 2/5 (40%)")
    print("  • Gas: 1/5 (20%)")
    print("  • Total: 100%")
    
    print("\nCreator:")
    print("  • MCCC: 2/11 (~18.2%)")
    print("  • Fuel: 3/11 (~27.3%)")
    print("  • Gas: 6/11 (~54.5%)")
    print("  • Total: 100%")
    
    print("\n🔥 BURN MECHANICS:")
    print("=" * 60)
    print("• Viewers: Lose 18% of rewards to chain (burn)")
    print("• Creators: Keep 100% of rewards (no burn)")
    print("• Chain: Receives 18% burn from viewers only")
    
    print("\n💎 TIER MULTIPLIER EFFECTS:")
    print("=" * 60)
    print("• Higher tiers get better rates on rewards")
    print("• Fuel/Gas costs are reduced for higher tiers")
    print("• MCCC gains are multiplied by tier bonus")
    
    print("\n📈 ECONOMIC IMPACT:")
    print("=" * 60)
    print("• 1000 AIA = 4000 seconds of playtime rewards")
    print("• Weighted by role distribution")
    print("• Tier multipliers applied")
    print("• 18% burn for viewers only")
    print("• Creates sustainable ad-view economy")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN AIA EXCHANGE VERIFICATION")
    print("=" * 60)
    print("🎯 Verifying AIA exchange economics against app.py")
    
    success = verify_aia_exchange()
    show_aia_breakdown()
    
    if success:
        print(f"\n🎉 AIA EXCHANGE VERIFICATION COMPLETE: All tests passed!")
        print("🚀 TOVS system ready for production with AIA exchange")
    else:
        print(f"\n⚠️  AIA EXCHANGE VERIFICATION COMPLETE: Some tests failed")
        print("🔧 Check AIA exchange implementation")
    
    sys.exit(0 if success else 1)
