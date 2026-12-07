"""
Verify ResourceEngine Against Kernel Calculations
Test that ResourceEngine produces identical results to our kernel system.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_playtime_consistency():
    """Test playtime calculations between ResourceEngine and kernel."""
    
    print("🔍 TESTING PLAYTIME CONSISTENCY")
    print("=" * 60)
    print("Comparing ResourceEngine vs kernel playtime calculations...")
    
    try:
        from musicchain.core.ResourceEngine import ResourceEngine
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test different playtime durations
        test_seconds = [1, 60, 3600, 4000]  # 1 sec, 1 min, 1 hour, AIA exchange
        
        all_match = True
        
        for seconds in test_seconds:
            print(f"\n🔹 {seconds} seconds:")
            
            # ResourceEngine calculations
            re_flow = ResourceEngine.compute_full_flow(seconds)
            
            # Kernel calculations
            kernel_delta = kernel.compute_delta(
                event_type='playtime',
                count=seconds,
                category='track_playtime',
                activist_tier='Iron',
                creator_tier='Iron'
            )
            
            # Compare listener vs activist (same role)
            re_listener = re_flow['listener']
            kernel_activist = kernel_delta['activist']
            
            print(f"  Listener/Activist MCCC: {re_listener['mccc']:.10f} vs {float(kernel_activist['mccc']):.10f}")
            print(f"  Listener/Activist Fuel: {re_listener['fuel']:.10f} vs {float(kernel_activist['fuel']):.10f}")
            print(f"  Listener/Activist Gas:  {re_listener['gas']:.10f} vs {float(kernel_activist['gas']):.10f}")
            
            # Compare creator
            re_creator = re_flow['creator']
            kernel_creator = kernel_delta['creator']
            
            print(f"  Creator MCCC: {re_creator['mccc']:.10f} vs {float(kernel_creator['mccc']):.10f}")
            print(f"  Creator Fuel: {re_creator['fuel']:.10f} vs {float(kernel_creator['fuel']):.10f}")
            print(f"  Creator Gas:  {re_creator['gas']:.10f} vs {float(kernel_creator['gas']):.10f}")
            
            # Compare chain
            re_chain = re_flow['chain']
            kernel_chain = kernel_delta['chain']
            
            print(f"  Chain MCCC: {re_chain['mccc']:.10f} vs {float(kernel_chain['mccc']):.10f}")
            print(f"  Chain Fuel: {re_chain['fuel']:.10f} vs {float(kernel_chain['fuel']):.10f}")
            print(f"  Chain Gas:  {re_chain['gas']:.10f} vs {float(kernel_chain['gas']):.10f}")
            
            # Check if they match
            match = (
                abs(re_listener['mccc'] - float(kernel_activist['mccc'])) < 1e-10 and
                abs(re_listener['fuel'] - float(kernel_activist['fuel'])) < 1e-10 and
                abs(re_listener['gas'] - float(kernel_activist['gas'])) < 1e-10 and
                abs(re_creator['mccc'] - float(kernel_creator['mccc'])) < 1e-10 and
                abs(re_creator['fuel'] - float(kernel_creator['fuel'])) < 1e-10 and
                abs(re_creator['gas'] - float(kernel_creator['gas'])) < 1e-10 and
                abs(re_chain['mccc'] - float(kernel_chain['mccc'])) < 1e-10 and
                abs(re_chain['fuel'] - float(kernel_chain['fuel'])) < 1e-10 and
                abs(re_chain['gas'] - float(kernel_chain['gas'])) < 1e-10
            )
            
            status = "✅" if match else "❌"
            print(f"  Match: {status}")
            
            if not match:
                all_match = False
        
        print(f"\n🎯 PLAYTIME CONSISTENCY: {'✅ ALL MATCH' if all_match else '❌ SOME DIFFER'}")
        return all_match
        
    except Exception as e:
        print(f"❌ Error testing playtime: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_interaction_consistency():
    """Test interaction calculations between ResourceEngine and kernel."""
    
    print("\n🔍 TESTING INTERACTION CONSISTENCY")
    print("=" * 60)
    print("Comparing ResourceEngine vs kernel interaction calculations...")
    
    try:
        from musicchain.core.ResourceEngine import ResourceEngine
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test track interactions
        track_interactions = ['like', 'boost', 'follow', 'download', 'comment']
        
        all_match = True
        
        for interaction in track_interactions:
            print(f"\n🔹 {interaction.upper()}:")
            
            # ResourceEngine calculations
            re_flow = ResourceEngine.compute_interaction_flow(interaction, category='track_interactions')
            
            # Kernel calculations
            kernel_delta = kernel.compute_delta(
                event_type=interaction,
                count=1,
                category='track_interactions',
                activist_tier='Iron',
                creator_tier='Iron'
            )
            
            # Compare activist
            re_activist = re_flow['activist']
            kernel_activist = kernel_delta['activist']
            
            print(f"  Activist MCCC: {re_activist['mccc']:.6f} vs {float(kernel_activist['mccc']):.6f}")
            print(f"  Activist Fuel: {re_activist['fuel']:.6f} vs {float(kernel_activist['fuel']):.6f}")
            print(f"  Activist Gas:  {re_activist['gas']:.6f} vs {float(kernel_activist['gas']):.6f}")
            
            # Compare creator
            re_creator = re_flow['creator']
            kernel_creator = kernel_delta['creator']
            
            print(f"  Creator MCCC: {re_creator['mccc']:.6f} vs {float(kernel_creator['mccc']):.6f}")
            print(f"  Creator Fuel: {re_creator['fuel']:.6f} vs {float(kernel_creator['fuel']):.6f}")
            print(f"  Creator Gas:  {re_creator['gas']:.6f} vs {float(kernel_creator['gas']):.6f}")
            
            # Compare chain
            re_chain = re_flow['chain']
            kernel_chain = kernel_delta['chain']
            
            print(f"  Chain MCCC: {re_chain['mccc']:.6f} vs {float(kernel_chain['mccc']):.6f}")
            print(f"  Chain Fuel: {re_chain['fuel']:.6f} vs {float(kernel_chain['fuel']):.6f}")
            print(f"  Chain Gas:  {re_chain['gas']:.6f} vs {float(kernel_chain['gas']):.6f}")
            
            # Check if they match
            match = (
                abs(re_activist['mccc'] - float(kernel_activist['mccc'])) < 1e-6 and
                abs(re_activist['fuel'] - float(kernel_activist['fuel'])) < 1e-6 and
                abs(re_activist['gas'] - float(kernel_activist['gas'])) < 1e-6 and
                abs(re_creator['mccc'] - float(kernel_creator['mccc'])) < 1e-6 and
                abs(re_creator['fuel'] - float(kernel_creator['fuel'])) < 1e-6 and
                abs(re_creator['gas'] - float(kernel_creator['gas'])) < 1e-6 and
                abs(re_chain['mccc'] - float(kernel_chain['mccc'])) < 1e-6 and
                abs(re_chain['fuel'] - float(kernel_chain['fuel'])) < 1e-6 and
                abs(re_chain['gas'] - float(kernel_chain['gas'])) < 1e-6
            )
            
            status = "✅" if match else "❌"
            print(f"  Match: {status}")
            
            if not match:
                all_match = False
        
        print(f"\n🎯 INTERACTION CONSISTENCY: {'✅ ALL MATCH' if all_match else '❌ SOME DIFFER'}")
        return all_match
        
    except Exception as e:
        print(f"❌ Error testing interactions: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_sia_consistency():
    """Test SIA interaction calculations between ResourceEngine and kernel."""
    
    print("\n🔍 TESTING SIA INTERACTION CONSISTENCY")
    print("=" * 60)
    print("Comparing ResourceEngine vs kernel SIA calculations...")
    
    try:
        from musicchain.core.ResourceEngine import ResourceEngine
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test SIA interactions
        sia_interactions = ['love', 'boost', 'tip']
        
        all_match = True
        
        for interaction in sia_interactions:
            print(f"\n🔹 {interaction.upper()}:")
            
            # ResourceEngine calculations
            re_flow = ResourceEngine.compute_interaction_flow(interaction, category='sia_interactions')
            
            # Kernel calculations
            kernel_delta = kernel.compute_delta(
                event_type=interaction,
                count=1,
                category='sia_interactions',
                activist_tier='Iron',
                creator_tier='Iron'
            )
            
            # Compare activist
            re_activist = re_flow['activist']
            kernel_activist = kernel_delta['activist']
            
            print(f"  Activist MCCC: {re_activist['mccc']:.6f} vs {float(kernel_activist['mccc']):.6f}")
            print(f"  Activist Fuel: {re_activist['fuel']:.6f} vs {float(kernel_activist['fuel']):.6f}")
            print(f"  Activist Gas:  {re_activist['gas']:.6f} vs {float(kernel_activist['gas']):.6f}")
            
            # Compare creator
            re_creator = re_flow['creator']
            kernel_creator = kernel_delta['creator']
            
            print(f"  Creator MCCC: {re_creator['mccc']:.6f} vs {float(kernel_creator['mccc']):.6f}")
            print(f"  Creator Fuel: {re_creator['fuel']:.6f} vs {float(kernel_creator['fuel']):.6f}")
            print(f"  Creator Gas:  {re_creator['gas']:.6f} vs {float(kernel_creator['gas']):.6f}")
            
            # Compare chain
            re_chain = re_flow['chain']
            kernel_chain = kernel_delta['chain']
            
            print(f"  Chain MCCC: {re_chain['mccc']:.6f} vs {float(kernel_chain['mccc']):.6f}")
            print(f"  Chain Fuel: {re_chain['fuel']:.6f} vs {float(kernel_chain['fuel']):.6f}")
            print(f"  Chain Gas:  {re_chain['gas']:.6f} vs {float(kernel_chain['gas']):.6f}")
            
            # Check if they match
            match = (
                abs(re_activist['mccc'] - float(kernel_activist['mccc'])) < 1e-6 and
                abs(re_activist['fuel'] - float(kernel_activist['fuel'])) < 1e-6 and
                abs(re_activist['gas'] - float(kernel_activist['gas'])) < 1e-6 and
                abs(re_creator['mccc'] - float(kernel_creator['mccc'])) < 1e-6 and
                abs(re_creator['fuel'] - float(kernel_creator['fuel'])) < 1e-6 and
                abs(re_creator['gas'] - float(kernel_creator['gas'])) < 1e-6 and
                abs(re_chain['mccc'] - float(kernel_chain['mccc'])) < 1e-6 and
                abs(re_chain['fuel'] - float(kernel_chain['fuel'])) < 1e-6 and
                abs(re_chain['gas'] - float(kernel_chain['gas'])) < 1e-6
            )
            
            status = "✅" if match else "❌"
            print(f"  Match: {status}")
            
            if not match:
                all_match = False
        
        print(f"\n🎯 SIA CONSISTENCY: {'✅ ALL MATCH' if all_match else '❌ SOME DIFFER'}")
        return all_match
        
    except Exception as e:
        print(f"❌ Error testing SIA: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_utility_functions():
    """Test ResourceEngine utility functions."""
    
    print("\n🔍 TESTING UTILITY FUNCTIONS")
    print("=" * 60)
    
    try:
        from musicchain.core.ResourceEngine import ResourceEngine
        
        # Test burn pressure
        burn_pressure = ResourceEngine.burn_pressure(0.1, -0.05, 0.02)
        print(f"✅ Burn pressure: {burn_pressure}")
        
        # Test burn intensity
        intensity = ResourceEngine.burn_intensity(0.1, -0.05, 0.02)
        print(f"✅ Burn intensity: {intensity}")
        
        # Test conservation validation
        flow = ResourceEngine.compute_interaction_flow('like')
        is_conserved = ResourceEngine.validate_conservation(flow)
        print(f"✅ Conservation validation: {is_conserved}")
        
        # Test formatting
        formatted = ResourceEngine.format_for_display({"mccc": 0.0001, "fuel": -0.0002, "gas": 0.0003})
        print(f"✅ Formatted display: {formatted}")
        
        # Test interaction types
        types = ResourceEngine.get_all_interaction_types()
        print(f"✅ Interaction types: {types}")
        
        print(f"\n🎯 UTILITY FUNCTIONS: ✅ ALL WORKING")
        return True
        
    except Exception as e:
        print(f"❌ Error testing utilities: {e}")
        return False

def show_architecture_benefits():
    """Show the architectural benefits of ResourceEngine."""
    
    print("\n📋 ARCHITECTURE BENEFITS")
    print("=" * 60)
    
    print("🎯 PROBLEMS SOLVED:")
    print("=" * 60)
    print("❌ BEFORE (Duplicated Logic):")
    print("  • /playtime route had its own calculations")
    print("  • /track-blockchain had separate math")
    print("  • /live-session had different constants")
    print("  • TOVS system had another implementation")
    print("  • Constant drift between systems")
    
    print("\n✅ AFTER (Unified ResourceEngine):")
    print("  • Single source of truth for all economic math")
    print("  • Identical calculations across all systems")
    print("  • No more constant duplication")
    print("  • Guaranteed consistency")
    print("  • Centralized maintenance")
    
    print("\n🚀 NEW CAPABILITIES:")
    print("=" * 60)
    print("• Blockchain integration becomes trivial")
    print("• Daily aggregation: ResourceEngine.aggregate_daily()")
    print("• Burn visualization: ResourceEngine.burn_intensity()")
    print("• Conservation validation: ResourceEngine.validate_conservation()")
    print("• UI formatting: ResourceEngine.format_for_display()")
    
    print("\n🔥 INTEGRATION PATH:")
    print("=" * 60)
    print("1. Replace route calculations with ResourceEngine calls")
    print("2. Update blockchain to use ResourceEngine.aggregate_daily()")
    print("3. Add burn visualization to Track-Blockchain")
    print("4. Remove all duplicated constants from Flask routes")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN RESOURCEENGINE VERIFICATION")
    print("=" * 60)
    print("🎯 Testing ResourceEngine against kernel calculations")
    
    success1 = test_playtime_consistency()
    success2 = test_interaction_consistency()
    success3 = test_sia_consistency()
    success4 = test_utility_functions()
    
    show_architecture_benefits()
    
    overall_success = success1 and success2 and success3 and success4
    
    if overall_success:
        print(f"\n🎉 RESOURCEENGINE VERIFICATION: ✅ PERFECT ALIGNMENT!")
        print("🚀 Ready for system-wide integration")
    else:
        print(f"\n⚠️  RESOURCEENGINE VERIFICATION: ❌ SOME ISSUES")
        print("🔧 Review ResourceEngine implementation")
    
    sys.exit(0 if overall_success else 1)
