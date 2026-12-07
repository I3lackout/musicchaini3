#!/usr/bin/env python3
"""
Test script to verify SIA multipliers and custom amounts work correctly
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from decimal import Decimal
from live_session_economics import INTERACTION_COSTS, INTERACTION_MULTIPLIERS

def test_multipliers():
    """Test the multiplier calculations"""
    print("🧪 Testing SIA Multipliers and Custom Amounts")
    print("=" * 50)
    
    # Test base costs
    print("\n📊 Base Interaction Costs:")
    for interaction, costs in INTERACTION_COSTS.items():
        print(f"  {interaction.title()}:")
        for resource, cost in costs.items():
            print(f"    {resource.upper()}: {cost}")
    
    # Test multipliers
    print(f"\n🔢 Available Multipliers: {INTERACTION_MULTIPLIERS}")
    
    # Test calculations for each interaction type
    print("\n💰 Test Calculations (using MCCC as example):")
    base_mccc_tip = INTERACTION_COSTS['tip']['mccc']
    
    print(f"\nBase Tip MCCC cost: {base_mccc_tip}")
    
    for multiplier in INTERACTION_MULTIPLIERS:
        total = base_mccc_tip * Decimal(str(multiplier))
        print(f"  Tip x{multiplier}: {total} MCCC")
    
    # Test custom amount
    custom_amount = Decimal('0.025')
    print(f"\nCustom amount example: {custom_amount} MCCC")
    
    # Test resource distribution
    print("\n🔄 Resource Distribution Test (Tip x5 with MCCC):")
    multiplier = 5
    raw_amount = base_mccc_tip * Decimal(str(multiplier))
    
    # MCCC payment: 81% MCCC, 13% fuel, 6% gas
    mccc_amount = raw_amount * Decimal('0.81')
    fuel_amount = raw_amount * Decimal('0.13') 
    gas_amount = raw_amount * Decimal('0.06')
    
    print(f"  Total spent: {raw_amount} MCCC")
    print(f"  User receives: {mccc_amount} MCCC, {fuel_amount} FUEL, {gas_amount} GAS")
    print(f"  Host receives: {raw_amount * Decimal('0.05')} MCCC")
    
    # Test FUEL payment
    print("\n🔄 Resource Distribution Test (Love x3 with FUEL):")
    base_fuel_love = INTERACTION_COSTS['love']['fuel']
    multiplier = 3
    raw_amount = base_fuel_love * Decimal(str(multiplier))
    
    # FUEL payment: 94% fuel, 6% gas
    fuel_amount = raw_amount * Decimal('0.94')
    gas_amount = raw_amount * Decimal('0.06')
    
    print(f"  Total spent: {raw_amount} FUEL")
    print(f"  User receives: {fuel_amount} FUEL, {gas_amount} GAS")
    print(f"  Host receives: {raw_amount * Decimal('0.10')} FUEL")
    
    # Test GAS payment
    print("\n🔄 Resource Distribution Test (Boost x8 with GAS):")
    base_gas_boost = INTERACTION_COSTS['boost']['gas']
    multiplier = 8
    raw_amount = base_gas_boost * Decimal(str(multiplier))
    
    # GAS payment: 87% gas, 13% fuel
    gas_amount = raw_amount * Decimal('0.87')
    fuel_amount = raw_amount * Decimal('0.13')
    
    print(f"  Total spent: {raw_amount} GAS")
    print(f"  User receives: {gas_amount} GAS, {fuel_amount} FUEL")
    print(f"  Host receives: {raw_amount * Decimal('0.15')} GAS")
    
    print("\n✅ Multiplier system test completed!")

def test_api_format():
    """Test API request/response format"""
    print("\n📡 API Request Examples:")
    print("=" * 30)
    
    print("\n1. Standard multiplier (Tip x5 with MCCC):")
    print("""
POST /api/live_session/123/interact
{
    "interaction_type": "tip",
    "resource_type": "MCCC", 
    "multiplier": 5,
    "message": "Great performance!"
}
""")
    
    print("\n2. Custom amount (Love with 0.025 MCCC):")
    print("""
POST /api/live_session/123/interact
{
    "interaction_type": "love",
    "resource_type": "MCCC",
    "custom_amount": 0.025,
    "message": "Amazing show!"
}
""")
    
    print("\n3. Get available multipliers:")
    print("""
GET /api/live_session/multipliers

Response:
{
    "success": true,
    "multipliers": [1, 3, 5, 8, 13],
    "interaction_costs": {
        "love": {"mccc": 0.001, "fuel": 0.003, "gas": 0.001},
        "boost": {"mccc": 0.005, "fuel": 0.015, "gas": 0.005},
        "tip": {"mccc": 0.01, "fuel": 0.03, "gas": 0.01}
    }
}
""")

if __name__ == "__main__":
    test_multipliers()
    test_api_format()
