"""
Verify Real Economic Values from app.py
Check the actual constants against our TOVS implementation.
"""

import sys
import os
from decimal import Decimal

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def verify_real_values():
    """Verify the real economic values from app.py against our implementation."""
    
    print("🔍 VERIFYING REAL ECONOMIC VALUES")
    print("=" * 60)
    print("Checking app.py constants against TOVS implementation...")
    
    # Real values from app.py (user provided)
    real_values = {
        'playtime': {
            'listener': {'mccc': 0.0000003521316, 'fuel': -0.0000007, 'gas': 0.0000003},
            'creator': {'mccc': 0.00000000361, 'fuel': 0.0000000045313, 'gas': -0.0000000131},
            'chain': {'mccc': 0.00000000301, 'fuel': 0.0000000274, 'gas': 0.0000000381}
        },
        'like': {
            'listener': {'mccc': 0.00023, 'fuel': -0.00850, 'gas': -0.00380},
            'creator': {'mccc': 0.00016, 'fuel': 0.00620, 'gas': 0.00220},
            'chain': {'mccc': 0.0000466, 'fuel': 0.0012, 'gas': 0.0012}
        },
        'boost': {
            'listener': {'mccc': 0.00023, 'fuel': -0.00350, 'gas': -0.00380},
            'creator': {'mccc': 0.00016, 'fuel': 0.00120, 'gas': 0.00220},
            'chain': {'mccc': 0.000046, 'fuel': 0.0012, 'gas': 0.0012}
        },
        'follow': {
            'listener': {'mccc': -0.025, 'fuel': -0.00350, 'gas': 0.00120},
            'creator': {'mccc': 0.025, 'fuel': 0.00120, 'gas': -0.00280},
            'chain': {'mccc': 0.000466, 'fuel': 0.0012, 'gas': 0.0012}
        },
        'download': {
            'listener': {'mccc': -0.231, 'fuel': -0.00350, 'gas': 0.00120},
            'creator': {'mccc': 0.231, 'fuel': 0.00120, 'gas': -0.00280},
            'chain': {'mccc': 0.076, 'fuel': 0.0166, 'gas': 0.0166}
        },
        'comment': {
            'listener': {'mccc': 0.00023, 'fuel': -0.00100, 'gas': -0.00130},
            'creator': {'mccc': 0.00016, 'fuel': 0.00370, 'gas': -0.00030},
            'chain': {'mccc': 0.000466, 'fuel': 0.0012, 'gas': 0.0012}
        }
    }
    
    # Load our implementation values
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        print("\n📊 COMPARISON RESULTS")
        print("=" * 60)
        
        all_match = True
        
        for event_type, real_data in real_values.items():
            print(f"\n🔹 {event_type.upper()}:")
            
            # Map event types to our kernel categories
            if event_type == 'playtime':
                category = 'track_playtime'
                kernel_event = 'playtime'
            else:
                category = 'track_interactions'
                kernel_event = event_type
            
            try:
                # Get kernel values for this event
                kernel_delta = kernel.compute_delta(
                    event_type=kernel_event,
                    count=1,
                    category=category,
                    activist_tier='Iron',
                    creator_tier='Iron'
                )
                
                # Compare each role
                for role in ['listener', 'creator', 'chain']:
                    kernel_role = 'activist' if role == 'listener' else role
                    
                    print(f"  {role}:")
                    
                    # Compare MCCC
                    real_mccc = real_data[role]['mccc']
                    kernel_mccc = float(kernel_delta[kernel_role]['mccc'])
                    mccc_match = abs(real_mccc - kernel_mccc) < 0.000001
                    print(f"    MCCC: {real_mccc:.10f} vs {kernel_mccc:.10f} {'✅' if mccc_match else '❌'}")
                    
                    # Compare Fuel
                    real_fuel = real_data[role]['fuel']
                    kernel_fuel = float(kernel_delta[kernel_role]['fuel'])
                    fuel_match = abs(real_fuel - kernel_fuel) < 0.000001
                    print(f"    Fuel: {real_fuel:.10f} vs {kernel_fuel:.10f} {'✅' if fuel_match else '❌'}")
                    
                    # Compare Gas
                    real_gas = real_data[role]['gas']
                    kernel_gas = float(kernel_delta[kernel_role]['gas'])
                    gas_match = abs(real_gas - kernel_gas) < 0.000001
                    print(f"    Gas:  {real_gas:.10f} vs {kernel_gas:.10f} {'✅' if gas_match else '❌'}")
                    
                    if not (mccc_match and fuel_match and gas_match):
                        all_match = False
                        
            except Exception as e:
                print(f"  ❌ Error processing {event_type}: {e}")
                all_match = False
        
        print(f"\n🎯 OVERALL RESULT: {'✅ ALL VALUES MATCH' if all_match else '❌ SOME VALUES DIFFER'}")
        
        if all_match:
            print("\n🎉 SUCCESS: All real economic values are correctly implemented!")
            print("📈 The TOVS system uses accurate economic constants from app.py")
        else:
            print("\n⚠️  WARNING: Some values differ - needs correction")
            
        return all_match
        
    except ImportError as e:
        print(f"❌ Could not import kernel: {e}")
        return False

