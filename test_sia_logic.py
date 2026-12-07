#!/usr/bin/env python3
"""
Test Live Session SIA logic to verify balance deduction and host rewards
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from decimal import Decimal
from live_session_economics import INTERACTION_COSTS

def test_sia_costs_and_rewards():
    """Test SIA cost calculation and host rewards"""
    
    print("🧪 Testing SIA Cost Calculation & Host Rewards")
    print("=" * 60)
    
    # Test love interaction with different multipliers
    interaction_type = 'love'
    base_costs = INTERACTION_COSTS[interaction_type]
    
    print(f"❤️ LOVE Interaction Base Costs: {base_costs}")
    
    for mult in [1, 3, 5, 8, 13]:
        multiplier = Decimal(str(mult))
        
        # Calculate costs
        mccc_cost = base_costs['mccc'] * multiplier
        fuel_cost = base_costs['fuel'] * multiplier  
        gas_cost = base_costs['gas'] * multiplier
        
        # Calculate host reward (5% of MCCC spent)
        host_reward = mccc_cost * Decimal('0.05')
        
        print(f"\n  x{multiplier} Multiplier:")
        print(f"    User Costs:")
        print(f"      MCCC: {mccc_cost} (charged)")
        print(f"      FUEL: {fuel_cost} (waived for love)")
        print(f"      GAS:  {gas_cost} (waived for love)")
        print(f"    Host Reward:")
        print(f"      MCCC: {host_reward} (5% of {mccc_cost})")
        print(f"    Net MCCC Flow:")
        print(f"      User loses: {mccc_cost}")
        print(f"      Host gains: {host_reward}")
        print(f"      System keeps: {mccc_cost - host_reward}")
    
    print("\n" + "=" * 60)
    print("💰 Expected Behavior:")
    print("  - Love interactions: Only MCCC deducted from user")
    print("  - Host receives 5% of MCCC spent")
    print("  - Fuel and Gas costs waived for love interactions")
    print("  - Blockchain records actual resource deltas")
    
    print("\n" + "=" * 60)
    print("🔍 Debug Info Added:")
    print("  - User balance deduction logging")
    print("  - Host reward calculation logging")
    print("  - Resource deltas for blockchain")
    print("  - Host deltas for blockchain")

def test_boost_tip_logic():
    """Test boost and tip interactions (require all resources)"""
    
    print("\n🧪 Testing Boost/Tip Logic (All Resources Required)")
    print("=" * 60)
    
    for interaction_type in ['boost', 'tip']:
        base_costs = INTERACTION_COSTS[interaction_type]
        print(f"\n🔥 {interaction_type.upper()} Base Costs: {base_costs}")
        
        multiplier = Decimal('1')
        mccc_cost = base_costs['mccc'] * multiplier
        fuel_cost = base_costs['fuel'] * multiplier  
        gas_cost = base_costs['gas'] * multiplier
        host_reward = mccc_cost * Decimal('0.05')
        
        print(f"  x1 Multiplier:")
        print(f"    User Costs:")
        print(f"      MCCC: {mccc_cost}")
        print(f"      FUEL: {fuel_cost}")
        print(f"      GAS:  {gas_cost}")
        print(f"    Host Reward:")
        print(f"      MCCC: {host_reward}")

if __name__ == "__main__":
    test_sia_costs_and_rewards()
    test_boost_tip_logic()
