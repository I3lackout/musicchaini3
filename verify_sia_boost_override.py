"""
Verify SIA Boost Event Override
Test that SIA boost uses the correct 13% burn rate with event override.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_sia_boost_burn_override():
    """Test that SIA boost uses event override (13%) vs category fallback."""
    
    print("🔍 TESTING SIA BOOST BURN OVERRIDE")
    print("=" * 60)
    print("Verifying SIA boost uses correct 13% burn rate with event override...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Check burn configuration
        burn_config = kernel.burn_config
        events = burn_config.get("events", {})
        categories = burn_config.get("categories", {})
        
        print(f"📊 BURN CONFIGURATION:")
        print(f"   SIA category burn rate: {categories.get('sia_interactions', 'NOT FOUND')}")
        print(f"   Love event override: {events.get('love', 'NOT FOUND')}")
        print(f"   SIA boost event override: {events.get('sia_boost', 'NOT FOUND')}")
        print(f"   Tip event override: {events.get('tip', 'NOT FOUND')}")
        
        # Test burn rate resolution priority
        print(f"\n🔹 BURN RATE RESOLUTION TESTS:")
        
        # Test 1: SIA boost should use event override (13%)
        sia_boost_burn = kernel.resolve_burn_rate(category="sia_interactions", event="sia_boost")
        print(f"   SIA boost (category + event): {sia_boost_burn}")
        
        # Test 2: Regular boost should use track category (18%)
        track_boost_burn = kernel.resolve_burn_rate(category="track_interactions", event="boost")
        print(f"   Track boost (category + event): {track_boost_burn}")
        
        # Test 3: SIA love should use event override (13%)
        sia_love_burn = kernel.resolve_burn_rate(category="sia_interactions", event="love")
        print(f"   SIA love (category + event): {sia_love_burn}")
        
        # Test 4: SIA interactions without event should use category (13%)
        sia_category_burn = kernel.resolve_burn_rate(category="sia_interactions", event=None)
        print(f"   SIA category only: {sia_category_burn}")
        
        # Verify correct burn rates
        expected_rates = {
            "sia_boost": 0.13,
            "track_boost": 0.18,
            "sia_love": 0.13,
            "sia_category": 0.13
        }
        
        actual_rates = {
            "sia_boost": float(sia_boost_burn),
            "track_boost": float(track_boost_burn),
            "sia_love": float(sia_love_burn),
            "sia_category": float(sia_category_burn)
        }
        
        print(f"\n📋 VERIFICATION RESULTS:")
        all_correct = True
        
        for test_name, expected in expected_rates.items():
            actual = actual_rates[test_name]
            is_correct = abs(actual - expected) < 0.001
            status = "✅" if is_correct else "❌"
            print(f"   {status} {test_name}: Expected {expected}, Got {actual}")
            
            if not is_correct:
                all_correct = False
        
        # Test kernel delta computation with meta information
        print(f"\n🔹 KERNEL DELTA TESTS:")
        
        # SIA boost computation
        sia_boost_delta = kernel.compute_delta(
            event_type="sia_boost",
            count=1,
            category="sia_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        # Track boost computation  
        track_boost_delta = kernel.compute_delta(
            event_type="boost",
            count=1,
            category="track_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"   SIA boost meta burn rate: {sia_boost_delta['meta']['burn_rate']}")
        print(f"   Track boost meta burn rate: {track_boost_delta['meta']['burn_rate']}")
        
        # Verify meta burn rates
        sia_meta_correct = abs(sia_boost_delta['meta']['burn_rate'] - 0.13) < 0.001
        track_meta_correct = abs(track_boost_delta['meta']['burn_rate'] - 0.18) < 0.001
        
        print(f"   ✅ SIA boost meta burn rate: {'CORRECT' if sia_meta_correct else 'INCORRECT'}")
        print(f"   ✅ Track boost meta burn rate: {'CORRECT' if track_meta_correct else 'INCORRECT'}")
        
        overall_success = all_correct and sia_meta_correct and track_meta_correct
        
        print(f"\n🎯 SIA BOOST BURN OVERRIDE: {'✅ WORKING' if overall_success else '❌ ISSUES'}")
        return overall_success
        
    except Exception as e:
        print(f"❌ Error testing SIA boost burn override: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_sia_vs_track_boost_comparison():
    """Compare SIA boost vs track boost economics with different burn rates."""
    
    print("\n🔍 TESTING SIA VS TRACK BOOST COMPARISON")
    print("=" * 60)
    print("Comparing economic differences between SIA boost (13%) and track boost (18%)...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        from musicchain.core.ResourceEngine import ResourceEngine
        
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Get kernel deltas
        sia_boost_delta = kernel.compute_delta(
            event_type="sia_boost",
            count=1,
            category="sia_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        track_boost_delta = kernel.compute_delta(
            event_type="boost",
            count=1,
            category="track_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        # Get ResourceEngine flows
        sia_flow = ResourceEngine.compute_interaction_flow("boost", category="sia_interactions")
        track_flow = ResourceEngine.compute_interaction_flow("boost", category="track_interactions")
        
        print(f"📊 ECONOMIC COMPARISON (1 boost):")
        print("=" * 40)
        
        print(f"\n🔹 ACTIVIST COMPARISON:")
        print(f"   SIA Boost MCCC: {float(sia_boost_delta['activist']['mccc']):.6f}")
        print(f"   Track Boost MCCC: {float(track_boost_delta['activist']['mccc']):.6f}")
        print(f"   Difference: {float(sia_boost_delta['activist']['mccc']) - float(track_boost_delta['activist']['mccc']):.6f}")
        
        print(f"   SIA Boost Fuel: {float(sia_boost_delta['activist']['fuel']):.6f}")
        print(f"   Track Boost Fuel: {float(track_boost_delta['activist']['fuel']):.6f}")
        print(f"   Difference: {float(sia_boost_delta['activist']['fuel']) - float(track_boost_delta['activist']['fuel']):.6f}")
        
        print(f"\n🔹 CREATOR COMPARISON:")
        print(f"   SIA Boost MCCC: {float(sia_boost_delta['creator']['mccc']):.6f}")
        print(f"   Track Boost MCCC: {float(track_boost_delta['creator']['mccc']):.6f}")
        print(f"   Difference: {float(sia_boost_delta['creator']['mccc']) - float(track_boost_delta['creator']['mccc']):.6f}")
        
        print(f"   SIA Boost Fuel: {float(sia_boost_delta['creator']['fuel']):.6f}")
        print(f"   Track Boost Fuel: {float(track_boost_delta['creator']['fuel']):.6f}")
        print(f"   Difference: {float(sia_boost_delta['creator']['fuel']) - float(track_boost_delta['creator']['fuel']):.6f}")
        
        print(f"\n🔹 CHAIN COMPARISON:")
        print(f"   SIA Boost MCCC: {float(sia_boost_delta['chain']['mccc']):.6f}")
        print(f"   Track Boost MCCC: {float(track_boost_delta['chain']['mccc']):.6f}")
        print(f"   Difference: {float(sia_boost_delta['chain']['mccc']) - float(track_boost_delta['chain']['mccc']):.6f}")
        
        print(f"   SIA Boost Fuel: {float(sia_boost_delta['chain']['fuel']):.6f}")
        print(f"   Track Boost Fuel: {float(track_boost_delta['chain']['fuel']):.6f}")
        print(f"   Difference: {float(sia_boost_delta['chain']['fuel']) - float(track_boost_delta['chain']['fuel']):.6f}")
        
        # Calculate burn intensity comparison
        sia_net_mccc = abs(float(sia_boost_delta['activist']['mccc']) + 
                         float(sia_boost_delta['creator']['mccc']) + 
                         float(sia_boost_delta['chain']['mccc']))
        sia_net_fuel = abs(float(sia_boost_delta['activist']['fuel']) + 
                         float(sia_boost_delta['creator']['fuel']) + 
                         float(sia_boost_delta['chain']['fuel']))
        sia_net_gas = abs(float(sia_boost_delta['activist']['gas']) + 
                        float(sia_boost_delta['creator']['gas']) + 
                        float(sia_boost_delta['chain']['gas']))
        sia_burn_intensity = sia_net_mccc + sia_net_fuel + sia_net_gas
        
        track_net_mccc = abs(float(track_boost_delta['activist']['mccc']) + 
                          float(track_boost_delta['creator']['mccc']) + 
                          float(track_boost_delta['chain']['mccc']))
        track_net_fuel = abs(float(track_boost_delta['activist']['fuel']) + 
                          float(track_boost_delta['creator']['fuel']) + 
                          float(track_boost_delta['chain']['fuel']))
        track_net_gas = abs(float(track_boost_delta['activist']['gas']) + 
                         float(track_boost_delta['creator']['gas']) + 
                         float(track_boost_delta['chain']['gas']))
        track_burn_intensity = track_net_mccc + track_net_fuel + track_net_gas
        
        print(f"\n🔥 BURN INTENSITY COMPARISON:")
        print(f"   SIA Boost burn intensity: {sia_burn_intensity:.6f}")
        print(f"   Track Boost burn intensity: {track_burn_intensity:.6f}")
        print(f"   Difference: {sia_burn_intensity - track_burn_intensity:.6f}")
        
        # Show burn rate impact
        print(f"\n🎯 BURN RATE IMPACT:")
        print(f"   SIA Boost burn rate: {sia_boost_delta['meta']['burn_rate']} (13%)")
        print(f"   Track Boost burn rate: {track_boost_delta['meta']['burn_rate']} (18%)")
        print(f"   Burn rate difference: {float(track_boost_delta['meta']['burn_rate']) - float(sia_boost_delta['meta']['burn_rate']):.2f}")
        
        print(f"\n✅ SIA VS TRACK BOOST COMPARISON COMPLETE")
        return True
        
    except Exception as e:
        print(f"❌ Error comparing SIA vs track boost: {e}")
        import traceback
        traceback.print_exc()
        return False

def show_burn_override_hierarchy():
    """Show the burn rate resolution hierarchy with SIA boost."""
    
    print("\n📋 BURN RATE RESOLUTION HIERARCHY")
    print("=" * 60)
    
    print("🎯 PRIORITY ORDER:")
    print("=" * 60)
    print("1. Event-specific override (highest priority)")
    print("2. Category-specific override")
    print("3. Default burn rate (lowest priority)")
    
    print("\n📊 CURRENT CONFIGURATION:")
    print("=" * 60)
    print("Event Overrides:")
    print("  • like: 0.18 (track interaction)")
    print("  • boost: 0.18 (track interaction)")
    print("  • follow: 0.18 (track interaction)")
    print("  • download: 0.18 (track interaction)")
    print("  • comment: 0.18 (track interaction)")
    print("  • love: 0.13 (SIA interaction)")
    print("  • sia_boost: 0.13 (SIA interaction) ✨ NEW")
    print("  • tip: 0.13 (SIA interaction)")
    
    print("\nCategory Overrides:")
    print("  • track_interactions: 0.18")
    print("  • sia_interactions: 0.13")
    print("  • session-playtime: 0.13")
    print("  • campaign_playtime: 0.13")
    print("  • stream_playtime: 0.13")
    print("  • track_playtime: 0.18")
    
    print("\n🔥 RESOLUTION EXAMPLES:")
    print("=" * 60)
    print("SIA Boost:")
    print("  1. Check event override: sia_boost = 0.13 ✅")
    print("  2. Uses 13% burn rate")
    
    print("\nTrack Boost:")
    print("  1. Check event override: boost = 0.18 ✅")
    print("  2. Uses 18% burn rate")
    
    print("\nUnknown SIA Event:")
    print("  1. Check event override: not found ❌")
    print("  2. Check category override: sia_interactions = 0.13 ✅")
    print("  3. Uses 13% burn rate")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN SIA BOOST BURN OVERRIDE VERIFICATION")
    print("=" * 60)
    print("🎯 Testing SIA boost event override with 13% burn rate")
    
    success1 = test_sia_boost_burn_override()
    success2 = test_sia_vs_track_boost_comparison()
    
    show_burn_override_hierarchy()
    
    overall_success = success1 and success2
    
    if overall_success:
        print(f"\n🎉 SIA BOOST BURN OVERRIDE: ✅ WORKING CORRECTLY!")
        print("🚀 SIA boost now uses proper 13% burn rate with event override")
    else:
        print(f"\n⚠️  SIA BOOST BURN OVERRIDE: ❌ SOME ISSUES")
        print("🔧 Review implementation")
    
    sys.exit(0 if overall_success else 1)