def show_value_differences():
    """Show detailed differences if any exist."""
    print("\n📋 DETAILED VALUE BREAKDOWN")
    print("=" * 60)
    
    # Real values from app.py
    real_constants = {
        'MCCC_PER_SEC': {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301},
        'FUEL_PER_SEC': {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274},
        'GAS_PER_SEC': {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381},
        'MCCC_PER_Like': {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466},
        'FUEL_PER_Like': {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012},
        'GAS_PER_Like': {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012},
        'MCCC_PER_Boost': {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000046},
        'FUEL_PER_Boost': {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012},
        'GAS_PER_Boost': {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012},
        'MCCC_PER_TrackFollow': {'listener': -0.025, 'creator': 0.025, 'chain': 0.000466},
        'FUEL_PER_TrackFollow': {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012},
        'GAS_PER_TrackFollow': {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0012},
        'MCCC_PER_Download': {'listener': -0.231, 'creator': 0.231, 'chain': 0.076},
        'FUEL_PER_Download': {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0166},
        'GAS_PER_Download': {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0166},
        'MCCC_PER_Comment': {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000466},
        'FUEL_PER_Comment': {'listener': -0.00100, 'creator': 0.00370, 'chain': 0.0012},
        'GAS_PER_Comment': {'listener': -0.00130, 'creator': -0.00030, 'chain': 0.0012}
    }
    
    print("📊 REAL ECONOMIC CONSTANTS FROM app.py:")
    print("=" * 60)
    
    for const_name, values in real_constants.items():
        print(f"\n{const_name}:")
        for role, amount in values.items():
            print(f"  {role}: {amount}")
    
    print(f"\n📈 SUMMARY:")
    print(f"• Track interactions: like, boost, follow, download, comment")
    print(f"• Playtime rewards: per-second rates")
    print(f"• Role mapping: listener → activist, creator → creator, chain → chain")
    print(f"• Economic resources: MCCC, Fuel, Gas")
    print(f"• Total constants: {len(real_constants)}")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN REAL VALUES VERIFICATION")
    print("=" * 60)
    print("🎯 Verifying economic constants against TOVS implementation")
    
    success = verify_real_values()
    show_value_differences()
    
    if success:
        print(f"\n🎉 VERIFICATION COMPLETE: All values accurate!")
        print("🚀 TOVS system ready for production with real economic data")
    else:
        print(f"\n⚠️  VERIFICATION COMPLETE: Some corrections needed")
        print("🔧 Update kernel weights to match real app.py constants")
    
    sys.exit(0 if success else 1)
