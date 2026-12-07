#!/usr/bin/env python3
"""
Fix genesis transactions with proper parameter formatting
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
from datetime import datetime
import traceback

def add_genesis_transactions_final():
    """Add transactions to genesis blocks with proper parameter formatting"""
    
    print("💱 Adding genesis transactions (final fix)...")
    
    with app.app_context():
        try:
            # Get block IDs using quoted column names
            blocks = db.session.execute(text('SELECT id, "index" FROM blocks ORDER BY "index"')).fetchall()
            block_ids = {index: block_id for block_id, index in blocks}
            
            # Get next transaction ID
            result = db.session.execute(text("SELECT COALESCE(MAX(id), 0) FROM transactions"))
            next_tx_id = result.scalar() + 1
            
            print(f"📝 Starting transaction IDs from {next_tx_id}...")
            
            # Clear existing transactions for genesis blocks
            for block_id in block_ids.values():
                db.session.execute(text("DELETE FROM transactions WHERE block_id = :block_id"), {"block_id": block_id})
            
            # Block #0 (ithree-genesis) transactions - using individual parameter dictionaries
            print("  📝 Adding Block #0 transactions...")
            
            # Transaction 1
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id,
                "tx_type": "genesis_reward",
                "amount": 31.0,
                "from_user": None,
                "to_user": 1,
                "track_id": None,
                "tx_id": f"GENESIS_REWARD-{next_tx_id}",
                "data": '{"type": "genesis_reward", "source": "ithree-genesis"}',
                "user_id": 1,
                "block_id": block_ids[0]
            })
            
            # Transaction 2
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id + 1,
                "tx_type": "genesis_reward",
                "amount": 213.0,
                "from_user": None,
                "to_user": 1,
                "track_id": None,
                "tx_id": f"GENESIS_REWARD-{next_tx_id + 1}",
                "data": '{"type": "genesis_reward", "source": "ithree-genesis"}',
                "user_id": 1,
                "block_id": block_ids[0]
            })
            
            # Transaction 3
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id + 2,
                "tx_type": "genesis_cost",
                "amount": 103.0,
                "from_user": 1,
                "to_user": None,
                "track_id": None,
                "tx_id": f"GENESIS_COST-{next_tx_id + 2}",
                "data": '{"type": "genesis_cost", "source": "ithree-genesis"}',
                "user_id": 1,
                "block_id": block_ids[0]
            })
            
            # Transaction 4
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id + 3,
                "tx_type": "genesis_cost",
                "amount": 301.0,
                "from_user": 1,
                "to_user": None,
                "track_id": None,
                "tx_id": f"GENESIS_COST-{next_tx_id + 3}",
                "data": '{"type": "genesis_cost", "source": "ithree-genesis"}',
                "user_id": 1,
                "block_id": block_ids[0]
            })
            
            next_tx_id += 4
            print(f"  ✅ Added 4 transactions to Block #0 (ithree-genesis)")
            
            # Block #1 (pentablock-genesis) transactions
            print("  📝 Adding Block #1 transactions...")
            
            # Transaction 5
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id,
                "tx_type": "penta_seed_fuel",
                "amount": 31.0,
                "from_user": None,
                "to_user": 1,
                "track_id": None,
                "tx_id": f"PENTA_SEED_FUEL-{next_tx_id}",
                "data": '{"type": "penta_seed_fuel", "source": "pentablock-genesis"}',
                "user_id": 1,
                "block_id": block_ids[1]
            })
            
            # Transaction 6
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id + 1,
                "tx_type": "penta_seed_gas",
                "amount": 93.0,
                "from_user": None,
                "to_user": 1,
                "track_id": None,
                "tx_id": f"PENTA_SEED_GAS-{next_tx_id + 1}",
                "data": '{"type": "penta_seed_gas", "source": "pentablock-genesis"}',
                "user_id": 1,
                "block_id": block_ids[1]
            })
            
            # Transaction 7
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id + 2,
                "tx_type": "penta_seed_mccc",
                "amount": 52.0,
                "from_user": None,
                "to_user": 1,
                "track_id": None,
                "tx_id": f"PENTA_SEED_MCCC-{next_tx_id + 2}",
                "data": '{"type": "penta_seed_mccc", "source": "pentablock-genesis"}',
                "user_id": 1,
                "block_id": block_ids[1]
            })
            
            next_tx_id += 3
            print(f"  ✅ Added 3 transactions to Block #1 (pentablock-genesis)")
            
            # Block #2 (itc-genesis) transactions
            print("  📝 Adding Block #2 transactions...")
            
            remaining_itc = 31.0
            remaining_mccc = 213.0 - 52.0
            
            # Transaction 8
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id,
                "tx_type": "genesis_reward",
                "amount": remaining_itc,
                "from_user": None,
                "to_user": 1,
                "track_id": None,
                "tx_id": f"GENESIS_REWARD_ITC-{next_tx_id}",
                "data": '{"type": "genesis_reward", "source": "itc-genesis", "token": "itc"}',
                "user_id": 1,
                "block_id": block_ids[2]
            })
            
            # Transaction 9
            db.session.execute(text("""
                INSERT INTO transactions (
                    id, tx_type, amount, from_user, to_user, track_id, 
                    timestamp, tx_id, data, user_id, block_id
                ) VALUES (:id, :tx_type, :amount, :from_user, :to_user, :track_id, 
                         datetime('now'), :tx_id, :data, :user_id, :block_id)
            """), {
                "id": next_tx_id + 1,
                "tx_type": "genesis_reward",
                "amount": remaining_mccc,
                "from_user": None,
                "to_user": 1,
                "track_id": None,
                "tx_id": f"GENESIS_REWARD_MCCC-{next_tx_id + 1}",
                "data": '{"type": "genesis_reward", "source": "itc-genesis", "token": "mccc"}',
                "user_id": 1,
                "block_id": block_ids[2]
            })
            
            print(f"  ✅ Added 2 transactions to Block #2 (itc-genesis)")
            
            db.session.commit()
            print("✅ All genesis transactions added successfully!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error adding genesis transactions: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_final():
    """Final verification"""
    
    print("\n🔍 Final verification...")
    
    with app.app_context():
        try:
            # Check blocks
            blocks = db.session.execute(text("""
                SELECT id, "index", block_type, hash 
                FROM blocks 
                ORDER BY "index"
            """)).fetchall()
            
            print("📦 Genesis blocks:")
            total_tx = 0
            for block_id, index, block_type, block_hash in blocks:
                tx_count = db.session.execute(text("""
                    SELECT COUNT(*) FROM transactions WHERE block_id = :block_id
                """), {"block_id": block_id}).scalar()
                
                total_tx += tx_count
                print(f"  🧱 Block #{index} ({block_type}): {tx_count} transactions")
                
                # Show sample transactions
                if tx_count > 0:
                    transactions = db.session.execute(text("""
                        SELECT tx_type, amount, tx_id 
                        FROM transactions 
                        WHERE block_id = :block_id 
                        ORDER BY id
                    """), {"block_id": block_id}).fetchall()
                    
                    for tx_type, amount, tx_id in transactions:
                        print(f"     💱 {tx_type}: {amount}")
            
            print(f"\n📊 Totals:")
            print(f"  🧱 Blocks: {len(blocks)}")
            print(f"  💱 Transactions: {total_tx}")
            
            if total_tx == 9:  # 4 + 3 + 2 = 9 transactions expected
                print("🎉 Perfect! All genesis transactions created!")
            else:
                print(f"⚠️  Expected 9 transactions, got {total_tx}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error during verification: {e}")
            traceback.print_exc()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting final genesis transactions fix...")
    
    # Add transactions
    transactions_added = add_genesis_transactions_final()
    
    # Verify
    verify_final()
    
    if transactions_added:
        print("\n🎉 Genesis transactions fix completed successfully!")
        print("💡 Your I3lockchain now has proper genesis blocks with transactions!")
        print("🌐 Visit /I3lockchain to see the data!")
    else:
        print("\n⚠️  Some issues occurred. Check the logs above.")

if __name__ == "__main__":
    main()
