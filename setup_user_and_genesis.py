#!/usr/bin/env python3
"""
Setup User and Genesis Blocks
- Create I3LACKOUT user account
- Recreate genesis blocks with correct transaction amounts
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

import os
os.environ['FLASK_ENV'] = 'production'

from extensions import db
from blockchain_models import BlockModel as _BlockModel, TransactionModel, User
from flask import Flask
import hashlib
from datetime import datetime

# Create minimal Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

def compute_block_hash(block):
    """Compute hash for a block"""
    block_string = f"{block.index}{block.timestamp}{block.nonce}{block.previous_hash}{block.block_type}"
    return hashlib.sha256(block_string.encode()).hexdigest()

def setup_user_and_genesis():
    """Create user and genesis blocks"""
    with app.app_context():
        print("=" * 60)
        print("SETUP: USER AND GENESIS BLOCKS")
        print("=" * 60)
        
        # ----------------- Create User -----------------
        print("\n--- Creating I3LACKOUT user ---")
        existing_user = User.query.filter_by(username='I3LACKOUT').first()
        if existing_user:
            print(f"  User already exists: {existing_user.username}")
        else:
            user = User(
                username='I3LACKOUT',
                email='i3lackout@musicchain.io',
                password_hash='hashed_password_here',
                is_admin=True,
                fuel_balance=0.0,
                gas_balance=0.0,
                mccc_balance=0.0,
                itc_balance=0.0
            )
            db.session.add(user)
            db.session.commit()
            print(f"  ✅ Created user: {user.username} (id: {user.id})")
        
        # ----------------- Create Genesis Blocks -----------------
        print("\n--- Creating Genesis Blocks ---")
        
        # Delete existing genesis blocks (indices 0, 1, 2)
        existing_genesis = _BlockModel.query.filter(_BlockModel.index.in_([0, 1, 2])).all()
        for block in existing_genesis:
            print(f"  Deleting block #{block.index} ({block.block_type})")
            # Delete transactions first
            TransactionModel.query.filter_by(block_id=block.id).delete()
            db.session.delete(block)
        db.session.commit()
        print("✅ Existing genesis blocks deleted")
        
        # ----------------- Block 0 -----------------
        print("\n--- Creating Block 0 (genesis) ---")
        genesis_block = _BlockModel(
            index=0,
            block_type="genesis",
            nonce=13,
            previous_hash="0",
            timestamp=datetime.utcnow(),
            hash=""
        )
        genesis_block.hash = compute_block_hash(genesis_block)
        db.session.add(genesis_block)
        db.session.commit()
        print(f"  ✅ Created genesis block with hash: {genesis_block.hash[:12]}...")
        
        # Add transactions for Block 0
        tx0 = [
            TransactionModel(tx_type="genesis_reward", amount=31.0, block_id=genesis_block.id),
            TransactionModel(tx_type="genesis_reward", amount=213.0, block_id=genesis_block.id),
            TransactionModel(tx_type="genesis_cost", amount=-103.0, block_id=genesis_block.id),
            TransactionModel(tx_type="genesis_cost", amount=-301.0, block_id=genesis_block.id)
        ]
        db.session.add_all(tx0)
        db.session.commit()
        print("  ✅ Added tx0 transactions: +31 ITC, +213 MCCC, -103 fuel, -301 gas")
        
        # ----------------- Block 1 -----------------
        print("\n--- Creating Block 1 (pentablock) ---")
        genesis_pentablock = _BlockModel(
            index=1,
            block_type="pentablock",
            nonce=0,
            previous_hash=genesis_block.hash,
            timestamp=datetime.utcnow(),
            hash=""
        )
        genesis_pentablock.hash = compute_block_hash(genesis_pentablock)
        db.session.add(genesis_pentablock)
        db.session.commit()
        print(f"  ✅ Created pentablock with hash: {genesis_pentablock.hash[:12]}...")
        
        # Add transactions for Block 1
        tx1 = [
            TransactionModel(tx_type="penta_seed_fuel", amount=31.0, block_id=genesis_pentablock.id),
            TransactionModel(tx_type="penta_seed_gas", amount=93.0, block_id=genesis_pentablock.id),
            TransactionModel(tx_type="penta_seed_mccc", amount=-52.0, block_id=genesis_pentablock.id)
        ]
        db.session.add_all(tx1)
        db.session.commit()
        print("  ✅ Added tx1 transactions: +31 fuel, +93 gas, -52 MCCC")
        
        # ----------------- Block 2 -----------------
        print("\n--- Creating Block 2 (itc-genesis) ---")
        genesis_itcblock = _BlockModel(
            index=2,
            block_type="itc-genesis",
            nonce=31,
            previous_hash=genesis_pentablock.hash,
            timestamp=datetime.utcnow(),
            hash=""
        )
        genesis_itcblock.hash = compute_block_hash(genesis_itcblock)
        db.session.add(genesis_itcblock)
        db.session.commit()
        print(f"  ✅ Created itc-genesis block with hash: {genesis_itcblock.hash[:12]}...")
        
        # Add transactions for Block 2
        remaining_itc = 31.0
        remaining_mccc = 213.0 - 52.0  # = 161.0
        
        tx2 = [
            TransactionModel(tx_type="genesis_reward", amount=remaining_itc, block_id=genesis_itcblock.id),
            TransactionModel(tx_type="genesis_reward", amount=remaining_mccc, block_id=genesis_itcblock.id)
        ]
        db.session.add_all(tx2)
        db.session.commit()
        print(f"  ✅ Added tx2 transactions: +{remaining_itc} ITC, +{remaining_mccc} MCCC")
        
        print("\n" + "=" * 60)
        print("✅ SETUP COMPLETE")
        print("=" * 60)
        print("\nTransaction Summary:")
        print("  Block 0 (genesis):")
        print("    +31.0 ITC (reward)")
        print("    +213.0 MCCC (reward)")
        print("    -103.0 fuel (cost)")
        print("    -301.0 gas (cost)")
        print("  Block 1 (pentablock):")
        print("    +31.0 fuel")
        print("    +93.0 gas")
        print("    -52.0 MCCC")
        print("  Block 2 (itc-genesis):")
        print(f"    +{remaining_itc} ITC (reward)")
        print(f"    +{remaining_mccc} MCCC (reward)")

if __name__ == "__main__":
    setup_user_and_genesis()
