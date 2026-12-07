#!/usr/bin/env python3
"""
Cash Claim Integration Patch for Server Deployment
This script contains the functions needed to add cash claim integration to the server
"""

def add_cash_claim_integration_to_server():
    """
    Add cash claim integration functions to the server app.py
    """
    
    integration_code = '''
# Cash Claim Integration Functions - Add these to app.py

def aggregate_cash_claim_data(start_time, end_time):
    """
    Aggregate cash claim data from blockchain blocks
    Returns totals for each claim type and resource
    """
    from sqlalchemy import text
    import json
    
    try:
        # Query for cash claim blocks in the time range
        query = text("""
            SELECT id, block_type, creator_id, timestamp, data
            FROM blocks 
            WHERE timestamp >= :start_time AND timestamp < :end_time
            AND block_type IN ('daily', 'generation', 'daily_and_generation')
            ORDER BY timestamp ASC
        """)
        
        blocks = db.session.execute(query, {
            'start_time': start_time,
            'end_time': end_time
        }).fetchall()
        
        # Initialize cash claim totals
        totals = {
            "claims_daily": 0,
            "claims_generation": 0,
            "claims_combined": 0,
            "claims_mccc_daily": 0.0,
            "claims_mccc_generation": 0.0,
            "claims_mccc_combined": 0.0,
            "claims_fuel_daily": 0.0,
            "claims_fuel_generation": 0.0,
            "claims_fuel_combined": 0.0,
            "claims_gas_daily": 0.0,
            "claims_gas_generation": 0.0,
            "claims_gas_combined": 0.0,
        }
        
        print(f"Processing {len(blocks)} cash claim blocks")
        
        for block in blocks:
            try:
                # Parse block data
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                
                if isinstance(data, dict) and 'rewards' in data:
                    rewards = data.get('rewards', {})
                    daily_rewards = rewards.get('daily', {})
                    generation_rewards = rewards.get('generation', {})
                    total_rewards = rewards.get('total', {})
                    
                    # Process based on block type
                    if block.block_type == 'daily':
                        totals['claims_daily'] += 1
                        totals['claims_mccc_daily'] += float(daily_rewards.get('McCC', 0))
                        totals['claims_fuel_daily'] += float(daily_rewards.get('FUEL', 0))
                        totals['claims_gas_daily'] += float(daily_rewards.get('GAS', 0))
                        print(f"   Daily claim: McCC={daily_rewards.get('McCC', 0):.6f}")
                        
                    elif block.block_type == 'generation':
                        totals['claims_generation'] += 1
                        totals['claims_mccc_generation'] += float(generation_rewards.get('McCC', 0))
                        totals['claims_fuel_generation'] += float(generation_rewards.get('FUEL', 0))
                        totals['claims_gas_generation'] += float(generation_rewards.get('GAS', 0))
                        print(f"   Generation claim: McCC={generation_rewards.get('McCC', 0):.6f}")
                        
                    elif block.block_type == 'daily_and_generation':
                        totals['claims_combined'] += 1
                        totals['claims_mccc_combined'] += float(total_rewards.get('McCC', 0))
                        totals['claims_fuel_combined'] += float(total_rewards.get('FUEL', 0))
                        totals['claims_gas_combined'] += float(total_rewards.get('GAS', 0))
                        print(f"   Combined claim: McCC={total_rewards.get('McCC', 0):.6f}")
                        
            except Exception as e:
                print(f"Error processing cash claim block {block.id}: {e}")
                continue
        
        return totals
        
    except Exception as e:
        print(f"Error in aggregate_cash_claim_data: {e}")
        return {
            "claims_daily": 0,
            "claims_generation": 0,
            "claims_combined": 0,
            "claims_mccc_daily": 0.0,
            "claims_mccc_generation": 0.0,
            "claims_mccc_combined": 0.0,
            "claims_fuel_daily": 0.0,
            "claims_fuel_generation": 0.0,
            "claims_fuel_combined": 0.0,
            "claims_gas_daily": 0.0,
            "claims_gas_generation": 0.0,
            "claims_gas_combined": 0.0,
        }

# Add this modification to get_blockchain_scoreboard_data function
# In the totals initialization section, add these lines:
"""
    totals = {
        # ... existing totals ...
        "claims_daily": 0,
        "claims_generation": 0,
        "claims_combined": 0,
        "claims_mccc_daily": 0.0,
        "claims_mccc_generation": 0.0,
        "claims_mccc_combined": 0.0,
        "claims_fuel_daily": 0.0,
        "claims_fuel_generation": 0.0,
        "claims_fuel_combined": 0.0,
        "claims_gas_daily": 0.0,
        "claims_gas_generation": 0.0,
        "claims_gas_combined": 0.0,
        # ... rest of totals ...
    }
"""

# Add this modification to the rewards processing section in get_blockchain_scoreboard_data
"""
                    # PRIORITY 2: Check for rewards (generation blocks)
                    if 'rewards' in data:
                        rewards = data['rewards']
                        daily_rewards = rewards.get('daily', {})
                        generation_rewards = rewards.get('generation', {})
                        total_rewards = rewards.get('total', {})
                        
                        # Add to general totals
                        totals['mccc'] += float(total_rewards.get('McCC', 0))
                        totals['fuel'] += float(total_rewards.get('FUEL', 0))
                        totals['gas'] += float(total_rewards.get('GAS', 0))
                        totals['itc'] += float(rewards.get('itc', 0))
                        
                        # Process cash claim specific data
                        if block.block_type == 'daily':
                            totals['claims'] += 1
                            totals['claims_daily'] += 1
                            totals['claims_mccc_daily'] += float(daily_rewards.get('McCC', 0))
                            totals['claims_fuel_daily'] += float(daily_rewards.get('FUEL', 0))
                            totals['claims_gas_daily'] += float(daily_rewards.get('GAS', 0))
                            print(f"   Block #{block.id} daily claim: McCC={daily_rewards.get('McCC', 0):.6f}")
                            
                        elif block.block_type == 'generation':
                            totals['claims'] += 1
                            totals['claims_generation'] += 1
                            totals['claims_mccc_generation'] += float(generation_rewards.get('McCC', 0))
                            totals['claims_fuel_generation'] += float(generation_rewards.get('FUEL', 0))
                            totals['claims_gas_generation'] += float(generation_rewards.get('GAS', 0))
                            print(f"   Block #{block.id} generation claim: McCC={generation_rewards.get('McCC', 0):.6f}")
                            
                        elif block.block_type == 'daily_and_generation':
                            totals['claims'] += 1
                            totals['claims_combined'] += 1
                            totals['claims_mccc_combined'] += float(total_rewards.get('McCC', 0))
                            totals['claims_fuel_combined'] += float(total_rewards.get('FUEL', 0))
                            totals['claims_gas_combined'] += float(total_rewards.get('GAS', 0))
                            print(f"   Block #{block.id} combined claim: McCC={total_rewards.get('McCC', 0):.6f}")
                        
                        continue  # Skip processing transactions individually
"""

# Add this modification to _upsert_scoreboard_history_entry function
"""
    # Add new cash claim tracking columns
    if hasattr(entry, "claims_daily"):
        entry.claims_daily = int(totals.get("claims_daily") or 0)
    if hasattr(entry, "claims_generation"):
        entry.claims_generation = int(totals.get("claims_generation") or 0)
    if hasattr(entry, "claims_combined"):
        entry.claims_combined = int(totals.get("claims_combined") or 0)
    if hasattr(entry, "claims_mccc_daily"):
        entry.claims_mccc_daily = float(totals.get("claims_mccc_daily") or 0.0)
    if hasattr(entry, "claims_mccc_generation"):
        entry.claims_mccc_generation = float(totals.get("claims_mccc_generation") or 0.0)
    if hasattr(entry, "claims_mccc_combined"):
        entry.claims_mccc_combined = float(totals.get("claims_mccc_combined") or 0.0)
    if hasattr(entry, "claims_fuel_daily"):
        entry.claims_fuel_daily = float(totals.get("claims_fuel_daily") or 0.0)
    if hasattr(entry, "claims_fuel_generation"):
        entry.claims_fuel_generation = float(totals.get("claims_fuel_generation") or 0.0)
    if hasattr(entry, "claims_fuel_combined"):
        entry.claims_fuel_combined = float(totals.get("claims_fuel_combined") or 0.0)
    if hasattr(entry, "claims_gas_daily"):
        entry.claims_gas_daily = float(totals.get("claims_gas_daily") or 0.0)
    if hasattr(entry, "claims_gas_generation"):
        entry.claims_gas_generation = float(totals.get("claims_gas_generation") or 0.0)
    if hasattr(entry, "claims_gas_combined"):
        entry.claims_gas_combined = float(totals.get("claims_gas_combined") or 0.0)
"""
'''
    
    return integration_code

def main():
    """Main function to generate integration code"""
    
    print("Cash Claim Integration Patch Generator")
    print("=" * 50)
    
    integration_code = add_cash_claim_integration_to_server()
    
    print("Integration code generated!")
    print("Next steps:")
    print("1. Copy this integration code to the server")
    print("2. Add the functions to app.py")
    print("3. Modify the existing functions as shown")
    print("4. Restart the server")
    print("5. Test the integration")

if __name__ == "__main__":
    main()
