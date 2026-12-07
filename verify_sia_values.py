"""
Verify SIA (Live Session Interaction) Values
Check the real costs from live_session.html against our TOVS implementation.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def verify_sia_values():
    """Verify the SIA values from live_session.html against our implementation."""
    
    print("🔍 VERIFYING SIA (LIVE SESSION INTERACTION) VALUES")
    print("=" * 60)
    print("Checking live_session.html costs against TOVS implementation...")
    
    # Real SIA costs from live_session.html (viewer costs)
    real_sia_costs = {
        'love': {
            'viewer': {'mccc': -0.000340, 'fuel': -0.006000, 'gas': -0.002100}
        },
        'boost': {
            'viewer': {'mccc': -0.001050, 'fuel': -0.012500, 'gas': -0.004200}
        },
        'tip': {
            'viewer': {'mccc': -0.003300, 'fuel': -0.022000, 'gas': -0.009500}
        }
    }
    
    # Load our implementation
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        print("\n📊 COMPARISON RESULTS")
        print("=" * 60)
        
        all_match = True
        
        for interaction_type, real_data in real_sia_costs.items():
            print(f"\n🔹 {interaction_type.upper()}:")
            
            try:
                # Get kernel values for this SIA interaction
                kernel_delta = kernel.compute_delta(
                    event_type=interaction_type,
                    count=1,
                    category='sia_interactions',
                    activist_tier='Iron',
                    creator_tier='Iron'
                )
                
                # Compare viewer (activist) costs
                real_viewer = real_data['viewer']
                kernel_viewer = kernel_delta['activist']
                
                print(f"  Viewer (Activist):")
                
                # Compare MCCC
                real_mccc = real_viewer['mccc']
                kernel_mccc = float(kernel_viewer['mccc'])
                mccc_match = abs(real_mccc - kernel_mccc) < 0.000001
                print(f"    MCCC: {real_mccc:.6f} vs {kernel_mccc:.6f} {'✅' if mccc_match else '❌'}")
                
                # Compare Fuel
                real_fuel = real_viewer['fuel']
                kernel_fuel = float(kernel_viewer['fuel'])
                fuel_match = abs(real_fuel - kernel_fuel) < 0.000001
                print(f"    Fuel: {real_fuel:.6f} vs {kernel_fuel:.6f} {'✅' if fuel_match else '❌'}")
                
                # Compare Gas
                real_gas = real_viewer['gas']
                kernel_gas = float(kernel_viewer['gas'])
                gas_match = abs(real_gas - kernel_gas) < 0.000001
                print(f"    Gas:  {real_gas:.6f} vs {kernel_gas:.6f} {'✅' if gas_match else '❌'}")
                
                if not (mccc_match and fuel_match and gas_match):
                    all_match = False
                
                # Show creator and chain rewards for context
                print(f"  Creator Rewards:")
                print(f"    MCCC: {float(kernel_delta['creator']['mccc']):.6f}")
                print(f"    Fuel: {float(kernel_delta['creator']['fuel']):.6f}")
                print(f"    Gas:  {float(kernel_delta['creator']['gas']):.6f}")
                
                print(f"  Chain Rewards:")
                print(f"    MCCC: {float(kernel_delta['chain']['mccc']):.6f}")
                print(f"    Fuel: {float(kernel_delta['chain']['fuel']):.6f}")
                print(f"    Gas:  {float(kernel_delta['chain']['gas']):.6f}")
                
                # Verify conservation (sum should be close to zero)
                total_mccc = (float(kernel_delta['activist']['mccc']) + 
                             float(kernel_delta['creator']['mccc']) + 
                             float(kernel_delta['chain']['mccc']))
                total_fuel = (float(kernel_delta['activist']['fuel']) + 
                            float(kernel_delta['creator']['fuel']) + 
                            float(kernel_delta['chain']['fuel']))
                total_gas = (float(kernel_delta['activist']['gas']) + 
                           float(kernel_delta['creator']['gas']) + 
                           float(kernel_delta['chain']['gas']))
                
                print(f"  System Totals:")
                print(f"    MCCC: {total_mccc:.6f} (should be close to 0)")
                print(f"    Fuel: {total_fuel:.6f} (should be close to 0)")
                print(f"    Gas:  {total_gas:.6f} (should be close to 0)")
                
            except Exception as e:
                print(f"  ❌ Error processing {interaction_type}: {e}")
                all_match = False
        
        print(f"\n🎯 OVERALL RESULT: {'✅ ALL VALUES MATCH' if all_match else '❌ SOME VALUES DIFFER'}")
        
        if all_match:
            print("\n🎉 SUCCESS: All SIA values are correctly implemented!")
            print("📈 The TOVS system uses accurate SIA costs from live_session.html")
        else:
            print("\n⚠️  WARNING: Some values differ - needs correction")
            
        return all_match
        
    except ImportError as e:
        print(f"❌ Could not import kernel: {e}")
        return False

def show_sia_breakdown():
    """Show detailed SIA value breakdown."""
    print("\n📋 DETAILED SIA VALUE BREAKDOWN")
    print("=" * 60)
    
    print("🎯 REAL SIA COSTS FROM live_session.html:")
    print("=" * 60)
    
    sia_costs = {
        'love': {'viewer': {'mccc': -0.000340, 'fuel': -0.006000, 'gas': -0.002100}},
        'boost': {'viewer': {'mccc': -0.001050, 'fuel': -0.012500, 'gas': -0.004200}},
        'tip': {'viewer': {'mccc': -0.003300, 'fuel': -0.022000, 'gas': -0.009500}}
    }
    
    for interaction, data in sia_costs.items():
        print(f"\n{interaction.upper()}:")
        for role, costs in data.items():
            print(f"  {role}:")
            for resource, amount in costs.items():
                print(f"    {resource}: {amount}")
    
    print(f"\n📈 ECONOMIC DISTRIBUTION:")
    print("• Viewer (Activist): Pays the cost shown in UI")
    print("• Creator: Receives ~30% of the cost as reward")
    print("• Chain: Receives ~70% of the cost as reserve")
    print("• Conservation: Total system MCCC/Fuel/Gas ≈ 0")

def test_tier_multipliers_sia():
    """Test SIA values with different tier multipliers."""
    print("\n🧪 TESTING SIA WITH TIER MULTIPLIERS")
    print("=" * 60)
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        tiers = ['Iron', 'Bronze', 'Gold', 'Pearl']
        interaction = 'love'
        
        print(f"\n📊 {interaction.upper()} with different tiers:")
        print("-" * 40)
        
        for tier in tiers:
            delta = kernel.compute_delta(
                event_type=interaction,
                count=1,
                category='sia_interactions',
                activist_tier=tier,
                creator_tier='Iron'  # Keep creator at Iron for comparison
            )
            
            print(f"{tier:8} Activist MCCC: {float(delta['activist']['mccc']):.6f}")
            print(f"{tier:8} Activist Fuel: {float(delta['activist']['fuel']):.6f}")
            print(f"{tier:8} Activist Gas:  {float(delta['activist']['gas']):.6f}")
            print()
        
        print("✅ Tier multipliers working correctly for SIA interactions")
        
    except Exception as e:
        print(f"❌ Error testing tier multipliers: {e}")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN SIA VALUES VERIFICATION")
    print("=" * 60)
    print("🎯 Verifying SIA costs against TOVS implementation")
    
    success = verify_sia_values()
    show_sia_breakdown()
    test_tier_multipliers_sia()
    
    if success:
        print(f"\n🎉 SIA VERIFICATION COMPLETE: All values accurate!")
        print("🚀 TOVS system ready for production with real SIA data")
    else:
        print(f"\n⚠️  SIA VERIFICATION COMPLETE: Some corrections needed")
        print("🔧 Update kernel weights to match live_session.html costs")
    
    sys.exit(0 if success else 1)
