#!/usr/bin/env python3
"""
Add real transactions to I3lockchain and update MusicChain balances
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import MusicChain, BlockModel, TransactionModel, User
from sqlalchemy import text
from datetime import datetime
import traceback

def add_real_transactions():
    """Add real transactions to the blockchain"""
    
    print("🚀 Adding real transactions to I3lockchain...")
    
    with app.app_context():
        try:
            # Get or create MusicChain record
            musicchain = MusicChain.query.first()
            if not musicchain:
                print("❌ MusicChain record not found. Run comprehensive_blockchain_fix.py first!")
                return False
            
            print(f"📊 Current MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            # Get existing blocks to determine next index
            last_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
            next_index = (last_block.index + 1) if last_block else 3
            
            print(f"📝 Creating block #{next_index} with real transactions...")
            
            # Create a real transaction block
            now = datetime.utcnow()
            
            # Sample real transactions
            transactions_data = [
                {
                    'tx_type': 'track_play',
                    'amount': 1.5,
                    'from_user': 1,
                    'to_user': 2,
                    'track_id': 1,
                    'data': '{"action": "track_play", "track_id": 1, "duration": 180}'
                },
                {
                    'tx_type': 'user_gift',
                    'amount': 10.0,
                    'from_user': 1,
                    'to_user': 2,
                    'track_id': None,
                    'data': '{"action": "gift", "gift_type": "mccc", "amount": 10.0}'
                },
                {
                    'tx_type': 'track_upload',
                    'amount': 5.0,
                    'from_user': None,
                    'to_user': 1,
                    'track_id': 2,
                    'data': '{"action": "track_upload", "track_id": 2, "reward": 5.0}'
                },
                {
                    'tx_type': 'live_session',
                    'amount': 2.5,
                    'from_user': 3,
                    'to_user': 1,
                    'track_id': 1,
                    'data': '{"action": "live_session", "session_id": 123, "duration": 300}'
                }
            ]
            
            # Create block
            block_data = {
                "index": next_index,
                "timestamp": now.isoformat(),
                "transactions": transactions_data,
                "previous_hash": last_block.hash if last_block else "0",
                "proof": 42,
                "block_type": "REAL_TRANSACTIONS",
                "creator_id": 1
            }
            
            # Compute block hash
            import hashlib
            block_json = str(block_data).encode()
            block_hash = hashlib.sha256(block_json).hexdigest()
            
            # Create block record
            new_block = BlockModel(
                index=next_index,
                timestamp=now,
                previous_hash=last_block.hash if last_block else "0",
                proof=42,
                block_type="REAL_TRANSACTIONS",
                creator_id=1,
                hash=block_hash,
                data=str(block_data),
                nonce=100
            )
            
            db.session.add(new_block)
            db.session.flush()  # Get the block ID
            
            print(f"✅ Block #{next_index} created (ID: {new_block.id})")
            
            # Create transaction records
            total_mccc_change = 0
            total_fuel_change = 0
            total_gas_change = 0
            
            for tx_data in transactions_data:
                tx = TransactionModel(
                    from_user=tx_data['from_user'],
                    to_user=tx_data['to_user'],
                    track_id=tx_data['track_id'],
                    amount=tx_data['amount'],
                    tx_type=tx_data['tx_type'],
                    timestamp=now,
                    tx_id=f"{tx_data['tx_type'].upper()}-{next_index}-{db.session.query(TransactionModel).count() + 1}",
                    data=tx_data['data'],
                    user_id=tx_data['from_user'] or tx_data['to_user'],
                    block_id=new_block.id
                )
                
                db.session.add(tx)
                
                # Calculate balance changes
                if 'mccc' in tx_data['tx_type'].lower():
                    total_mccc_change += tx_data['amount']
                if 'fuel' in tx_data['tx_type'].lower():
                    total_fuel_change += tx_data['amount']
                if 'gas' in tx_data['tx_type'].lower():
                    total_gas_change += tx_data['amount']
            
            db.session.commit()
            print(f"✅ {len(transactions_data)} transactions added to block #{next_index}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error adding real transactions: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def update_musicchain_balances():
    """Update MusicChain balances with real values"""
    
    print("\n💰 Updating MusicChain balances...")
    
    with app.app_context():
        try:
            musicchain = MusicChain.query.first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            # Add some real balances to make the system functional
            updates = {
                'musicchain_balance_mccc': 1000.0,
                'musicchain_balance_fuel': 500.0,
                'musicchain_balance_gas': 250.0,
                'musicchain_balance_itc': 100.0,
                'musicchain_generation_mccc': 2000.0,
                'musicchain_generation_fuel': 1000.0,
                'musicchain_generation_gas': 500.0,
                'musicchain_generation_itc': 500.0,
                'musicchain_interaction': 50.0,
                'burned_total': 100.0,
                'burned_gas': 25.0
            }
            
            for field, value in updates.items():
                current_value = getattr(musicchain, field, 0)
                if current_value == 0:
                    setattr(musicchain, field, value)
                    print(f"✅ Set {field}: {value}")
                else:
                    print(f"ℹ️  {field} already set: {current_value}")
            
            musicchain.last_updated = datetime.utcnow()
            db.session.commit()
            
            print("\n📊 Updated MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            print(f"  - Total Interactions: {musicchain.musicchain_interaction}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating MusicChain balances: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def create_sample_users():
    """Create sample users for testing"""
    
    print("\n👥 Creating sample users...")
    
    with app.app_context():
        try:
            # Check if users exist
            user_count = db.session.query(User).count()
            if user_count >= 3:
                print(f"✅ {user_count} users already exist")
                return True
            
            sample_users = [
                {
                    'username': 'testuser1',
                    'email': 'test1@example.com',
                    'password': 'password123',
                    'mccc_balance': 100.0,
                    'fuel_balance': 50.0,
                    'gas_balance': 25.0
                },
                {
                    'username': 'testuser2', 
                    'email': 'test2@example.com',
                    'password': 'password123',
                    'mccc_balance': 75.0,
                    'fuel_balance': 35.0,
                    'gas_balance': 20.0
                },
                {
                    'username': 'testuser3',
                    'email': 'test3@example.com', 
                    'password': 'password123',
                    'mccc_balance': 50.0,
                    'fuel_balance': 25.0,
                    'gas_balance': 15.0
                }
            ]
            
            for user_data in sample_users:
                # Check if user already exists
                existing_user = User.query.filter_by(username=user_data['username']).first()
                if existing_user:
                    print(f"ℹ️  User {user_data['username']} already exists")
                    continue
                
                user = User(
                    username=user_data['username'],
                    email=user_data['email'],
                    password=user_data['password'],  # Will be hashed by User model
                    mccc_balance=user_data['mccc_balance'],
                    fuel_balance=user_data['fuel_balance'],
                    gas_balance=user_data['gas_balance']
                )
                
                db.session.add(user)
                print(f"✅ Created user: {user_data['username']}")
            
            db.session.commit()
            print("✅ Sample users created successfully!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating sample users: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_blockchain_state():
    """Verify the blockchain state after adding transactions"""
    
    print("\n🔍 Verifying blockchain state...")
    
    with app.app_context():
        try:
            # Check blocks
            blocks = db.session.query(BlockModel).all()
            print(f"📦 Total blocks: {len(blocks)}")
            
            for block in blocks:
                tx_count = db.session.query(TransactionModel).filter_by(block_id=block.id).count()
                print(f"  - Block #{block.index} ({block.block_type}): {tx_count} transactions")
            
            # Check transactions
            transactions = db.session.query(TransactionModel).all()
            print(f"💱 Total transactions: {len(transactions)}")
            
            # Check MusicChain
            musicchain = MusicChain.query.first()
            if musicchain:
                print(f"💰 MusicChain balances:")
                print(f"  - McCC: {musicchain.musicchain_balance_mccc}")
                print(f"  - Fuel: {musicchain.musicchain_balance_fuel}")
                print(f"  - Gas: {musicchain.musicchain_balance_gas}")
                print(f"  - ITC: {musicchain.musicchain_balance_itc}")
            
            print("✅ Blockchain state verification completed!")
            
        except Exception as e:
            print(f"❌ Error verifying blockchain state: {e}")
            traceback.print_exc()

def main():
    """Main function to add real transactions"""
    
    print("🚀 Starting real transactions addition...")
    
    # Create sample users first
    users_created = create_sample_users()
    
    # Update MusicChain balances
    balances_updated = update_musicchain_balances()
    
    # Add real transactions
    transactions_added = add_real_transactions()
    
    # Verify everything
    verify_blockchain_state()
    
    if users_created and balances_updated and transactions_added:
        print("\n🎉 Real transactions added successfully!")
        print("💡 The I3lockchain now has real transactions and MusicChain balances.")
        print("🌐 You can now test the /I3lockchain endpoint to see the data.")
    else:
        print("\n⚠️  Some issues occurred. Check the logs above.")

if __name__ == "__main__":
    main()
