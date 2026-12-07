#!/usr/bin/env python3
"""
Simple AIA Exchange Block Fix Script

Direct database access to fix AIA exchange blocks without importing the full app.
"""

import sqlite3
import json
from datetime import datetime

def fix_block_884():
    """Fix Block #884 (aia_exchange) - Add missing burned amounts for musicchain in positive values"""
    
    conn = sqlite3.connect('musicchain.db')
    cursor = conn.cursor()
    
    # Check if block exists
    cursor.execute("SELECT id, block_type, data FROM blocks WHERE id = 884")
    block = cursor.fetchone()
    
    if not block:
        print("Block #884 not found")
        conn.close()
        return False
    
    block_id, block_type, data = block
    
    if block_type != "aia_exchange":
        print(f"Block #884 is not aia_exchange type, found: {block_type}")
        conn.close()
        return False
    
    try:
        if not data:
            print("Block #884 has no data")
            conn.close()
            return False
            
        block_data = json.loads(data)
        rewards = block_data.get("rewards", {})
        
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
            
            block_data["rewards"] = rewards
            
            # Update the block
            cursor.execute("UPDATE blocks SET data = ? WHERE id = 884", (json.dumps(block_data),))
            conn.commit()
            
            print("Block #884 fixed: Added positive burned amounts for musicchain")
            print(f"  burned_mccc: {rewards['burned_mccc']:.12f}")
            print(f"  burned_fuel: {rewards['burned_fuel']:.12f}")
            print(f"  burned_gas: {rewards['burned_gas']:.12f}")
            
            conn.close()
            return True
            
    except Exception as e:
        print(f"Error processing Block #884: {e}")
        conn.close()
        return False

def fix_block_883():
    """Fix Block #883 (AIA_EXCHANGE_CREATOR) - Only gas should be negative for creator"""
    
    conn = sqlite3.connect('musicchain.db')
    cursor = conn.cursor()
    
    # Check if block exists
    cursor.execute("SELECT id, block_type, data FROM blocks WHERE id = 883")
    block = cursor.fetchone()
    
    if not block:
        print("Block #883 not found")
        conn.close()
        return False
    
    block_id, block_type, data = block
    
    if block_type != "AIA_EXCHANGE_CREATOR":
        print(f"Block #883 is not AIA_EXCHANGE_CREATOR type, found: {block_type}")
        conn.close()
        return False
    
    try:
        if not data:
            print("Block #883 has no data")
            conn.close()
            return False
            
        block_data = json.loads(data)
        
        # Fix: Creator should have positive fuel, negative gas
        if "fuel" in block_data and block_data["fuel"] < 0:
            # Flip fuel to positive for creator
            original_fuel = block_data["fuel"]
            block_data["fuel"] = abs(original_fuel)
            
            # Update timestamp
            block_data["timestamp"] = datetime.now().isoformat()
            
            # Update the block
            cursor.execute("UPDATE blocks SET data = ? WHERE id = 883", (json.dumps(block_data),))
            conn.commit()
            
            print("Block #883 fixed: Changed fuel from negative to positive for creator")
            print(f"  fuel: {original_fuel} -> {block_data['fuel']}")
            
            conn.close()
            return True
            
    except Exception as e:
        print(f"Error processing Block #883: {e}")
        conn.close()
        return False

def show_creator_rates():
    """Show expected creator rates"""
    print("Expected Creator Rates (per second):")
    print("  MCCC: +0.00000000361 (positive)")
    print("  Fuel: +0.0000000045313 (positive)")
    print("  Gas:  -0.0000000131 (negative)")
    print()

def main():
    print("=== Simple AIA Exchange Block Fix ===\n")
    
    print("Issues to fix:")
    print("1. Block #884 (aia_exchange): Missing burned amounts for musicchain in positive values")
    print("2. Block #883 (AIA_EXCHANGE_CREATOR): Only gas should be negative for creator (fuel should be positive)")
    print()
    
    show_creator_rates()
    
    print("Attempting to fix blocks...\n")
    
    fixed_884 = fix_block_884()
    print()
    fixed_883 = fix_block_883()
    
    print(f"\nResults:")
    print(f"Block #884 fixed: {'Yes' if fixed_884 else 'No (not found or already correct)'}")
    print(f"Block #883 fixed: {'Yes' if fixed_883 else 'No (not found or already correct)'}")

if __name__ == "__main__":
    main()
