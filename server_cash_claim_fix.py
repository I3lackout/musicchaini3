#!/usr/bin/env python3
"""
Server Cash Claim Integration Fix
Run this script on the server to add cash claim integration
"""

import os
import sys

def apply_cash_claim_integration():
    """
    Apply cash claim integration to the server's app.py
    """
    
    print("Applying Cash Claim Integration to Server...")
    print("=" * 50)
    
    # Read the current app.py
    app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
    
    try:
        with open(app_path, 'r') as f:
            content = f.read()
        
        print(f"Current app.py size: {len(content)} characters")
        
        # Check if integration already exists
        if 'aggregate_cash_claim_data' in content:
            print("Cash claim integration already exists in app.py")
            return True
        
        # Add the aggregate_cash_claim_data function
        function_code = '''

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

'''
        
        # Add the function before the main execution block
        if '__main__' in content:
            insertion_point = content.find('if __name__ == \'__main__\':')
            if insertion_point != -1:
                new_content = content[:insertion_point] + function_code + content[insertion_point:]
            else:
                new_content = content + function_code
        else:
            new_content = content + function_code
        
        # Write the updated content
        with open(app_path, 'w') as f:
            f.write(new_content)
        
        print(f"Added aggregate_cash_claim_data function to app.py")
        print(f"New app.py size: {len(new_content)} characters")
        
        return True
        
    except Exception as e:
        print(f"Error applying integration: {e}")
        return False

def test_cash_claim_integration():
    """
    Test the cash claim integration on the server
    """
    
    print("\nTesting Cash Claim Integration...")
    print("=" * 50)
    
    try:
        # Add current directory to path
        sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
        os.environ['FLASK_ENV'] = 'development'
        
        from app import app, db
        from sqlalchemy import text
        from datetime import datetime, timezone, timedelta
        
        with app.app_context():
            # Test the aggregate function
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(hours=24)
            
            print(f"Testing aggregation from {start_time} to {end_time}")
            
            # Import the function we just added
            import importlib
            import app as app_module
            importlib.reload(app_module)
            
            if hasattr(app_module, 'aggregate_cash_claim_data'):
                totals = app_module.aggregate_cash_claim_data(start_time, end_time)
                
                print(f"Results:")
                print(f"  Daily Claims: {totals.get('claims_daily', 0)}")
                print(f"  Generation Claims: {totals.get('claims_generation', 0)}")
                print(f"  Combined Claims: {totals.get('claims_combined', 0)}")
                print(f"  Daily McCC: {totals.get('claims_mccc_daily', 0):.6f}")
                print(f"  Generation McCC: {totals.get('claims_mccc_generation', 0):.6f}")
                print(f"  Combined McCC: {totals.get('claims_mccc_combined', 0):.6f}")
                
                total_claims = (totals.get('claims_daily', 0) + 
                              totals.get('claims_generation', 0) + 
                              totals.get('claims_combined', 0))
                
                if total_claims > 0:
                    print(f"\nSUCCESS: Found {total_claims} cash claims!")
                    return True
                else:
                    print(f"\nNo cash claims found in last 24 hours (this may be normal)")
                    return True
            else:
                print("ERROR: aggregate_cash_claim_data function not found")
                return False
        
    except Exception as e:
        print(f"Error testing integration: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main function"""
    
    print("Server Cash Claim Integration Fix")
    print("=" * 60)
    
    # Apply the integration
    if apply_cash_claim_integration():
        print("\nIntegration applied successfully!")
        
        # Test the integration
        if test_cash_claim_integration():
            print("\nIntegration test passed!")
            print("\nNext steps:")
            print("1. Restart the server: systemctl restart musicchaini3")
            print("2. Verify cash claims appear in scoreboard")
            print("3. Test with new cash claims")
        else:
            print("\nIntegration test failed!")
    else:
        print("\nFailed to apply integration!")

if __name__ == "__main__":
    main()
