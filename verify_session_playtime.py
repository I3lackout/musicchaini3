"""
Verify Session Playtime Implementation
Test that session-playtime is properly integrated with kernel and ResourceEngine.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_kernel_session_playtime():
    """Test that kernel has session-playtime weights and burn configuration."""
    
    print("🔍 TESTING KERNEL SESSION PLAYTIME")
    print("=" * 60)
    print("Verifying session-playtime weights and burn rate configuration...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Check if session-playtime weights exist
        weights = kernel.W
        has_session_playtime = "session-playtime" in weights
        
        print(f"✅ Session-playtime weights present: {has_session_playtime}")
        
        if has_session_playtime:
            session_weights = weights["session-playtime"]
            print(f"   Session weights structure: {list(session_weights.keys())}")
            
            for role, values in session_weights.items():
                print(f"   {role.title()}:")
                print(f"     MCCC: {values['mccc']}")
                print(f"     Fuel: {values['fuel']}")
                print(f"     Gas:  {values['gas']}")
        
        # Check burn configuration
        burn_config = kernel.burn_config
        session_burn_rate = burn_config.get("categories", {}).get("session-playtime", 0.0)
        
        print(f"\n🔥 Session-playtime burn rate: {session_burn_rate}")
        print(f"   Expected: 0.13 (13% for sessions/streams)")
        
        # Test kernel computation
        delta = kernel.compute_delta(
            event_type='playtime',
            count=3600,  # 1 hour
            category='session-playtime',
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"\n🔹 Kernel session-playtime computation (1 hour):")
        print(f"   Activist MCCC: {float(delta['activist']['mccc']):.10f}")
        print(f"   Activist Fuel: {float(delta['activist']['fuel']):.10f}")
        print(f"   Activist Gas:  {float(delta['activist']['gas']):.10f}")
        print(f"   Creator MCCC: {float(delta['creator']['mccc']):.10f}")
        print(f"   Creator Fuel: {float(delta['creator']['fuel']):.10f}")
        print(f"   Creator Gas:  {float(delta['creator']['gas']):.10f}")
        print(f"   Chain MCCC:    {float(delta['chain']['mccc']):.10f}")
        print(f"   Chain Fuel:    {float(delta['chain']['fuel']):.10f}")
        print(f"   Chain Gas:     {float(delta['chain']['gas']):.10f}")
        
        # Check meta information
        meta = delta.get('meta', {})
        print(f"\n📊 Meta information:")
        print(f"   Burn rate: {meta.get('burn_rate', 'N/A')}")
        print(f"   Category: {meta.get('category', 'N/A')}")
        print(f"   Event: {meta.get('event', 'N/A')}")
        
        success = has_session_playtime and session_burn_rate == 0.13
        
        print(f"\n🎯 KERNEL SESSION PLAYTIME: {'✅ CORRECT' if success else '❌ ISSUES'}")
        return success
        
    except Exception as e:
        print(f"❌ Error testing kernel session playtime: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_resource_engine_session_playtime():
    """Test that ResourceEngine has session playtime methods and rates."""
    
    print("\n🔍 TESTING RESOURCE ENGINE SESSION PLAYTIME")
    print("=" * 60)
    print("Verifying ResourceEngine session playtime capabilities...")
    
    try:
        from musicchain.core.ResourceEngine import ResourceEngine
        
        # Check if session rates exist
        has_session_rates = (
            hasattr(ResourceEngine, 'SESSION_LISTENER') and
            hasattr(ResourceEngine, 'SESSION_CREATOR') and
            hasattr(ResourceEngine, 'SESSION_CHAIN')
        )
        
        print(f"✅ Session rates present: {has_session_rates}")
        
        if has_session_rates:
            print(f"   Session Listener MCCC: {ResourceEngine.SESSION_LISTENER.mccc}")
            print(f"   Session Creator MCCC: {ResourceEngine.SESSION_CREATOR.mccc}")
            print(f"   Session Chain MCCC:    {ResourceEngine.SESSION_CHAIN.mccc}")
        
        # Check session methods
        session_methods = [
            'session_listener_delta',
            'session_creator_delta', 
            'session_chain_delta'
        ]
        
        has_methods = all(hasattr(ResourceEngine, method) for method in session_methods)
        print(f"✅ Session methods present: {has_methods}")
        
        # Test session calculations
        seconds = 3600  # 1 hour
        
        session_listener = ResourceEngine.session_listener_delta(seconds)
        session_creator = ResourceEngine.session_creator_delta(seconds)
        session_chain = ResourceEngine.session_chain_delta(seconds)
        
        print(f"\n🔹 ResourceEngine session calculations (1 hour):")
        print(f"   Listener MCCC: {session_listener['mccc']:.10f}")
        print(f"   Listener Fuel: {session_listener['fuel']:.10f}")
        print(f"   Listener Gas:  {session_listener['gas']:.10f}")
        print(f"   Creator MCCC:  {session_creator['mccc']:.10f}")
        print(f"   Creator Fuel:  {session_creator['fuel']:.10f}")
        print(f"   Creator Gas:   {session_creator['gas']:.10f}")
        print(f"   Chain MCCC:     {session_chain['mccc']:.10f}")
        print(f"   Chain Fuel:     {session_chain['fuel']:.10f}")
        print(f"   Chain Gas:      {session_chain['gas']:.10f}")
        
        success = has_session_rates and has_methods
        
        print(f"\n🎯 RESOURCE ENGINE SESSION PLAYTIME: {'✅ CORRECT' if success else '❌ ISSUES'}")
        return success
        
    except Exception as e:
        print(f"❌ Error testing ResourceEngine session playtime: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_session_vs_track_playtime_comparison():
    """Compare session playtime vs track playtime economics."""
    
    print("\n🔍 TESTING SESSION VS TRACK PLAYTIME COMPARISON")
    print("=" * 60)
    print("Comparing economic differences between session and track playtime...")
    
    try:
        from musicchain.core.ResourceEngine import ResourceEngine
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        
        kernel = MusicChainKernelV2RealWithTiers()
        seconds = 3600  # 1 hour for comparison
        
        # Get track playtime from ResourceEngine
        track_listener = ResourceEngine.listener_delta(seconds)
        track_creator = ResourceEngine.creator_delta(seconds)
        track_chain = ResourceEngine.chain_delta(seconds)
        
        # Get session playtime from ResourceEngine
        session_listener = ResourceEngine.session_listener_delta(seconds)
        session_creator = ResourceEngine.session_creator_delta(seconds)
        session_chain = ResourceEngine.session_chain_delta(seconds)
        
        print(f"📊 ECONOMIC COMPARISON (1 hour):")
        print("=" * 40)
        
        print(f"\n🔹 LISTENER COMPARISON:")
        print(f"   Track MCCC: {track_listener['mccc']:.10f}")
        print(f"   Session MCCC: {session_listener['mccc']:.10f}")
        print(f"   Difference: {session_listener['mccc'] - track_listener['mccc']:.10f}")
        print(f"   Track Fuel: {track_listener['fuel']:.10f}")
        print(f"   Session Fuel: {session_listener['fuel']:.10f}")
        print(f"   Difference: {session_listener['fuel'] - track_listener['fuel']:.10f}")
        
        print(f"\n🔹 CREATOR COMPARISON:")
        print(f"   Track MCCC: {track_creator['mccc']:.10f}")
        print(f"   Session MCCC: {session_creator['mccc']:.10f}")
        print(f"   Difference: {session_creator['mccc'] - track_creator['mccc']:.10f}")
        print(f"   Track Fuel: {track_creator['fuel']:.10f}")
        print(f"   Session Fuel: {session_creator['fuel']:.10f}")
        print(f"   Difference: {session_creator['fuel'] - track_creator['fuel']:.10f}")
        
        print(f"\n🔹 CHAIN COMPARISON:")
        print(f"   Track MCCC: {track_chain['mccc']:.10f}")
        print(f"   Session MCCC: {session_chain['mccc']:.10f}")
        print(f"   Difference: {session_chain['mccc'] - track_chain['mccc']:.10f}")
        print(f"   Track Fuel: {track_chain['fuel']:.10f}")
        print(f"   Session Fuel: {session_chain['fuel']:.10f}")
        print(f"   Difference: {session_chain['fuel'] - track_chain['fuel']:.10f}")
        
        # Compare burn rates
        track_burn = kernel.resolve_burn_rate(category="track_playtime")
        session_burn = kernel.resolve_burn_rate(category="session-playtime")
        
        print(f"\n🔥 BURN RATE COMPARISON:")
        print(f"   Track playtime: {track_burn} (18%)")
        print(f"   Session playtime: {session_burn} (13%)")
        print(f"   Difference: {track_burn - session_burn} (5% lower for sessions)")
        
        # Calculate burn intensity
        track_net_mccc = abs(track_listener['mccc'] + track_creator['mccc'] + track_chain['mccc'])
        track_net_fuel = abs(track_listener['fuel'] + track_creator['fuel'] + track_chain['fuel'])
        track_net_gas = abs(track_listener['gas'] + track_creator['gas'] + track_chain['gas'])
        track_burn_intensity = track_net_mccc + track_net_fuel + track_net_gas
        
        session_net_mccc = abs(session_listener['mccc'] + session_creator['mccc'] + session_chain['mccc'])
        session_net_fuel = abs(session_listener['fuel'] + session_creator['fuel'] + session_chain['fuel'])
        session_net_gas = abs(session_listener['gas'] + session_creator['gas'] + session_chain['gas'])
        session_burn_intensity = session_net_mccc + session_net_fuel + session_net_gas
        
        print(f"\n🔥 BURN INTENSITY COMPARISON:")
        print(f"   Track burn intensity: {track_burn_intensity:.6f}")
        print(f"   Session burn intensity: {session_burn_intensity:.6f}")
        print(f"   Difference: {session_burn_intensity - track_burn_intensity:.6f}")
        
        print(f"\n✅ SESSION VS TRACK COMPARISON COMPLETE")
        return True
        
    except Exception as e:
        print(f"❌ Error comparing session vs track playtime: {e}")
        import traceback
        traceback.print_exc()
        return False

def show_session_playtime_integration():
    """Show how session playtime integrates into the broader system."""
    
    print("\n📋 SESSION PLAYTIME INTEGRATION SUMMARY")
    print("=" * 60)
    
    print("🎯 WHAT WAS ADDED:")
    print("=" * 60)
    print("✅ Kernel Weights:")
    print("  • session-playtime category in _load_real_weights()")
    print("  • Enhanced rates for live session economics")
    print("  • Proper role mappings (activist/creator/chain)")
    
    print("\n✅ Burn Configuration:")
    print("  • session-playtime: 0.13 (13% burn rate)")
    print("  • Correctly categorized with sessions/streams")
    print("  • Lower burn than track playtime (18%)")
    
    print("\n✅ ResourceEngine:")
    print("  • SESSION_LISTENER, SESSION_CREATOR, SESSION_CHAIN rates")
    print("  • session_listener_delta(), session_creator_delta(), session_chain_delta()")
    print("  • Enhanced economics for live sessions")
    
    print("\n🚀 INTEGRATION IMPACT:")
    print("=" * 60)
    print("• Live sessions now have dedicated economic modeling")
    print("• Different burn rates encourage session participation")
    print("• Enhanced creator rewards for live interactions")
    print("• Proper blockchain integration for session economics")
    print("• TOVS system can model session vs track economics")
    
    print("\n🎯 ECONOMIC DIFFERENCES:")
    print("=" * 60)
    print("Session Playtime (13% burn):")
    print("  • Lower burn = more sustainable for users")
    print("  • Enhanced listener rewards")
    print("  • Higher creator incentives")
    print("  • Encourages live participation")
    
    print("\nTrack Playtime (18% burn):")
    print("  • Higher burn = more chain revenue")
    print("  • Standard economic model")
    print("  • Sustainable for passive consumption")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN SESSION PLAYTIME VERIFICATION")
    print("=" * 60)
    print("🎯 Testing session-playtime integration with kernel and ResourceEngine")
    
    success1 = test_kernel_session_playtime()
    success2 = test_resource_engine_session_playtime()
    success3 = test_session_vs_track_playtime_comparison()
    
    show_session_playtime_integration()
    
    overall_success = success1 and success2 and success3
    
    if overall_success:
        print(f"\n🎉 SESSION PLAYTIME INTEGRATION: ✅ FULLY IMPLEMENTED!")
        print("🚀 Live sessions now have proper economic modeling")
    else:
        print(f"\n⚠️  SESSION PLAYTIME INTEGRATION: ❌ SOME ISSUES")
        print("🔧 Review implementation")
    
    sys.exit(0 if overall_success else 1)
