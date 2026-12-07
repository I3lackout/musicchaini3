#!/usr/bin/env python3
"""
Test the interaction multiplier fix
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from decimal import Decimal
from live_session_economics import INTERACTION_COSTS

def test_interaction_costs():
    """Test that interaction costs are calculated correctly"""
    
    print("🧪 Testing Interaction Cost Calculations")
    print("=" * 60)
    
    # Test love interaction with different multipliers
    love_costs = INTERACTION_COSTS['love']
    print(f"❤️ LOVE base costs: {love_costs}")
    
    multipliers = [1, 3, 5, 8, 13]
    
    for mult in multipliers:
        multiplier = Decimal(str(mult))
        
        mccc_cost = love_costs['mccc'] * multiplier
        fuel_cost = love_costs['fuel'] * multiplier  
        gas_cost = love_costs['gas'] * multiplier
        
        print(f"\n  Multiplier x{mult}:")
        print(f"    MCCC: {love_costs['mccc']} × {mult} = {mccc_cost}")
        print(f"    FUEL: {love_costs['fuel']} × {mult} = {fuel_cost}")
        print(f"    GAS:  {love_costs['gas']} × {mult} = {gas_cost}")
        print(f"    Total MCCC cost: {mccc_cost}")
    
    print("\n" + "=" * 60)
    print("Expected behavior:")
    print("- x1 multiplier should charge: 0.00034 MCCC")
    print("- x3 multiplier should charge: 0.00102 MCCC") 
    print("- x5 multiplier should charge: 0.0017 MCCC")
    print("- x8 multiplier should charge: 0.00272 MCCC")
    print("- x13 multiplier should charge: 0.00442 MCCC")

def test_custom_amount():
    """Test custom amount logic"""
    
    print("\n🧪 Testing Custom Amount Logic")
    print("=" * 60)
    
    # Test custom amount (should not use multiplier)
    custom_amount = Decimal('1.0')
    print(f"Custom amount: {custom_amount} MCCC")
    print("Expected: Should charge exactly 1.0 MCCC (no multiplier applied)")
    
    # Test None amount (should use base cost with multiplier)
    base_love = INTERACTION_COSTS['love']['mccc']
    multiplier = Decimal('1')
    calculated = base_love * multiplier
    print(f"\nNone amount with x1 multiplier:")
    print(f"Base love cost: {base_love}")
    print(f"Multiplier: {multiplier}")
    print(f"Calculated: {calculated}")

if __name__ == "__main__":
    test_interaction_costs()
    test_custom_amount()
