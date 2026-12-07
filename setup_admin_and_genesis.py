#!/usr/bin/env python3
"""
Script to:
1. Set user ID 1 (I3LACKOUT) is_admin flag to true
2. Activate genesis blocks with real tx_blockchain transactions
3. Update MusicChain table with genesis balances (system balances)
"""

import sys
import os

# Add the current directory to the path so we can import the app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import User, MusicChain
from tx_blockchain import TxBlockchain
from blockchain_models import BlockModel, TransactionModel

def setup_admin_and_genesis():
    """Setup admin user and activate genesis blocks."""
    
    with app.app_context():
        print("=" * 60)
        print("SETUP: Admin User & Genesis Blocks")
        print("=" * 60)
        
        # Step 1: Set I3LACKOUT as admin
        print("\n[1/2] Setting I3LACKOUT as admin...")
        user = User.query.filter_by(username="I3LACKOUT").first()
        
        if user:
            if user.is_admin:
                print(f"  ✓ User {user.username} (ID: {user.id}) is already admin")
            else:
                user.is_admin = True
                db.session.commit()
                print(f"  ✓ Set {user.username} (ID: {user.id}) as admin")
        else:
            print(f"  ✗ User I3LACKOUT not found!")
            return False
        
        # Step 2: Activate genesis blocks with tx_blockchain
        print("\n[2/2] Activating genesis blocks with tx_blockchain...")
        
        # Check if genesis blocks already exist
        existing_blocks = BlockModel.query.filter(BlockModel.index.in_([0, 1, 2])).all()
        
        if existing_blocks:
            print(f"  Found {len(existing_blocks)} existing genesis blocks:")
            for block in existing_blocks:
                print(f"    - Block {block.index}: {block.block_type} (hash: {block.hash[:16]}...)")
            
            # Auto-delete existing genesis blocks
            print("\n  Deleting existing genesis blocks...")
            TransactionModel.query.filter(TransactionModel.block_id.in_([b.id for b in existing_blocks])).delete()
            BlockModel.query.filter(BlockModel.index.in_([0, 1, 2])).delete()
            db.session.commit()
            print("  ✓ Deleted existing genesis blocks and transactions")
        
        # Create new genesis blocks using TxBlockchain
        print("\n  Creating genesis blocks using TxBlockchain...")
        try:
            blockchain = TxBlockchain(use_db=True)
            genesis_blocks = blockchain.create_genesis_blocks()
            
            print("  ✓ Genesis blocks created successfully!")
            
            # Verify creation
            final_blocks = BlockModel.query.filter(BlockModel.index.in_([0, 1, 2])).order_by(BlockModel.index).all()
            print("\n  Verification:")
            for block in final_blocks:
                tx_count = TransactionModel.query.filter_by(block_id=block.id).count()
                print(f"    - Block {block.index} ({block.block_type}): {tx_count} transactions")
            
            # Verify MusicChain table
            print("\n  MusicChain Table Verification:")
            musicchain = MusicChain.query.filter_by(id=1).first()
            if musicchain:
                print(f"    - ITC Balance: {musicchain.musicchain_balance_itc}")
                print(f"    - McCC Balance: {musicchain.musicchain_balance_mccc}")
                print(f"    - Fuel Balance: {musicchain.musicchain_balance_fuel}")
                print(f"    - Gas Balance: {musicchain.musicchain_balance_gas}")
                print(f"    - Money Balance: {musicchain.musicchain_balance_money}")
            else:
                print("    ⚠ MusicChain record not found")
            
            return True
            
        except Exception as e:
            print(f"  ✗ Error creating genesis blocks: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

if __name__ == "__main__":
    print("🎵 MusicChain Admin & Genesis Setup")
    print("=" * 60)
    
    if setup_admin_and_genesis():
        print("\n✅ Setup completed successfully!")
        print("\n📝 Summary:")
        print("  - I3LACKOUT is now admin")
        print("  - Genesis blocks activated with tx_blockchain transactions")
        print("  - MusicChain table updated with genesis balances")
        print("\n🔄 Restart your application to see the changes")
    else:
        print("\n❌ Setup failed!")
