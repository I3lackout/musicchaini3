#!/usr/bin/env python3
"""
Comprehensive blockchain economy fix script
Fixes all data type issues and ensures proper blockchain operations
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import MusicChain, BlockModel, TransactionModel
from sqlalchemy import text
import traceback

def fix_musicchain_data_types():
    """Fix all MusicChain data type issues"""
    
    print("🔧 Fixing MusicChain data types...")
    
    with app.app_context():
        try:
            # Get all MusicChain records
            musicchain_records = MusicChain.query.all()
            print(f"📊 Found {len(musicchain_records)} MusicChain records")
            
            for record in musicchain_records:
                needs_update = False
                
                # Fix musicchain_interaction
                if isinstance(record.musicchain_interaction, str):
                    try:
                        record.musicchain_interaction = float(record.musicchain_interaction)
                        needs_update = True
                        print(f"✅ Fixed musicchain_interaction for record {record.id}: {record.musicchain_interaction}")
                    except (ValueError, TypeError):
                        record.musicchain_interaction = 0.0
                        needs_update = True
                        print(f"⚠️  Reset musicchain_interaction for record {record.id} to 0.0")
                
                # Fix other float fields that might be strings
                float_fields = [
                    'musicchain_balance_money',
                    'musicchain_balance_mccc', 
                    'musicchain_balance_gas',
                    'musicchain_balance_fuel',
                    'musicchain_balance_itc',
                    'musicchain_generation',
                    'musicchain_generation_itc',
                    'musicchain_generation_mccc',
                    'musicchain_generation_fuel',
                    'musicchain_generation_pia',
                    'musicchain_generation_tia',
                    'musicchain_generation_gas',
                    'musicchain_activated_mccc',
                    'musicchain_activated_itc',
                    'musicchain_opinion_worth_mccc',
                    'musicchain_opinion_worth_itc',
                    'musicchain_opinion_worth_fuel',
                    'musicchain_opinion_worth_pia',
                    'musicchain_opinion_worth_tia',
                    'musicchain_opinion_worth_gas',
                    'musicchain_mccc_delivered',
                    'musicchain_fuel_delivered',
                    'musicchain_gas_delivered',
                    'burned_total',
                    'burned_gas'
                ]
                
                for field in float_fields:
                    if hasattr(record, field):
                        value = getattr(record, field)
                        if isinstance(value, str):
                            try:
                                setattr(record, field, float(value))
                                needs_update = True
                                print(f"✅ Fixed {field} for record {record.id}")
                            except (ValueError, TypeError):
                                setattr(record, field, 0.0)
                                needs_update = True
                                print(f"⚠️  Reset {field} for record {record.id} to 0.0")
                
                if needs_update:
                    try:
                        db.session.commit()
                        print(f"💾 Updated MusicChain record {record.id}")
                    except Exception as e:
                        print(f"❌ Failed to update record {record.id}: {e}")
                        db.session.rollback()
            
            print("✅ MusicChain data types fixed")
            
        except Exception as e:
            print(f"❌ Error fixing MusicChain data types: {e}")
            traceback.print_exc()
            db.session.rollback()

def verify_blockchain_integrity():
    """Verify blockchain data integrity"""
    
    print("\n🔍 Verifying blockchain integrity...")
    
    with app.app_context():
        try:
            # Check BlockModel data
            blocks = BlockModel.query.all()
            print(f"📦 Total blocks: {len(blocks)}")
            
            # Check for corrupted data
            corrupted_blocks = 0
            for block in blocks:
                if block.data:
                    try:
                        import json
                        data = json.loads(block.data)
                        # Verify required fields - check what fields actually exist
                        required_fields = ['index', 'timestamp']  # Basic fields
                        missing_fields = [field for field in required_fields if field not in data]
                        if missing_fields:
                            corrupted_blocks += 1
                            print(f"⚠️  Block {block.index} missing fields: {missing_fields}")
                        else:
                            print(f"✅ Block {block.index} has valid structure")
                    except json.JSONDecodeError:
                        corrupted_blocks += 1
                        print(f"⚠️  Block {block.index} has invalid JSON data")
                else:
                    print(f"ℹ️  Block {block.index} has no data field")
            
            print(f"🔍 Corrupted blocks: {corrupted_blocks}")
            
            # Check TransactionModel data
            transactions = TransactionModel.query.all()
            print(f"💱 Total transactions: {len(transactions)}")
            
            # Check for invalid amounts
            invalid_txs = 0
            for tx in transactions:
                if not isinstance(tx.amount, (int, float)):
                    invalid_txs += 1
                    print(f"⚠️  Transaction {tx.id} has invalid amount: {tx.amount}")
            
            print(f"🔍 Invalid transactions: {invalid_txs}")
            
            print("✅ Blockchain integrity verification completed")
            
        except Exception as e:
            print(f"❌ Error verifying blockchain integrity: {e}")
            traceback.print_exc()

def test_pentablock_creation():
    """Test pentablock creation process"""
    
    print("\n🧪 Testing pentablock creation...")
    
    with app.app_context():
        try:
            # Import here to avoid circular imports
            from app import store_pentablock
            
            # Test event with simple serializable data
            test_event = {
                "pentablock_type": "TEST_DIAGNOSTIC",
                "source_user": 1,
                "mccc": 1.0,
                "fuel": 1.0,
                "gas": 1.0,
                "emoji": "🧪",
                "timestamp": "2026-01-16T00:00:00Z"
            }
            
            print("📝 Creating test pentablock...")
            
            # Create pentablock
            block = store_pentablock(test_event)
            
            if block:
                print(f"✅ Test pentablock created successfully (ID: {block.id}, Index: {block.index})")
                
                # Clean up - remove test block
                try:
                    # Remove associated transactions
                    TransactionModel.query.filter_by(block_id=block.id).delete()
                    db.session.delete(block)
                    db.session.commit()
                    print("🧹 Test pentablock cleaned up")
                except Exception as cleanup_error:
                    print(f"⚠️  Could not clean up test block: {cleanup_error}")
            else:
                print("❌ Test pentablock creation failed")
                
        except Exception as e:
            print(f"❌ Error testing pentablock creation: {e}")
            traceback.print_exc()

def check_economic_balance():
    """Check economic balance consistency"""
    
    print("\n💰 Checking economic balance...")
    
    with app.app_context():
        try:
            musicchain = MusicChain.query.first()
            if not musicchain:
                print("⚠️  No MusicChain record found")
                return
            
            print("📊 Current MusicChain state:")
            print(f"  - Balance McCC: {musicchain.musicchain_balance_mccc}")
            print(f"  - Balance Fuel: {musicchain.musicchain_balance_fuel}")
            print(f"  - Balance Gas: {musicchain.musicchain_balance_gas}")
            print(f"  - Balance ITC: {musicchain.musicchain_balance_itc}")
            print(f"  - Total Burned: {musicchain.burned_total}")
            print(f"  - Interaction: {musicchain.musicchain_interaction}")
            
            # Check for negative balances
            if musicchain.musicchain_balance_mccc < 0:
                print(f"⚠️  Negative McCC balance: {musicchain.musicchain_balance_mccc}")
            if musicchain.musicchain_balance_fuel < 0:
                print(f"⚠️  Negative Fuel balance: {musicchain.musicchain_balance_fuel}")
            if musicchain.musicchain_balance_gas < 0:
                print(f"⚠️  Negative Gas balance: {musicchain.musicchain_balance_gas}")
            
            print("✅ Economic balance check completed")
            
        except Exception as e:
            print(f"❌ Error checking economic balance: {e}")
            traceback.print_exc()

def main():
    """Main fix function"""
    
    print("🚀 Starting comprehensive blockchain economy fix...")
    
    # Fix data types
    fix_musicchain_data_types()
    
    # Verify integrity
    verify_blockchain_integrity()
    
    # Check economic balance
    check_economic_balance()
    
    # Test pentablock creation
    test_pentablock_creation()
    
    print("\n🎉 Blockchain economy fix completed!")

if __name__ == "__main__":
    main()
