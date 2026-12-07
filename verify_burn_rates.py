"""
Verify Burn Rate Configurations
Test that different systems use correct burn rates.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def verify_burn_rates():
    """Verify burn rate configurations are correct."""
    
    print("🔍 VERIFYING BURN RATE CONFIGURATIONS")
    print("=" * 60)
    print("Testing burn rates for different economic systems...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        print("\n📊 BURN RATE CONFIGURATIONS")
        print("=" * 60)
        
        expected_rates = {
            # PIA, TIA & Ad-InterActions: 18% burn rate
            "profile_interactions": 0.18,
            "track_interactions": 0.18,
            "advertising": 0.18,
            "aia_exchange": 0.18,
            
            # Sessions/Stream & SIA's: 13% burn rate
            "sia_interactions": 0.13,
            "campaign_playtime": 0.13,
            "stream_playtime": 0.13,
            
            # Track playtime: 18% burn rate
            "track_playtime": 0.18,
        }
        
        all_correct = True
        
        for system, expected_rate in expected_rates.items():
            actual_rate = kernel.burn_rates.get(system, 0.0)
            is_correct = abs(actual_rate - expected_rate) < 0.001
            
            status = "✅" if is_correct else "❌"
            print(f"{status} {system:20} - Expected: {expected_rate:.2f}, Actual: {actual_rate:.2f}")
            
            if not is_correct:
                all_correct = False
        
        print(f"\n🎯 BURN RATE VERIFICATION: {'✅ ALL CORRECT' if all_correct else '❌ SOME INCORRECT'}")
        
        return all_correct
        
    except ImportError as e:
        print(f"❌ Could not import kernel: {e}")
        return False
    except Exception as e:
        print(f"❌ Error during verification: {e}")
        import traceback
        traceback.print_exc()
        return False

def calculate_sia_with_correct_burn():
    """Calculate SIA values with correct 13% burn rate."""
    print("\n📋 RECALCULATING SIA WITH 13% BURN RATE")
    print("=" * 60)
    
    # Original SIA costs from live_session.html (viewer pays these)
    sia_costs = {
        'love': {'mccc': -0.000340, 'fuel': -0.006000, 'gas': -0.002100},
        'boost': {'mccc': -0.001050, 'fuel': -0.012500, 'gas': -0.004200},
        'tip': {'mccc': -0.003300, 'fuel': -0.022000, 'gas': -0.009500}
    }
    
    BURN_RATE = 0.13  # 13% for SIA interactions
    
    print("🎯 SIA COST BREAKDOWN WITH 13% BURN:")
    print("=" * 60)
    
    for interaction, viewer_costs in sia_costs.items():
        print(f"\n{interaction.upper()}:")
        print(f"  Viewer Costs:")
        print(f"    MCCC: {viewer_costs['mccc']:.6f}")
        print(f"    Fuel: {viewer_costs['fuel']:.6f}")
        print(f"    Gas:  {viewer_costs['gas']:.6f}")
        
        # Calculate burn amounts (13% of absolute viewer costs)
        burn_amounts = {}
        for token, cost in viewer_costs.items():
            burn_amounts[token] = abs(cost) * BURN_RATE
        
        print(f"  Chain Burn (13%):")
        print(f"    MCCC: {burn_amounts['mccc']:.6f}")
        print(f"    Fuel: {burn_amounts['fuel']:.6f}")
        print(f"    Gas:  {burn_amounts['gas']:.6f}")
        
        # Calculate creator rewards (viewer costs + burn)
        creator_rewards = {}
        for token, cost in viewer_costs.items():
            creator_rewards[token] = burn_amounts[token] + abs(cost) * 0.3  # 30% to creator
        
        print(f"  Creator Rewards (30% of total):")
        print(f"    MCCC: {creator_rewards['mccc']:.6f}")
        print(f"    Fuel: {creator_rewards['fuel']:.6f}")
        print(f"    Gas:  {creator_rewards['gas']:.6f}")
        
        # Calculate chain rewards (70% of total)
        chain_rewards = {}
        for token, cost in viewer_costs.items():
            chain_rewards[token] = abs(cost) * 0.7  # 70% to chain
        
        print(f"  Chain Rewards (70% of total):")
        print(f"    MCCC: {chain_rewards['mccc']:.6f}")
        print(f"    Fuel: {chain_rewards['fuel']:.6f}")
        print(f"    Gas:  {chain_rewards['gas']:.6f}")
        
        # Verify conservation
        total_mccc = viewer_costs['mccc'] + creator_rewards['mccc'] + chain_rewards['mccc']
        total_fuel = viewer_costs['fuel'] + creator_rewards['fuel'] + chain_rewards['fuel']
        total_gas = viewer_costs['gas'] + creator_rewards['gas'] + chain_rewards['gas']
        
        print(f"  Conservation Check:")
        print(f"    MCCC Total: {total_mccc:.6f} (should be ~0)")
        print(f"    Fuel Total: {total_fuel:.6f} (should be ~0)")
        print(f"    Gas Total:  {total_gas:.6f} (should be ~0)")

def show_burn_rate_summary():
    """Show summary of burn rate configurations."""
    print("\n📋 BURN RATE CONFIGURATION SUMMARY")
    print("=" * 60)
    
    print("🎯 SYSTEM BURN RATES:")
    print("=" * 60)
    print("18% BURN RATE:")
    print("  • Profile Interactions (PIA)")
    print("  • Track Interactions (TIA)")
    print("  • Advertising")
    print("  • AIA Exchange")
    print("  • Track Playtime")
    
    print("\n13% BURN RATE:")
    print("  • SIA Interactions (Live Sessions)")
    print("  • Campaign Playtime")
    print("  • Stream Playtime")
    
    print("\n🔥 ECONOMIC IMPACT:")
    print("=" * 60)
    print("• Higher burn rate = more resources to chain")
    print("• Lower burn rate = more rewards to users")
    print("• SIA gets lower burn to encourage live interaction")
    print("• Standard interactions maintain 18% burn for sustainability")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN BURN RATE VERIFICATION")
    print("=" * 60)
    print("🎯 Verifying burn rate configurations")
    
    success = verify_burn_rates()
    calculate_sia_with_correct_burn()
    show_burn_rate_summary()
    
    if success:
        print(f"\n🎉 BURN RATE VERIFICATION COMPLETE: All configurations correct!")
        print("🚀 Ready to update SIA values with 13% burn rate")
    else:
        print(f"\n⚠️  BURN RATE VERIFICATION COMPLETE: Some configurations incorrect")
        print("🔧 Update burn rate configurations")
    
    sys.exit(0 if success else 1)
