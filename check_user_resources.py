#!/usr/bin/env python3
"""
Check user resource requirements for interactions
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from decimal import Decimal
from live_session_economics import INTERACTION_COSTS

def check_interaction_requirements():
    """Show what resources are needed for each interaction"""
    
    print("🔍 Interaction Resource Requirements")
    print("=" * 60)
    
    for interaction_type, costs in INTERACTION_COSTS.items():
        print(f"\n{interaction_type.upper()} Interaction:")
        print(f"  MCCC: {costs['mccc']}")
        print(f"  FUEL: {costs['fuel']}")  
        print(f"  GAS:  {costs['gas']}")
        
        print(f"\n  With multipliers:")
        for mult in [1, 3, 5, 8, 13]:
            multiplier = Decimal(str(mult))
            mccc_total = costs['mccc'] * multiplier
            fuel_total = costs['fuel'] * multiplier
            gas_total = costs['gas'] * multiplier
            
            print(f"    x{mult}: MCCC={mccc_total}, FUEL={fuel_total}, GAS={gas_total}")
    
    print("\n" + "=" * 60)
    print("💡 SOLUTION: Users need ALL THREE resources to interact")
    print("   - Top up all resources (MCCC, Fuel, Gas)")
    print("   - Or modify system to only require MCCC for love interactions")

if __name__ == "__main__":
    check_interaction_requirements()
