    #!/usr/bin/env python3
"""
Fix AIA Exchange Blocks Script

This script fixes two issues with AIA exchange blocks:
1. Block #884 (aia_exchange): Missing burned amounts for musicchain in positive values
2. Block #883 (AIA_EXCHANGE_CREATOR): Only gas should be negative for creator (fuel should be positive)

The script can be used to fix existing blocks or ensure proper block creation.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db, _BlockModel
import json
from datetime import datetime

def fix_aia_exchange_block_884():
    """
    Fix Block #884 (aia_exchange) - Add missing burned amounts for musicchain in positive values
    """
    with app.app_context():
        block = _BlockModel.query.filter_by(id=884).first()
        if not block:
            print("Block #884 not found")
            return False
            
        if block.block_type != "aia_exchange":
            print(f"Block #884 is not aia_exchange type, found: {block.block_type}")
            return False
            
        try:
            data = json.loads(block.data or "{}")
            rewards = data.get("rewards", {})
            
            # Fix: Add positive burned amounts for musicchain
            if "burned_mccc" in rewards and rewards["burned_mccc"] == 0.0:
                # Calculate proper burn amounts (18% burn rate for viewers)
                base_rewards = rewards.get("base_rewards", {})
                mccc_burn = abs(float(base_rewards.get("mccc", 0))) * 0.18
                fuel_burn = abs(float(base_rewards.get("fuel", 0))) * 0.18  
                gas_burn = abs(float(base_rewards.get("gas", 0))) * 0.18
                
                rewards["burned_mccc"] = round(mccc_burn, 12)
                rewards["burned_fuel"] = round(fuel_burn, 12)
                rewards["burned_gas"] = round(gas_burn, 12)
                
                # Update formatted strings
                rewards["burn_formatted"] = {
                    "mccc": f"+{rewards['burned_mccc']:.12f}",
                    "fuel": f"+{rewards['burned_fuel']:.12f}", 
                    "gas": f"+{rewards['burned_gas']:.12f}"
                }
                
                data["rewards"] = rewards
                block.data = json.dumps(data)
                db.session.commit()
                
                print("Block #884 fixed: Added positive burned amounts for musicchain")
                return True
                
        except Exception as e:
            print(f"Error processing Block #884: {e}")
            return False

def fix_aia_exchange_creator_block_883():
    """
    Fix Block #883 (AIA_EXCHANGE_CREATOR) - Only gas should be negative for creator
    """
    with app.app_context():
        block = _BlockModel.query.filter_by(id=883).first()
        if not block:
            print("Block #883 not found")
            return False
            
        if block.block_type != "AIA_EXCHANGE_CREATOR":
            print(f"Block #883 is not AIA_EXCHANGE_CREATOR type, found: {block.block_type}")
            return False
            
        try:
            data = json.loads(block.data or "{}")
            
            # Fix: Creator should have positive fuel, negative gas
            if "fuel" in data and data["fuel"] < 0:
                # Flip fuel to positive for creator
                data["fuel"] = abs(data["fuel"])
                
                # Update timestamp and other fields if needed
                data["timestamp"] = datetime.now().isoformat()
                
                block.data = json.dumps(data)
                db.session.commit()
                
                print("Block #883 fixed: Changed fuel from negative to positive for creator")
                return True
                
        except Exception as e:
            print(f"Error processing Block #883: {e}")
            return False

def validate_creator_rates():
    """
    Validate that creator rates follow the correct pattern:
    - MCCC: positive
    - Fuel: positive  
    - Gas: negative
    """
    # Expected creator rates per second
    expected_rates = {
        "mccc": 0.00000000361,    # positive
        "fuel": 0.0000000045313,   # positive
        "gas": -0.0000000131       # negative
    }
    
    print("Expected creator rates per second:")
    for token, rate in expected_rates.items():
        sign = "+" if rate > 0 else "-"
        print(f"  {token}: {sign}{abs(rate)}")
    
    return expected_rates

def main():
    print("=== AIA Exchange Block Fix Script ===\n")
    
    print("Issue Summary:")
    print("1. Block #884 (aia_exchange): Missing burned amounts for musicchain in positive values")
    print("2. Block #883 (AIA_EXCHANGE_CREATOR): Only gas should be negative for creator (fuel should be positive)")
    print()
    
    # Show expected creator rates
    print("Expected Creator Rate Pattern:")
    validate_creator_rates()
    print()
    
    # Try to fix the blocks
    print("Attempting to fix blocks...")
    
    fixed_884 = fix_aia_exchange_block_884()
    fixed_883 = fix_aia_exchange_creator_block_883()
    
    print(f"\nResults:")
    print(f"Block #884 fixed: {'Yes' if fixed_884 else 'No (not found or already correct)'}")
    print(f"Block #883 fixed: {'Yes' if fixed_883 else 'No (not found or already correct)'}")
    
    if not fixed_884 and not fixed_883:
        print("\nNote: Blocks may not exist in current database or are already correctly formatted.")

if __name__ == "__main__":
    main()
