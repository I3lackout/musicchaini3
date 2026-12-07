#!/usr/bin/env python3
"""
Fix genesis blocks using raw SQL with proper column names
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
import hashlib

def fix_genesis_blocks_sql():
    """Fix genesis blocks using raw SQL with proper column names"""
    
    print("🔧 Fixing genesis blocks using raw SQL...")
    
    with app.app_context():
        try:
            # First, let's check the actual column names
            print("🔍 Checking table schema...")
            schema = db.session.execute(text("PRAGMA table_info(blocks)")).fetchall()
            columns = [col[1] for col in schema]
            print(f"📋 Found columns: {columns}")
            
            # Update block types using raw SQL with quoted column names
            print("📝 Updating block types...")
            
            # Block #0: ithree-genesis
            db.session.execute(text("""
                UPDATE blocks 
                SET block_type = 'ithree-genesis'
                WHERE "index" = 0
            """))
            print("  ✅ Block #0 set to 'ithree-genesis'")
            
            # Block #1: pentablock-genesis  
            db.session.execute(text("""
                UPDATE blocks 
                SET block_type = 'pentablock-genesis'
                WHERE "index" = 1
            """))
            print("  ✅ Block #1 set to 'pentablock-genesis'")
            
            # Block #2: itc-genesis
            db.session.execute(text("""
                UPDATE blocks 
                SET block_type = 'itc-genesis'
                WHERE "index" = 2
            """))
            print("  ✅ Block #2 set to 'itc-genesis'")
            
            # Update hashes
            print("🔐 Updating block hashes...")
            
            blocks = db.session.execute(text('SELECT id, "index", timestamp, previous_hash, proof, creator_id FROM blocks ORDER BY "index"')).fetchall()
            
            for block_id, index, timestamp, previous_hash, proof, creator_id in blocks:
                # Create block data for hash
                block_type = ['ithree-genesis', 'pentablock-genesis', 'itc-genesis'][index]
                block_data = {
                    "index": index,
                    "timestamp": timestamp,
                    "previous_hash": previous_hash or "0",
                    "proof": proof or 100,
                    "block_type": block_type,
                    "creator_id": creator_id
                }
                
                # Compute hash
                block_json = str(block_data).encode()
                block_hash = hashlib.sha256(block_json).hexdigest()
                
                # Update hash
                db.session.execute(text("""
                    UPDATE blocks 
                    SET hash = :hash
                    WHERE id = :block_id
                """), {"hash": block_hash, "block_id": block_id})
                
                print(f"  ✅ Block #{index} hash updated: {block_hash[:12]}...")
            
            db.session.commit()
            print("✅ Genesis blocks updated successfully!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating genesis blocks: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def add_genesis_transactions_sql():
    """Add transactions to genesis blocks using raw SQL"""
    
    print("\n💱 Adding genesis transactions using raw SQL...")
    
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
            
            # Block #0 (ithree-genesis) transactions
            block_0_txs = [
                (next_tx_id, 'genesis_reward', 31.0, None, 1, None, f'GENESIS_REWARD-{next_tx_id}', '{"type": "genesis_reward", "source": "ithree-genesis"}', 1, block_ids[0]),
                (next_tx_id + 1, 'genesis_reward', 213.0, None, 1, None, f'GENESIS_REWARD-{next_tx_id + 1}', '{"type": "genesis_reward", "source": "ithree-genesis"}', 1, block_ids[0]),
                (next_tx_id + 2, 'genesis_cost', 103.0, 1, None, None, f'GENESIS_COST-{next_tx_id + 2}', '{"type": "genesis_cost", "source": "ithree-genesis"}', 1, block_ids[0]),
                (next_tx_id + 3, 'genesis_cost', 301.0, 1, None, None, f'GENESIS_COST-{next_tx_id + 3}', '{"type": "genesis_cost", "source": "ithree-genesis"}', 1, block_ids[0])
            ]
            
            for tx_data in block_0_txs:
                db.session.execute(text("""
                    INSERT INTO transactions (
                        id, tx_type, amount, from_user, to_user, track_id, 
                        timestamp, tx_id, data, user_id, block_id
                    ) VALUES (?, ?, ?, ?, ?, ?, datetime('now'), ?, ?, ?, ?)
                """), tx_data)
            
            next_tx_id += 4
            print(f"  ✅ Added 4 transactions to Block #0 (ithree-genesis)")
            
            # Block #1 (pentablock-genesis) transactions
            block_1_txs = [
                (next_tx_id, 'penta_seed_fuel', 31.0, None, 1, None, f'PENTA_SEED_FUEL-{next_tx_id}', '{"type": "penta_seed_fuel", "source": "pentablock-genesis"}', 1, block_ids[1]),
                (next_tx_id + 1, 'penta_seed_gas', 93.0, None, 1, None, f'PENTA_SEED_GAS-{next_tx_id + 1}', '{"type": "penta_seed_gas", "source": "pentablock-genesis"}', 1, block_ids[1]),
                (next_tx_id + 2, 'penta_seed_mccc', 52.0, None, 1, None, f'PENTA_SEED_MCCC-{next_tx_id + 2}', '{"type": "penta_seed_mccc", "source": "pentablock-genesis"}', 1, block_ids[1])
            ]
            
            for tx_data in block_1_txs:
                db.session.execute(text("""
                    INSERT INTO transactions (
                        id, tx_type, amount, from_user, to_user, track_id, 
                        timestamp, tx_id, data, user_id, block_id
                    ) VALUES (?, ?, ?, ?, ?, ?, datetime('now'), ?, ?, ?, ?)
                """), tx_data)
            
            next_tx_id += 3
            print(f"  ✅ Added 3 transactions to Block #1 (pentablock-genesis)")
            
            # Block #2 (itc-genesis) transactions
            remaining_itc = 31.0
            remaining_mccc = 213.0 - 52.0
            
            block_2_txs = [
                (next_tx_id, 'genesis_reward', remaining_itc, None, 1, None, f'GENESIS_REWARD_ITC-{next_tx_id}', '{"type": "genesis_reward", "source": "itc-genesis", "token": "itc"}', 1, block_ids[2]),
                (next_tx_id + 1, 'genesis_reward', remaining_mccc, None, 1, None, f'GENESIS_REWARD_MCCC-{next_tx_id + 1}', '{"type": "genesis_reward", "source": "itc-genesis", "token": "mccc"}', 1, block_ids[2])
            ]
            
            for tx_data in block_2_txs:
                db.session.execute(text("""
                    INSERT INTO transactions (
                        id, tx_type, amount, from_user, to_user, track_id, 
                        timestamp, tx_id, data, user_id, block_id
                    ) VALUES (?, ?, ?, ?, ?, ?, datetime('now'), ?, ?, ?, ?)
                """), tx_data)
            
            print(f"  ✅ Added 2 transactions to Block #2 (itc-genesis)")
            
            db.session.commit()
            print("✅ All genesis transactions added successfully!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error adding genesis transactions: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_genesis_blocks_sql():
    """Verify genesis blocks using raw SQL"""
    
    print("\n🔍 Verifying genesis blocks...")
    
    with app.app_context():
        try:
            # Check blocks using quoted column names
            blocks = db.session.execute(text("""
                SELECT id, "index", block_type, hash 
                FROM blocks 
                ORDER BY "index"
            """)).fetchall()
            
            print("📦 Genesis blocks:")
            for block_id, index, block_type, block_hash in blocks:
                tx_count = db.session.execute(text("""
                    SELECT COUNT(*) FROM transactions WHERE block_id = :block_id
                """), {"block_id": block_id}).scalar()
                
                print(f"  🧱 Block #{index} ({block_type}): {tx_count} transactions")
                print(f"     Hash: {block_hash[:16]}...")
                
                # Show sample transactions
                if tx_count > 0:
                    transactions = db.session.execute(text("""
                        SELECT tx_type, amount, tx_id 
                        FROM transactions 
                        WHERE block_id = :block_id 
                        LIMIT 3
                    """), {"block_id": block_id}).fetchall()
                    
                    for tx_type, amount, tx_id in transactions:
                        print(f"     💱 {tx_type}: {amount}")
                    
                    if tx_count > 3:
                        print(f"     ... and {tx_count - 3} more")
            
            # Total counts
            total_blocks = db.session.execute(text("SELECT COUNT(*) FROM blocks")).scalar()
            total_transactions = db.session.execute(text("SELECT COUNT(*) FROM transactions")).scalar()
            
            print(f"\n📊 Totals:")
            print(f"  🧱 Blocks: {total_blocks}")
            print(f"  💱 Transactions: {total_transactions}")
            
            print("✅ Verification completed!")
            
        except Exception as e:
            print(f"❌ Error during verification: {e}")
            traceback.print_exc()

def main():
    """Main function"""
    
    print("🚀 Starting genesis blocks fix with raw SQL (fixed)...")
    
    # Update genesis blocks
    blocks_updated = fix_genesis_blocks_sql()
    
    # Add transactions
    transactions_added = add_genesis_transactions_sql()
    
    # Verify
    verify_genesis_blocks_sql()
    
    if blocks_updated and transactions_added:
        print("\n🎉 Genesis blocks fix completed successfully!")
        print("💡 Block #0 is now named 'ithree-genesis' as requested!")
        print("🌐 The /I3lockchain endpoint will now show proper data.")
    else:
        print("\n⚠️  Some issues occurred. Check the logs above.")

if __name__ == "__main__":
    main()
