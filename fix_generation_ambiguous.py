#!/usr/bin/env python3
"""
Fix MusicChain generation values (fixed ambiguous column issue)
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

def analyze_generation_from_transactions():
    """Analyze what should be in generation pools from genesis transactions"""
    
    print("🔍 Analyzing generation pools from genesis transactions...")
    
    with app.app_context():
        try:
            # Get all genesis transactions - fix ambiguous column names
            transactions = db.session.execute(text("""
                SELECT t.tx_type, t.amount, t.data
                FROM transactions t
                JOIN blocks b ON t.block_id = b.id
                WHERE b.block_type IN ('ithree-genesis', 'pentablock-genesis', 'itc-genesis')
                ORDER BY t.id
            """)).fetchall()
            
            generation_totals = {
                'itc_generation': 0.0,
                'mccc_generation': 0.0,
                'fuel_generation': 0.0,
                'gas_generation': 0.0
            }
            
            print("📋 Genesis Transactions for Generation:")
            for tx_type, amount, data in transactions:
                print(f"  💱 {tx_type}: {amount}")
                
                if tx_type == 'genesis_reward':
                    try:
                        data_dict = json.loads(data) if data else {}
                        token = data_dict.get('token', 'mccc')
                        
                        if token == 'itc':
                            generation_totals['itc_generation'] += amount
                            print(f"    → ITC generation: +{amount}")
                        else:
                            generation_totals['mccc_generation'] += amount
                            print(f"    → McCC generation: +{amount}")
                    except:
                        generation_totals['mccc_generation'] += amount
                        print(f"    → McCC generation (default): +{amount}")
                        
                elif tx_type == 'penta_seed_fuel':
                    generation_totals['fuel_generation'] += amount
                    print(f"    → Fuel generation: +{amount}")
                    
                elif tx_type == 'penta_seed_gas':
                    generation_totals['gas_generation'] += amount
                    print(f"    → Gas generation: +{amount}")
                    
                elif tx_type == 'penta_seed_mccc':
                    generation_totals['mccc_generation'] += amount
                    print(f"    → McCC generation: +{amount}")
            
            print(f"\n📊 Expected Generation Totals:")
            for field, value in generation_totals.items():
                print(f"  - {field}: {value}")
            
            return generation_totals
            
        except Exception as e:
            print(f"❌ Error analyzing generation: {e}")
            traceback.print_exc()
            return {}

def check_current_generation():
    """Check current MusicChain generation values"""
    
    print("\n🔍 Checking current MusicChain generation values...")
    
    with app.app_context():
        try:
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return {}
            
            current_generation = {
                'musicchain_generation_itc': getattr(musicchain, 'musicchain_generation_itc', 0),
                'musicchain_generation_mccc': getattr(musicchain, 'musicchain_generation_mccc', 0),
                'musicchain_generation_fuel': getattr(musicchain, 'musicchain_generation_fuel', 0),
                'musicchain_generation_gas': getattr(musicchain, 'musicchain_generation_gas', 0)
            }
            
            print("📊 Current Generation Values:")
            for field, value in current_generation.items():
                print(f"  - {field}: {value}")
            
            return current_generation
            
        except Exception as e:
            print(f"❌ Error checking current generation: {e}")
            traceback.print_exc()
            return {}

def fix_generation_values():
    """Fix MusicChain generation values"""
    
    print("\n🔧 Fixing MusicChain generation values...")
    
    with app.app_context():
        try:
            # Get expected and current generation values
            expected = analyze_generation_from_transactions()
            current = check_current_generation()
            
            if not expected or not current:
                print("❌ Could not get generation data!")
                return False
            
            # Find discrepancies
            discrepancies = []
            for field, expected_value in expected.items():
                musicchain_field = f"musicchain_{field}"
                current_value = current.get(musicchain_field, 0)
                if abs(current_value - expected_value) > 0.001:
                    discrepancies.append((musicchain_field, current_value, expected_value))
            
            if not discrepancies:
                print("✅ All generation values are correct!")
                return True
            
            print(f"\n⚠️  Found {len(discrepancies)} generation discrepancies:")
            for field, current_val, expected_val in discrepancies:
                print(f"  - {field}: {current_val} → {expected_val}")
            
            # Fix discrepancies
            print("\n🔧 Fixing generation values...")
            musicchain = db.session.query(MusicChain).first()
            
            for field, current_val, expected_val in discrepancies:
                try:
                    setattr(musicchain, field, expected_val)
                    print(f"  ✅ Fixed {field}: {current_val} → {expected_val}")
                except AttributeError:
                    print(f"  ⚠️  Could not set {field}")
            
            musicchain.last_updated = datetime.utcnow()
            db.session.commit()
            
            print("✅ Generation values fixed!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing generation values: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_generation_fix():
    """Verify the generation fix"""
    
    print("\n🔍 Verifying generation fix...")
    
    with app.app_context():
        try:
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return
            
            print("📊 Final Generation Values:")
            generation_fields = [
                'musicchain_generation_itc',
                'musicchain_generation_mccc', 
                'musicchain_generation_fuel',
                'musicchain_generation_gas'
            ]
            
            for field in generation_fields:
                value = getattr(musicchain, field, 0)
                print(f"  - {field}: {value}")
            
            print("\n💰 Expected Display:")
            print(f"  Generated: 🏆 {musicchain.musicchain_generation_itc or 0} ITC, 💎 {musicchain.musicchain_generation_mccc or 0} McCC, ⛽ {musicchain.musicchain_generation_fuel or 0} FUEL, 🛢️ {musicchain.musicchain_generation_gas or 0} GAS")
            
            print("\n✅ Generation verification completed!")
            
        except Exception as e:
            print(f"❌ Error during verification: {e}")
            traceback.print_exc()

def main():
    """Main function"""
    
    print("🚀 Starting MusicChain generation fix (ambiguous column fixed)...")
    
    # Fix generation values
    fixed = fix_generation_values()
    
    if fixed:
        # Verify fix
        verify_generation_fix()
        
        print("\n🎉 MusicChain generation fix completed!")
        print("💡 Generated totals now correctly include ITC generation!")
        print("🌐 The /I3lockchain endpoint will show the correct generation values!")
    else:
        print("\n❌ Failed to fix MusicChain generation!")

if __name__ == "__main__":
    main()
