#!/usr/bin/env python3
"""
Verify and fix any MusicChain balance discrepancies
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
import json

def verify_genesis_transaction_totals():
    """Verify the exact totals from genesis transactions"""
    
    print("🔍 Verifying genesis transaction totals...")
    
    with app.app_context():
        try:
            # Get all genesis transactions
            transactions = db.session.execute(text("""
                SELECT tx_type, amount, data
                FROM transactions t
                JOIN blocks b ON t.block_id = b.id
                WHERE b.block_type IN ('ithree-genesis', 'pentablock-genesis', 'itc-genesis')
                ORDER BY t.id
            """)).fetchall()
            
            totals = {
                'itc_reward': 0.0,
                'mccc_reward': 0.0,
                'mccc_cost': 0.0,
                'fuel_seed': 0.0,
                'gas_seed': 0.0,
                'mccc_seed': 0.0
            }
            
            print("📋 All Genesis Transactions:")
            for tx_type, amount, data in transactions:
                print(f"  💱 {tx_type}: {amount}")
                
                if tx_type == 'genesis_reward':
                    try:
                        data_dict = json.loads(data) if data else {}
                        token = data_dict.get('token', 'mccc')
                        
                        if token == 'itc':
                            totals['itc_reward'] += amount
                            print(f"    → ITC reward: +{amount}")
                        else:
                            totals['mccc_reward'] += amount
                            print(f"    → McCC reward: +{amount}")
                    except:
                        totals['mccc_reward'] += amount
                        print(f"    → McCC reward (default): +{amount}")
                        
                elif tx_type == 'genesis_cost':
                    totals['mccc_cost'] += amount
                    print(f"    → McCC cost: -{amount}")
                    
                elif tx_type == 'penta_seed_fuel':
                    totals['fuel_seed'] += amount
                    print(f"    → Fuel seed: +{amount}")
                    
                elif tx_type == 'penta_seed_gas':
                    totals['gas_seed'] += amount
                    print(f"    → Gas seed: +{amount}")
                    
                elif tx_type == 'penta_seed_mccc':
                    totals['mccc_seed'] += amount
                    print(f"    → McCC seed: +{amount}")
            
            print(f"\n📊 Transaction Totals:")
            print(f"  - ITC Rewards: {totals['itc_reward']}")
            print(f"  - McCC Rewards: {totals['mccc_reward']}")
            print(f"  - McCC Costs: {totals['mccc_cost']}")
            print(f"  - Fuel Seed: {totals['fuel_seed']}")
            print(f"  - Gas Seed: {totals['gas_seed']}")
            print(f"  - McCC Seed: {totals['mccc_seed']}")
            
            # Calculate expected balances
            expected_balances = {
                'musicchain_balance_itc': totals['itc_reward'],
                'musicchain_balance_mccc': totals['mccc_reward'] - totals['mccc_cost'] + totals['mccc_seed'],
                'musicchain_balance_fuel': totals['fuel_seed'],
                'musicchain_balance_gas': totals['gas_seed'],
                'musicchain_generation_itc': 0.0,
                'musicchain_generation_mccc': totals['mccc_seed'],
                'musicchain_generation_fuel': totals['fuel_seed'],
                'musicchain_generation_gas': totals['gas_seed'],
                'burned_mccc': totals['mccc_cost'],
                'burned_total': totals['mccc_cost']
            }
            
            print(f"\n💰 Expected Balances:")
            for field, value in expected_balances.items():
                print(f"  - {field}: {value}")
            
            return expected_balances
            
        except Exception as e:
            print(f"❌ Error verifying transactions: {e}")
            traceback.print_exc()
            return {}

def check_current_balances():
    """Check current MusicChain balances"""
    
    print("\n🔍 Checking current MusicChain balances...")
    
    with app.app_context():
        try:
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return {}
            
            current_balances = {
                'musicchain_balance_itc': getattr(musicchain, 'musicchain_balance_itc', 0),
                'musicchain_balance_mccc': getattr(musicchain, 'musicchain_balance_mccc', 0),
                'musicchain_balance_fuel': getattr(musicchain, 'musicchain_balance_fuel', 0),
                'musicchain_balance_gas': getattr(musicchain, 'musicchain_balance_gas', 0),
                'musicchain_generation_itc': getattr(musicchain, 'musicchain_generation_itc', 0),
                'musicchain_generation_mccc': getattr(musicchain, 'musicchain_generation_mccc', 0),
                'musicchain_generation_fuel': getattr(musicchain, 'musicchain_generation_fuel', 0),
                'musicchain_generation_gas': getattr(musicchain, 'musicchain_generation_gas', 0),
                'burned_mccc': getattr(musicchain, 'burned_mccc', 0),
                'burned_total': getattr(musicchain, 'burned_total', 0)
            }
            
            print("📊 Current Balances:")
            for field, value in current_balances.items():
                print(f"  - {field}: {value}")
            
            return current_balances
            
        except Exception as e:
            print(f"❌ Error checking current balances: {e}")
            traceback.print_exc()
            return {}

def fix_balance_discrepancies():
    """Fix any balance discrepancies"""
    
    print("\n🔧 Fixing balance discrepancies...")
    
    with app.app_context():
        try:
            # Get expected and current balances
            expected = verify_genesis_transaction_totals()
            current = check_current_balances()
            
            if not expected or not current:
                print("❌ Could not get balance data!")
                return False
            
            # Compare and fix discrepancies
            discrepancies = []
            for field, expected_value in expected.items():
                current_value = current.get(field, 0)
                if abs(current_value - expected_value) > 0.001:  # Allow small floating point differences
                    discrepancies.append((field, current_value, expected_value))
            
            if not discrepancies:
                print("✅ All balances are correct!")
                return True
            
            print(f"\n⚠️  Found {len(discrepancies)} discrepancies:")
            for field, current_val, expected_val in discrepancies:
                print(f"  - {field}: {current_val} → {expected_val}")
            
            # Fix discrepancies
            print("\n🔧 Fixing discrepancies...")
            musicchain = db.session.query(MusicChain).first()
            
            for field, current_val, expected_val in discrepancies:
                try:
                    setattr(musicchain, field, expected_val)
                    print(f"  ✅ Fixed {field}: {current_val} → {expected_val}")
                except AttributeError:
                    print(f"  ⚠️  Could not set {field}")
            
            musicchain.last_updated = datetime.utcnow()
            db.session.commit()
            
            print("✅ Balance discrepancies fixed!")
            
            # Verify final state
            print("\n🔍 Final verification:")
            final_balances = check_current_balances()
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing discrepancies: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting balance verification and fix...")
    
    # Fix discrepancies
    fixed = fix_balance_discrepancies()
    
    if fixed:
        print("\n🎉 Balance verification and fix completed!")
        print("💡 All MusicChain balances now match genesis transactions!")
    else:
        print("\n❌ Failed to fix balance discrepancies!")

if __name__ == "__main__":
    main()
