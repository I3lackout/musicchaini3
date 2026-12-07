#!/usr/bin/env python3
"""
Comprehensive blockchain fix script
Addresses MusicChain initialization, corrupted blocks, and transaction issues
"""
import sys
import os
import json

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import MusicChain, BlockModel, TransactionModel
from sqlalchemy import text, inspect
from datetime import datetime
import traceback

def initialize_musicchain_record():
    """Initialize MusicChain record if it doesn't exist"""
    
    print("🔧 Initializing MusicChain record...")
    
    with app.app_context():
        try:
            # Check if MusicChain record exists
            existing = MusicChain.query.first()
            if existing:
                print(f"✅ MusicChain record already exists (ID: {existing.id})")
                return existing
            
            # Create new MusicChain record
            musicchain = MusicChain(
                musicchain_interaction=0.0,
                musicchain_balance_money=0.0,
                musicchain_balance_mccc=0.0,
                musicchain_balance_gas=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_itc=0.0,
                musicchain_generation=0.0,
                musicchain_generation_itc=0.0,
                musicchain_generation_mccc=0.0,
                musicchain_generation_fuel=0.0,
                musicchain_generation_pia=0.0,
                musicchain_generation_tia=0.0,
                musicchain_generation_gas=0.0,
                musicchain_activated_mccc=0.0,
                musicchain_activated_itc=0.0,
                musicchain_opinion_worth_mccc=0.0,
                musicchain_opinion_worth_itc=0.0,
                musicchain_opinion_worth_fuel=0.0,
                musicchain_opinion_worth_pia=0.0,
                musicchain_opinion_worth_tia=0.0,
                musicchain_opinion_worth_gas=0.0,
                musicchain_mccc_delivered=0.0,
                musicchain_fuel_delivered=0.0,
                musicchain_gas_delivered=0.0,
                burned_total=0.0,
                burned_gas=0.0
            )
            
            db.session.add(musicchain)
            db.session.commit()
            print(f"✅ MusicChain record created (ID: {musicchain.id})")
            return musicchain
            
        except Exception as e:
            print(f"❌ Error initializing MusicChain: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def fix_corrupted_blocks():
    """Fix corrupted block data"""
    
    print("\n🔧 Fixing corrupted blocks...")
    
    with app.app_context():
        try:
            # Get all blocks
            blocks = BlockModel.query.all()
            print(f"📦 Found {len(blocks)} blocks")
            
            fixed_count = 0
            for block in blocks:
                needs_fix = False
                
                if block.data:
                    try:
                        # Try to parse JSON
                        data = json.loads(block.data)
                        print(f"✅ Block {block.index} has valid JSON")
                    except json.JSONDecodeError:
                        print(f"⚠️  Block {block.index} has invalid JSON, fixing...")
                        # Create valid block data
                        valid_data = {
                            "index": block.index,
                            "timestamp": block.timestamp.isoformat() if block.timestamp else datetime.utcnow().isoformat(),
                            "transactions": [],
                            "previous_hash": block.previous_hash or "0",
                            "proof": block.proof or 0,
                            "block_type": block.block_type or "UNKNOWN",
                            "creator_id": block.creator_id or 0
                        }
                        block.data = json.dumps(valid_data, default=str)
                        needs_fix = True
                        fixed_count += 1
                else:
                    print(f"ℹ️  Block {block.index} has no data, creating...")
                    valid_data = {
                        "index": block.index,
                        "timestamp": block.timestamp.isoformat() if block.timestamp else datetime.utcnow().isoformat(),
                        "transactions": [],
                        "previous_hash": block.previous_hash or "0",
                        "proof": block.proof or 0,
                        "block_type": block.block_type or "UNKNOWN",
                        "creator_id": block.creator_id or 0
                    }
                    block.data = json.dumps(valid_data, default=str)
                    needs_fix = True
                    fixed_count += 1
                
                if needs_fix:
                    try:
                        db.session.commit()
                        print(f"✅ Fixed block {block.index}")
                    except Exception as commit_error:
                        print(f"❌ Failed to commit fix for block {block.index}: {commit_error}")
                        db.session.rollback()
            
            print(f"✅ Fixed {fixed_count} corrupted blocks")
            
        except Exception as e:
            print(f"❌ Error fixing corrupted blocks: {e}")
            traceback.print_exc()
            db.session.rollback()

def check_transaction_table():
    """Check and fix transaction table issues"""
    
    print("\n🔧 Checking transaction table...")
    
    with app.app_context():
        try:
            # Check table structure
            inspector = inspect(db.engine)
            columns = inspector.get_columns('transactions')
            
            print("📋 Transaction table columns:")
            for col in columns:
                print(f"  - {col['name']}: {col['type']} (nullable: {col['nullable']})")
            
            # Check if autoincrement is working
            result = db.session.execute(text("SELECT MAX(id) FROM transactions"))
            max_id = result.scalar()
            print(f"📊 Current max transaction ID: {max_id}")
            
            # Check for any NULL IDs
            result = db.session.execute(text("SELECT COUNT(*) FROM transactions WHERE id IS NULL"))
            null_ids = result.scalar()
            if null_ids > 0:
                print(f"⚠️  Found {null_ids} transactions with NULL ID")
            else:
                print("✅ No NULL transaction IDs found")
            
            # Test transaction creation
            print("🧪 Testing transaction creation...")
            test_tx = TransactionModel(
                from_user=1,
                to_user=None,
                track_id=0,
                amount=1.0,
                tx_type="test_diagnostic",
                timestamp=datetime.utcnow(),
                tx_id=f"TEST_DIAGNOSTIC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                data='{"type": "test", "test": true}',
                user_id=1
            )
            
            db.session.add(test_tx)
            db.session.flush()  # Get ID without committing
            
            if test_tx.id:
                print(f"✅ Test transaction created successfully (ID: {test_tx.id})")
                db.session.rollback()  # Rollback test transaction
            else:
                print("❌ Test transaction failed to get ID")
                db.session.rollback()
            
        except Exception as e:
            print(f"❌ Error checking transaction table: {e}")
            traceback.print_exc()
            db.session.rollback()

def create_genesis_block():
    """Create a proper genesis block if needed"""
    
    print("\n🔧 Creating genesis block if needed...")
    
    with app.app_context():
        try:
            # Check if genesis block exists (index 0 or 1)
            genesis = BlockModel.query.filter_by(index=0).first()
            if not genesis:
                genesis = BlockModel.query.filter_by(index=1).first()
            
            if genesis:
                print(f"✅ Genesis block already exists (index: {genesis.index})")
                return genesis
            
            # Create genesis block with explicit ID to avoid constraint issues
            from datetime import datetime
            now = datetime.utcnow()
            
            genesis_data = {
                "index": 0,
                "timestamp": now.isoformat(),
                "transactions": [],
                "previous_hash": "0",
                "proof": 0,
                "block_type": "GENESIS",
                "creator_id": 0
            }
            
            genesis_hash = "GENESIS_BLOCK_HASH"
            
            # Use raw SQL to insert with explicit ID to avoid auto-increment issues
            try:
                # First try to get the next available ID
                result = db.session.execute(text("SELECT COALESCE(MAX(id), 0) + 1 FROM blocks"))
                next_id = result.scalar()
                print(f"📊 Using block ID: {next_id}")
                
                # Insert with explicit ID
                db.session.execute(text("""
                    INSERT INTO blocks (
                        id, "index", timestamp, data, previous_hash, proof, hash, nonce, 
                        block_type, pentablock_type, is_mined, is_pentablock, miner_address, 
                        sub_blocks, session_id, committed_playtime, track_id, user_id, 
                        playtime_contributed, playtime_rounded, is_phantom, repaired, creator_id
                    ) VALUES (
                        :id, :index, :timestamp, :data, :previous_hash, :proof, :hash, :nonce,
                        :block_type, :pentablock_type, :is_mined, :is_pentablock, :miner_address,
                        :sub_blocks, :session_id, :committed_playtime, :track_id, :user_id,
                        :playtime_contributed, :playtime_rounded, :is_phantom, :repaired, :creator_id
                    )
                """), {
                    'id': next_id,
                    'index': 0,
                    'timestamp': now,
                    'data': json.dumps(genesis_data, default=str),
                    'previous_hash': '0',
                    'proof': 0,
                    'hash': genesis_hash,
                    'nonce': 13,
                    'block_type': 'genesis',
                    'pentablock_type': None,
                    'is_mined': 0,
                    'is_pentablock': 0,
                    'miner_address': None,
                    'sub_blocks': None,
                    'session_id': None,
                    'committed_playtime': 0.0,
                    'track_id': None,
                    'user_id': None,
                    'playtime_contributed': 0.0,
                    'playtime_rounded': None,
                    'is_phantom': 0,
                    'repaired': None,
                    'creator_id': 0
                })
                
                db.session.commit()
                print(f"✅ Genesis block created successfully (ID: {next_id}, index: 0)")
                
                # Verify creation
                genesis = BlockModel.query.filter_by(index=0).first()
                if genesis:
                    print(f"✅ Genesis block verified (ID: {genesis.id})")
                    return genesis
                else:
                    print("⚠️  Genesis block created but not found in query")
                    
            except Exception as sql_error:
                print(f"❌ SQL error creating genesis block: {sql_error}")
                db.session.rollback()
                
                # Fallback: try regular ORM approach
                print("🔄 Trying fallback ORM approach...")
                genesis = BlockModel(
                    index=0,
                    timestamp=now,
                    previous_hash="0",
                    proof=0,
                    block_type="GENESIS",
                    creator_id=0,
                    hash=genesis_hash,
                    data=json.dumps(genesis_data, default=str)
                )
                
                db.session.add(genesis)
                db.session.commit()
                print(f"✅ Genesis block created via fallback (ID: {genesis.id}, index: {genesis.index})")
                return genesis
            
        except Exception as e:
            print(f"❌ Error creating genesis block: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def test_pentablock_creation_fixed():
    """Test pentablock creation with fixes applied"""
    
    print("\n🧪 Testing pentablock creation after fixes...")
    
    with app.app_context():
        try:
            # Import here to avoid circular imports
            from app import store_pentablock
            
            # Test event with simple serializable data
            test_event = {
                "pentablock_type": "TEST_DIAGNOSTIC_FIXED",
                "source_user": 1,
                "mccc": 1.0,
                "fuel": 1.0,
                "gas": 1.0,
                "emoji": "🧪",
                "timestamp": "2026-01-17T00:00:00Z"
            }
            
            print("📝 Creating test pentablock...")
            
            # Create pentablock
            block = store_pentablock(test_event)
            
            if block:
                print(f"✅ Test pentablock created successfully (ID: {block.id}, Index: {block.index})")
                
                # Clean up - remove test block and transaction
                try:
                    # Remove associated transactions
                    TransactionModel.query.filter_by(block_id=block.id).delete()
                    db.session.delete(block)
                    db.session.commit()
                    print("🧹 Test pentablock cleaned up")
                except Exception as cleanup_error:
                    print(f"⚠️  Could not clean up test block: {cleanup_error}")
                    db.session.rollback()
            else:
                print("❌ Test pentablock creation failed")
                
        except Exception as e:
            print(f"❌ Error testing pentablock creation: {e}")
            traceback.print_exc()

def main():
    """Main fix function"""
    
    print("🚀 Starting comprehensive blockchain fix...")
    
    # Initialize MusicChain record
    musicchain = initialize_musicchain_record()
    
    # Fix corrupted blocks
    fix_corrupted_blocks()
    
    # Create genesis block if needed
    create_genesis_block()
    
    # Check transaction table
    check_transaction_table()
    
    # Test pentablock creation
    test_pentablock_creation_fixed()
    
    print("\n🎉 Comprehensive blockchain fix completed!")
    
    if musicchain:
        print(f"📊 MusicChain Status:")
        print(f"  - ID: {musicchain.id}")
        print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
        print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
        print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")

if __name__ == "__main__":
    main()
