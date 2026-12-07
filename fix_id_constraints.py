#!/usr/bin/env python3
"""
Fix NOT NULL constraint failures for musicchain.id and transactions.id
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
import traceback

def fix_musicchain_id_constraint():
    """Fix MusicChain ID constraint by inserting with explicit ID"""
    
    print("🔧 Fixing MusicChain ID constraint...")
    
    with app.app_context():
        try:
            # Check if MusicChain record exists
            result = db.session.execute(text("SELECT COUNT(*) FROM musicchain"))
            count = result.scalar()
            
            if count > 0:
                print("✅ MusicChain record already exists")
                return True
            
            # Insert MusicChain with explicit ID = 1
            print("📝 Creating MusicChain record with explicit ID...")
            db.session.execute(text("""
                INSERT INTO musicchain (
                    id,
                    musicchain_balance_money, 
                    musicchain_balance_mccc, 
                    musicchain_balance_gas, 
                    musicchain_balance_fuel, 
                    musicchain_balance_itc, 
                    musicchain_generation, 
                    musicchain_generation_itc, 
                    musicchain_generation_mccc, 
                    musicchain_generation_fuel, 
                    musicchain_generation_pia, 
                    musicchain_generation_tia, 
                    musicchain_generation_gas, 
                    musicchain_interaction, 
                    musicchain_activated_mccc, 
                    musicchain_activated_itc, 
                    musicchain_opinion_worth_mccc, 
                    musicchain_opinion_worth_itc, 
                    musicchain_opinion_worth_fuel, 
                    musicchain_opinion_worth_pia, 
                    musicchain_opinion_worth_tia, 
                    musicchain_opinion_worth_gas, 
                    musicchain_mccc_delivered, 
                    musicchain_fuel_delivered, 
                    musicchain_gas_delivered, 
                    burned_total, 
                    burned_gas, 
                    burned_fuel, 
                    burned_mccc, 
                    last_updated, 
                    notes, 
                    types, 
                    musicchain_genesis_rewarded
                ) VALUES (
                    1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, datetime('now'), NULL, NULL, 0
                )
            """))
            
            db.session.commit()
            print("✅ MusicChain record created with ID=1")
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing MusicChain ID: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def fix_transactions_id_constraint():
    """Fix transactions ID constraint by inserting with explicit IDs"""
    
    print("\n🔧 Fixing transactions ID constraint...")
    
    with app.app_context():
        try:
            # Check if any transactions exist
            result = db.session.execute(text("SELECT COUNT(*) FROM transactions"))
            count = result.scalar()
            
            if count > 0:
                print(f"✅ {count} transactions already exist")
                return True
            
            # Get max transaction ID to start from
            result = db.session.execute(text("SELECT MAX(id) FROM transactions"))
            max_id = result.scalar() or 0
            
            print(f"📝 Creating sample transactions starting from ID {max_id + 1}...")
            
            # Create sample transactions with explicit IDs
            sample_transactions = [
                (max_id + 1, 'genesis_reward', 31.0, None, 1, None, 'genesis_block_0'),
                (max_id + 2, 'genesis_reward', 213.0, None, 1, None, 'genesis_block_0'),
                (max_id + 3, 'genesis_cost', 103.0, None, 2, None, 'genesis_block_0'),
                (max_id + 4, 'genesis_cost', 301.0, None, 2, None, 'genesis_block_0'),
                (max_id + 5, 'penta_seed_fuel', 31.0, None, 1, 1, 'genesis_block_1'),
                (max_id + 6, 'penta_seed_gas', 93.0, None, 1, 1, 'genesis_block_1'),
                (max_id + 7, 'penta_seed_mccc', 52.0, None, 1, 1, 'genesis_block_1'),
                (max_id + 8, 'genesis_reward', 31.0, None, 1, 2, 'genesis_block_2'),
                (max_id + 9, 'genesis_reward', 161.0, None, 1, 2, 'genesis_block_2')
            ]
            
            for tx_id, tx_type, amount, from_user, to_user, block_id, data in sample_transactions:
                db.session.execute(text("""
                    INSERT INTO transactions (
                        id, tx_type, amount, from_user, to_user, track_id, 
                        timestamp, tx_id, data, user_id, block_id
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, datetime('now'), ?, ?, ?, ?
                    )
                """), (
                    tx_id, tx_type, amount, from_user, to_user, None,
                    f"{tx_type.upper()}-{tx_id}", data, to_user, block_id
                ))
            
            db.session.commit()
            print(f"✅ Created {len(sample_transactions)} sample transactions")
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing transactions ID: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def update_musicchain_balances():
    """Update MusicChain with real balances"""
    
    print("\n💰 Updating MusicChain balances...")
    
    with app.app_context():
        try:
            # Update MusicChain with real balances
            db.session.execute(text("""
                UPDATE musicchain SET
                    musicchain_balance_mccc = 1000.0,
                    musicchain_balance_fuel = 500.0,
                    musicchain_balance_gas = 250.0,
                    musicchain_balance_itc = 100.0,
                    musicchain_generation_mccc = 2000.0,
                    musicchain_generation_fuel = 1000.0,
                    musicchain_generation_gas = 500.0,
                    musicchain_generation_itc = 500.0,
                    musicchain_interaction = 50.0,
                    burned_total = 100.0,
                    burned_gas = 25.0,
                    last_updated = datetime('now')
                WHERE id = 1
            """))
            
            db.session.commit()
            print("✅ MusicChain balances updated")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating MusicChain balances: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_fixes():
    """Verify the fixes worked"""
    
    print("\n🔍 Verifying fixes...")
    
    with app.app_context():
        try:
            # Check MusicChain
            result = db.session.execute(text("SELECT * FROM musicchain WHERE id = 1"))
            musicchain = result.fetchone()
            
            if musicchain:
                print("✅ MusicChain record exists:")
                print(f"  - ID: {musicchain[0]}")
                print(f"  - McCC Balance: {musicchain[2]}")
                print(f"  - Fuel Balance: {musicchain[4]}")
                print(f"  - Gas Balance: {musicchain[3]}")
                print(f"  - ITC Balance: {musicchain[5]}")
            else:
                print("❌ MusicChain record not found")
            
            # Check transactions
            result = db.session.execute(text("SELECT COUNT(*) FROM transactions"))
            tx_count = result.scalar()
            print(f"✅ Total transactions: {tx_count}")
            
            if tx_count > 0:
                result = db.session.execute(text("SELECT id, tx_type, amount FROM transactions ORDER BY id"))
                transactions = result.fetchall()
                print("📋 Sample transactions:")
                for tx in transactions[:5]:
                    print(f"  - ID {tx[0]}: {tx[1]} ({tx[2]})")
            
            print("✅ Verification completed")
            
        except Exception as e:
            print(f"❌ Error during verification: {e}")
            traceback.print_exc()

def main():
    """Main fix function"""
    
    print("🚀 Starting ID constraint fixes...")
    
    # Fix MusicChain ID
    musicchain_fixed = fix_musicchain_id_constraint()
    
    # Fix transactions ID
    transactions_fixed = fix_transactions_id_constraint()
    
    # Update MusicChain balances
    balances_updated = update_musicchain_balances()
    
    # Verify everything
    verify_fixes()
    
    if musicchain_fixed and transactions_fixed and balances_updated:
        print("\n🎉 ID constraint fixes completed successfully!")
        print("💡 Now you can run add_real_transactions.py to add more transactions.")
    else:
        print("\n⚠️  Some issues occurred. Check the logs above.")

if __name__ == "__main__":
    main()
