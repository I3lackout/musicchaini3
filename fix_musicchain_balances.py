#!/usr/bin/env python3
"""
Fix MusicChain balances based on actual genesis transactions
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import MusicChain
from sqlalchemy import text
from datetime import datetime
import traceback

def analyze_genesis_transactions():
    """Analyze all genesis transactions to calculate correct balances"""
    
    print("🔍 Analyzing genesis transactions...")
    
    with app.app_context():
        try:
            # Get all genesis transactions
            genesis_blocks = db.session.execute(text("""
                SELECT id FROM blocks 
                WHERE block_type IN ('ithree-genesis', 'pentablock-genesis', 'itc-genesis')
                ORDER BY "index"
            """)).fetchall()
            
            balances = {
                'itc_reward': 0.0,
                'mccc_reward': 0.0,
                'mccc_cost': 0.0,
                'fuel_seed': 0.0,
                'gas_seed': 0.0,
                'mccc_seed': 0.0
            }
            
            for block_id, in genesis_blocks:
                print(f"\n🔧 Analyzing Block #{block_id} transactions...")
                
                transactions = db.session.execute(text("""
                    SELECT id, tx_type, amount, from_user, to_user, data, block_id
                    FROM transactions 
                    WHERE block_id = :block_id
                    ORDER BY id
                """), {"block_id": block_id}).fetchall()
                
                for tx_id, tx_type, amount, from_user, to_user, data, tx_block_id in transactions:
                    print(f"  💱 {tx_type}: {amount}")
                    
                    # Calculate balances based on transaction type
                    if tx_type == 'genesis_reward':
                        import json
                        data_dict = json.loads(data) if data else {}
                        token = data_dict.get('token', 'mccc')
                        
                        if token == 'itc':
                            balances['itc_reward'] += amount
                        else:  # mccc
                            balances['mccc_reward'] += amount
                            
                    elif tx_type == 'genesis_cost':
                        balances['mccc_cost'] += amount
                        
                    elif tx_type == 'penta_seed_fuel':
                        balances['fuel_seed'] += amount
                        
                    elif tx_type == 'penta_seed_gas':
                        balances['gas_seed'] += amount
                        
                    elif tx_type == 'penta_seed_mccc':
                        balances['mccc_seed'] += amount
            
            print(f"\n📊 Transaction Analysis:")
            print(f"  - ITC Rewards: {balances['itc_reward']}")
            print(f"  - McCC Rewards: {balances['mccc_reward']}")
            print(f"  - McCC Costs: {balances['mccc_cost']}")
            print(f"  - Fuel Seed: {balances['fuel_seed']}")
            print(f"  - Gas Seed: {balances['gas_seed']}")
            print(f"  - McCC Seed: {balances['mccc_seed']}")
            
            # Calculate final balances
            final_balances = {
                'musicchain_balance_itc': balances['itc_reward'],
                'musicchain_balance_mccc': balances['mccc_reward'] - balances['mccc_cost'] + balances['mccc_seed'],
                'musicchain_balance_fuel': balances['fuel_seed'],
                'musicchain_balance_gas': balances['gas_seed'],
                'musicchain_generation_itc': 0.0,
                'musicchain_generation_mccc': balances['mccc_seed'],
                'musicchain_generation_fuel': balances['fuel_seed'],
                'musicchain_generation_gas': balances['gas_seed'],
                'burned_mccc': balances['mccc_cost'],
                'burned_total': balances['mccc_cost']
            }
            
            print(f"\n💰 Calculated Final Balances:")
            for field, value in final_balances.items():
                print(f"  - {field}: {value}")
            
            return final_balances
            
        except Exception as e:
            print(f"❌ Error analyzing transactions: {e}")
            traceback.print_exc()
            return {}

def fix_musicchain_balances():
    """Fix MusicChain balances with calculated values"""
    
    print("\n🔧 Fixing MusicChain balances...")
    
    with app.app_context():
        try:
            # Get MusicChain record
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            # Calculate correct balances
            correct_balances = analyze_genesis_transactions()
            
            if not correct_balances:
                print("❌ Could not calculate balances!")
                return False
            
            print(f"\n📊 Current vs Correct Balances:")
            for field, correct_value in correct_balances.items():
                current_value = getattr(musicchain, field, 0)
                print(f"  - {field}: {current_value} → {correct_value}")
            
            # Update MusicChain with correct balances
            print("\n💰 Updating MusicChain balances...")
            
            for field, value in correct_balances.items():
                try:
                    setattr(musicchain, field, value)
                    print(f"  ✅ Set {field}: {value}")
                except AttributeError:
                    print(f"  ⚠️  Field {field} not found")
            
            musicchain.last_updated = datetime.utcnow()
            db.session.commit()
            
            print("\n✅ MusicChain balances updated!")
            
            # Verify final state
            print(f"\n📊 Final MusicChain State:")
            for field, correct_value in correct_balances.items():
                final_value = getattr(musicchain, field, 0)
                status = "✅" if abs(final_value - correct_value) < 0.001 else "❌"
                print(f"  {status} {field}: {final_value}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing balances: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting MusicChain balance fix...")
    
    # Fix balances
    fixed = fix_musicchain_balances()
    
    if fixed:
        print("\n🎉 MusicChain balance fix completed!")
        print("💡 Balances now correctly reflect genesis transactions!")
        print("🌐 Visit /I3lockchain to see the corrected data!")
    else:
        print("\n❌ Failed to fix MusicChain balances!")

if __name__ == "__main__":
    main()
