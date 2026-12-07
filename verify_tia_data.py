"""
Verify TIA Data Against Kernel Calculations
Compare real transaction data with kernel calculations for Iron tier.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def analyze_tia_data():
    """Analyze the provided TIA data against kernel calculations."""
    
    print("🔍 ANALYZING TIA DATA AGAINST KERNEL CALCULATIONS")
    print("=" * 60)
    print("Comparing real transaction data with kernel calculations...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Real TIA data from user
        tia_data = [
            {
                "interaction": "follow",
                "activist_tiered": {"mccc": -0.025, "fuel": -0.0035, "gas": 0.0012},
                "activist_iron": {"mccc": -0.025, "fuel": -0.0035, "gas": 0.0012},
                "creator_tiered": {"mccc": 0.025, "fuel": 0.0012, "gas": -0.0028},
                "creator_iron": {"mccc": 0.025, "fuel": 0.0012, "gas": -0.0028}
            },
            {
                "interaction": "download",
                "activist_tiered": {"mccc": -0.231, "fuel": -0.0035, "gas": 0.0012},
                "activist_iron": {"mccc": -0.231, "fuel": -0.0035, "gas": 0.0012},
                "creator_tiered": {"mccc": 0.231, "fuel": 0.0012, "gas": -0.0028},
                "creator_iron": {"mccc": 0.231, "fuel": 0.0012, "gas": -0.0028}
            },
            {
                "interaction": "comment",
                "activist_tiered": {"mccc": 0.00023, "fuel": -0.001, "gas": -0.0013},
                "activist_iron": {"mccc": 0.00023, "fuel": -0.001, "gas": -0.0013},
                "creator_tiered": {"mccc": 0.00016, "fuel": 0.0037, "gas": -0.0003},
                "creator_iron": {"mccc": 0.00016, "fuel": 0.0037, "gas": -0.0003}
            },
            {
                "interaction": "boost",
                "activist_tiered": {"mccc": 0.00023, "fuel": -0.0035, "gas": -0.0038},
                "activist_iron": {"mccc": 0.00023, "fuel": -0.0035, "gas": -0.0038},
                "creator_tiered": {"mccc": 0.00016, "fuel": 0.0012, "gas": 0.0022},
                "creator_iron": {"mccc": 0.00016, "fuel": 0.0012, "gas": 0.0022}
            }
        ]
        
        print("\n📊 TIA DATA ANALYSIS")
        print("=" * 60)
        
        all_correct = True
        
        for data in tia_data:
            interaction = data["interaction"]
            print(f"\n🔹 {interaction.upper()}:")
            
            # Get kernel calculations for Iron tier
            kernel_delta = kernel.compute_delta(
                event_type=interaction,
                count=1,
                category='track_interactions',
                activist_tier='Iron',
                creator_tier='Iron'
            )
            
            print(f"  Activist Comparison:")
            for token in ['mccc', 'fuel', 'gas']:
                real_value = data["activist_iron"][token]
                kernel_value = float(kernel_delta['activist'][token])
                match = abs(real_value - kernel_value) < 0.000001
                status = "✅" if match else "❌"
                print(f"    {token.upper()}: Real {real_value:.6f} vs Kernel {kernel_value:.6f} {status}")
                
                if not match:
                    all_correct = False
            
            print(f"  Creator Comparison:")
            for token in ['mccc', 'fuel', 'gas']:
                real_value = data["creator_iron"][token]
                kernel_value = float(kernel_delta['creator'][token])
                match = abs(real_value - kernel_value) < 0.000001
                status = "✅" if match else "❌"
                print(f"    {token.upper()}: Real {real_value:.6f} vs Kernel {kernel_value:.6f} {status}")
                
                if not match:
                    all_correct = False
        
        print(f"\n🎯 KERNEL ACCURACY: {'✅ ALL CORRECT' if all_correct else '❌ SOME INCORRECT'}")
        
        return all_correct
        
    except ImportError as e:
        print(f"❌ Could not import kernel: {e}")
        return False
    except Exception as e:
        print(f"❌ Error during analysis: {e}")
        import traceback
        traceback.print_exc()
        return False

def check_tier_deltas():
    """Check why tier deltas are showing 0 in the TIA data."""
    print("\n🔍 INVESTIGATING TIER DELTAS")
    print("=" * 60)
    print("Checking why Δ shows 0.0000000000 for all transactions...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test with different tiers to see deltas
        tiers = ['Iron', 'Bronze', 'Gold', 'Pearl']
        interaction = 'follow'
        
        print(f"\n📊 {interaction.upper()} WITH DIFFERENT TIERS:")
        print("-" * 50)
        
        iron_delta = None
        
        for tier in tiers:
            delta = kernel.compute_delta(
                event_type=interaction,
                count=1,
                category='track_interactions',
                activist_tier=tier,
                creator_tier=tier
            )
            
            if tier == 'Iron':
                iron_delta = delta
            
            print(f"{tier:8} Activist MCCC: {float(delta['activist']['mccc']):.6f}")
            print(f"{tier:8} Creator MCCC: {float(delta['creator']['mccc']):.6f}")
            
            if iron_delta:
                # Calculate delta from Iron
                activist_delta = float(delta['activist']['mccc']) - float(iron_delta['activist']['mccc'])
                creator_delta = float(delta['creator']['mccc']) - float(iron_delta['creator']['mccc'])
                print(f"{tier:8} Δ Activist: {activist_delta:.6f}")
                print(f"{tier:8} Δ Creator: {creator_delta:.6f}")
            print()
        
        print("🔍 DELTA ANALYSIS:")
        print("• Iron tier should show Δ = 0.0000000000 (baseline)")
        print("• Higher tiers should show positive Δ values")
        print("• If all Δ = 0.0000000000, tier system not working")
        
    except Exception as e:
        print(f"❌ Error checking tier deltas: {e}")

def check_like_interaction():
    """Check like interaction specifically since user mentioned 'without like'."""
    print("\n🔍 CHECKING LIKE INTERACTION")
    print("=" * 60)
    print("Testing like interaction to compare with other interactions...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test like interaction
        like_delta = kernel.compute_delta(
            event_type='like',
            count=1,
            category='track_interactions',
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print("📊 LIKE INTERACTION (Iron Tier):")
        print("-" * 30)
        print("  Activist:")
        for token in ['mccc', 'fuel', 'gas']:
            value = float(like_delta['activist'][token])
            print(f"    {token.upper()}: {value:.6f}")
        
        print("  Creator:")
        for token in ['mccc', 'fuel', 'gas']:
            value = float(like_delta['creator'][token])
            print(f"    {token.upper()}: {value:.6f}")
        
        print("  Chain:")
        for token in ['mccc', 'fuel', 'gas']:
            value = float(like_delta['chain'][token])
            print(f"    {token.upper()}: {value:.6f}")
        
        # Compare with other interactions
        interactions = ['follow', 'download', 'comment', 'boost']
        
        print(f"\n📊 COMPARING ACTIVIST MCCC VALUES:")
        print("-" * 40)
        print(f"{'Interaction':12} {'MCCC Value':>12}")
        print("-" * 40)
        
        for interaction in interactions:
            delta = kernel.compute_delta(
                event_type=interaction,
                count=1,
                category='track_interactions',
                activist_tier='Iron',
                creator_tier='Iron'
            )
            value = float(delta['activist']['mccc'])
            print(f"{interaction:12} {value:12.6f}")
        
    except Exception as e:
        print(f"❌ Error checking like interaction: {e}")

def investigate_zero_deltas():
    """Investigate why deltas are zero in the real data."""
    print("\n🔍 INVESTIGATING ZERO DELTAS")
    print("=" * 60)
    print("Analyzing why real TIA data shows Δ = 0.0000000000...")
    
    print("\n📋 POSSIBLE REASONS FOR ZERO DELTAS:")
    print("=" * 60)
    print("1. User is actually Iron tier (no tier bonus applied)")
    print("2. Tier system not properly implemented in production")
    print("3. Delta calculation logic has issues")
    print("4. Data display shows Iron values for both columns")
    print("5. Tier multipliers are 1.0 for all tiers (no difference)")
    
    print("\n🎯 RECOMMENDATIONS:")
    print("=" * 60)
    print("• Check user's actual tier in database")
    print("• Verify tier multiplier values in production")
    print("• Test with known non-Iron tier user")
    print("• Review delta calculation logic in app.py")
    print("• Check if tier normalization is working")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN TIA DATA VERIFICATION")
    print("=" * 60)
    print("🎯 Analyzing real transaction data against kernel calculations")
    
    success = analyze_tia_data()
    check_tier_deltas()
    check_like_interaction()
    investigate_zero_deltas()
    
    if success:
        print(f"\n🎉 TIA ANALYSIS COMPLETE: Kernel calculations match real data!")
        print("📊 Zero deltas suggest user is Iron tier or tier system issue")
    else:
        print(f"\n⚠️  TIA ANALYSIS COMPLETE: Kernel calculations differ from real data")
        print("🔧 Need to investigate discrepancies")
    
    sys.exit(0 if success else 1)
