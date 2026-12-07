#!/usr/bin/env python3
"""
Setup Genesis Blocks Only
- Recreate genesis blocks with correct transaction amounts
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from extensions import db
from blockchain_models import BlockModel as _BlockModel, TransactionModel, User, MusicChain
import hashlib
from datetime import datetime

def compute_block_hash(block):
    """Compute hash for a block"""
    block_string = f"{block.index}{block.timestamp}{block.nonce}{block.previous_hash}{block.block_type}"
    return hashlib.sha256(block_string.encode()).hexdigest()

def setup_genesis_blocks():
    """Create genesis blocks"""
    with app.app_context():
        print("=" * 60)
        print("SETUP: GENESIS BLOCKS")
        print("=" * 60)
        
        # ----------------- Delete Existing Genesis Blocks -----------------
        print("\n--- Deleting existing genesis blocks (indices 0, 1, 2) ---")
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
        print("\n--- Creating Block 1 (pentablock-genesis) ---")
        genesis_pentablock = _BlockModel(
            index=1,
            block_type="pentablock-genesis",
            nonce=0,
            previous_hash=genesis_block.hash,
            timestamp=datetime.utcnow(),
            hash=""
        )
        genesis_pentablock.hash = compute_block_hash(genesis_pentablock)
        db.session.add(genesis_pentablock)
        db.session.commit()
        print(f"  ✅ Created pentablock-genesis with hash: {genesis_pentablock.hash[:12]}...")
        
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
        
        # ----------------- Update MusicChain Balances -----------------
        print("\n--- Updating MusicChain balances ---")
        
        # Update MusicChain model (system entity)
        musicchain_entity = db.session.query(MusicChain).first()
        if musicchain_entity:
            # Calculate total amounts from genesis transactions
            total_itc = 31.0 + remaining_itc  # 31 + 31 = 62
            total_mccc = 213.0 - 52.0 + remaining_mccc  # 213 - 52 + 161 = 322
            total_fuel = -103.0 + 31.0  # -103 + 31 = -72
            total_gas = -301.0 + 93.0  # -301 + 93 = -208
            
            # Update MusicChain entity balances
            musicchain_entity.musicchain_balance_itc = (musicchain_entity.musicchain_balance_itc or 0) + total_itc
            musicchain_entity.musicchain_balance_mccc = (musicchain_entity.musicchain_balance_mccc or 0) + total_mccc
            musicchain_entity.musicchain_balance_fuel = (musicchain_entity.musicchain_balance_fuel or 0) + total_fuel
            musicchain_entity.musicchain_balance_gas = (musicchain_entity.musicchain_balance_gas or 0) + total_gas
            
            db.session.commit()
            print(f"  ✅ Updated MusicChain entity balances:")
            print(f"     ITC: {musicchain_entity.musicchain_balance_itc}")
            print(f"     MCCC: {musicchain_entity.musicchain_balance_mccc}")
            print(f"     Fuel: {musicchain_entity.musicchain_balance_fuel}")
            print(f"     Gas: {musicchain_entity.musicchain_balance_gas}")
        else:
            print("  ⚠️  MusicChain entity not found")
        
        # Update MusicChain user (ID 13) balances - user acts as MusicChain
        musicchain_user = db.session.get(User, 13)
        if musicchain_user:
            # Calculate total amounts from genesis transactions
            total_itc = 31.0 + remaining_itc  # 31 + 31 = 62
            total_mccc = 213.0 - 52.0 + remaining_mccc  # 213 - 52 + 161 = 322
            total_fuel = -103.0 + 31.0  # -103 + 31 = -72
            total_gas = -301.0 + 93.0  # -301 + 93 = -208
            
            # Update User balances (MusicChain user uses standard balance columns)
            musicchain_user.itc_balance = (musicchain_user.itc_balance or 0) + total_itc
            musicchain_user.mccc_balance = (musicchain_user.mccc_balance or 0) + total_mccc
            musicchain_user.fuel_balance = (musicchain_user.fuel_balance or 0) + total_fuel
            musicchain_user.gas_balance = (musicchain_user.gas_balance or 0) + total_gas
            
            db.session.commit()
            print(f"  ✅ Updated MusicChain user (ID: 13) balances:")
            print(f"     ITC: {musicchain_user.itc_balance}")
            print(f"     MCCC: {musicchain_user.mccc_balance}")
            print(f"     Fuel: {musicchain_user.fuel_balance}")
            print(f"     Gas: {musicchain_user.gas_balance}")
        else:
            print("  ⚠️  MusicChain user (ID: 13) not found")
        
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
    setup_genesis_blocks()
