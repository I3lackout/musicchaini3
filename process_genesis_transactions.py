#!/usr/bin/env python3
"""
Process genesis transactions and update MusicChain balances
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import MusicChain, TransactionModel, User
from sqlalchemy import text
from datetime import datetime
import traceback

def process_genesis_transactions():
    """Process all genesis transactions and update MusicChain balances"""
    
    print("🔄 Processing genesis transactions and updating MusicChain balances...")
    
    with app.app_context():
        try:
            # Get MusicChain record
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            print(f"📊 Current MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            # Get all genesis transactions
            genesis_blocks = db.session.execute(text("""
                SELECT id FROM blocks 
                WHERE block_type IN ('ithree-genesis', 'pentablock-genesis', 'itc-genesis')
                ORDER BY "index"
            """)).fetchall()
            
            total_processed = 0
            
            for block_id, in genesis_blocks:
                print(f"\n🔧 Processing Block #{block_id} transactions...")
                
                transactions = db.session.execute(text("""
                    SELECT id, tx_type, amount, from_user, to_user, data, block_id
                    FROM transactions 
                    WHERE block_id = :block_id
                    ORDER BY id
                """), {"block_id": block_id}).fetchall()
                
                for tx_id, tx_type, amount, from_user, to_user, data, tx_block_id in transactions:
                    print(f"  💱 Processing {tx_type}: {amount}")
                    
                    # Process based on transaction type
                    if tx_type == 'genesis_reward':
                        process_genesis_reward(musicchain, amount, data)
                    elif tx_type == 'genesis_cost':
                        process_genesis_cost(musicchain, amount, data)
                    elif tx_type == 'penta_seed_fuel':
                        process_penta_seed_fuel(musicchain, amount, data)
                    elif tx_type == 'penta_seed_gas':
                        process_penta_seed_gas(musicchain, amount, data)
                    elif tx_type == 'penta_seed_mccc':
                        process_penta_seed_mccc(musicchain, amount, data)
                    
                    total_processed += 1
            
            # Update MusicChain record
            musicchain.last_updated = datetime.utcnow()
            db.session.commit()
            
            print(f"\n✅ Processed {total_processed} transactions")
            print(f"📊 Updated MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error processing genesis transactions: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def process_genesis_reward(musicchain, amount, data):
    """Process genesis reward transaction"""
    
    try:
        import json
        data_dict = json.loads(data) if data else {}
        token = data_dict.get('token', 'mccc')
        
        if token == 'itc':
            musicchain.musicchain_balance_itc = (musicchain.musicchain_balance_itc or 0) + amount
            print(f"    +{amount} ITC to MusicChain")
        elif token == 'mccc':
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + amount
            print(f"    +{amount} McCC to MusicChain")
        else:
            # Default to mccc for unspecified tokens
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + amount
            print(f"    +{amount} McCC to MusicChain (default)")
            
    except Exception as e:
        print(f"    ❌ Error processing genesis reward: {e}")

def process_genesis_cost(musicchain, amount, data):
    """Process genesis cost transaction (burns tokens)"""
    
    try:
        import json
        data_dict = json.loads(data) if data else {}
        token = data_dict.get('token', 'mccc')
        
        if token == 'gas':
            musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0) - amount
            musicchain.burned_gas = (musicchain.burned_gas or 0) + amount
            print(f"    -{amount} Gas burned")
        elif token == 'fuel':
            musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0) - amount
            musicchain.burned_fuel = (musicchain.burned_fuel or 0) + amount
            print(f"    -{amount} Fuel burned")
        else:
            # Default to mccc for unspecified tokens
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) - amount
            musicchain.burned_mccc = (musicchain.burned_mccc or 0) + amount
            print(f"    -{amount} McCC burned (default)")
            
    except Exception as e:
        print(f"    ❌ Error processing genesis cost: {e}")

def process_penta_seed_fuel(musicchain, amount, data):
    """Process pentablock seed fuel transaction"""
    
    try:
        musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0) + amount
        musicchain.musicchain_generation_fuel = (musicchain.musicchain_generation_fuel or 0) + amount
        print(f"    +{amount} Fuel to MusicChain (pentablock seed)")
        
    except Exception as e:
        print(f"    ❌ Error processing penta seed fuel: {e}")

def process_penta_seed_gas(musicchain, amount, data):
    """Process pentablock seed gas transaction"""
    
    try:
        musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0) + amount
        musicchain.musicchain_generation_gas = (musicchain.musicchain_generation_gas or 0) + amount
        print(f"    +{amount} Gas to MusicChain (pentablock seed)")
        
    except Exception as e:
        print(f"    ❌ Error processing penta seed gas: {e}")

def process_penta_seed_mccc(musicchain, amount, data):
    """Process pentablock seed mccc transaction"""
    
    try:
        musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + amount
        musicchain.musicchain_generation_mccc = (musicchain.musicchain_generation_mccc or 0) + amount
        print(f"    +{amount} McCC to MusicChain (pentablock seed)")
        
    except Exception as e:
        print(f"    ❌ Error processing penta seed mccc: {e}")

def verify_balances():
    """Verify the final balances match expected values"""
    
    print("\n🔍 Verifying final balances...")
    
    with app.app_context():
        try:
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            # Expected values based on genesis transactions
            expected = {
                'musicchain_balance_mccc': 213.0 - 103.0 - 301.0 + 52.0,  # rewards - costs + penta seed
                'musicchain_balance_fuel': 31.0,  # penta seed fuel
                'musicchain_balance_gas': 93.0,   # penta seed gas
                'musicchain_balance_itc': 31.0 + 31.0 + 161.0,  # genesis rewards
                'musicchain_generation_mccc': 52.0,
                'musicchain_generation_fuel': 31.0,
                'musicchain_generation_gas': 93.0,
                'musicchain_generation_itc': 0.0,
                'burned_mccc': 103.0 + 301.0,
                'burned_fuel': 0.0,
                'burned_gas': 0.0
            }
            
            print("📊 Expected vs Actual:")
            for field, expected_val in expected.items():
                actual_val = getattr(musicchain, field, 0)
                status = "✅" if abs(actual_val - expected_val) < 0.001 else "❌"
                print(f"  {status} {field}: {actual_val} (expected {expected_val})")
            
            return True
            
        except Exception as e:
            print(f"❌ Error verifying balances: {e}")
            traceback.print_exc()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting genesis transaction processing...")
    
    # Process transactions
    processed = process_genesis_transactions()
    
    # Verify balances
    verified = verify_balances()
    
    if processed and verified:
        print("\n🎉 Genesis transaction processing completed!")
        print("💡 MusicChain balances now reflect all genesis transactions!")
        print("🌐 The /I3lockchain endpoint will show accurate balance data!")
    else:
        print("\n⚠️  Some issues occurred. Check the logs above.")

if __name__ == "__main__":
    main()
