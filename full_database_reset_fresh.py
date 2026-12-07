#!/usr/bin/env python3
"""
Complete Database Reset Script
- Truncates all models except User
- Keeps only first 3 users (ids 1, 2, 3)
- Deletes MusicChain user if exists
- Recreates genesis blocks fresh
- Distributes 0.000476313 ITC to all users
"""

import sys
import json
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import User, BlockModel, TransactionModel, MusicChain, MusicChainOnchainTreasury
from hybrid_bridge_models import (
    IX3SmartContract, IX3ChunkRecord, IX3TunnelExchange, IX3SwapLog,
    IX3ChunkAuditLog, MusicChainLevelIdea, IX3ConsensusNode,
    GovernanceProposal, GovernanceVote
)
from blockchain_models_onchain import UserActiveChainBlock, UserPassiveChainBlock, MusicChainGlobalBlock
from itc_epoch_system import ITCEpochBlock, ITCSourceEntry, ITCAllocationEntry
from datetime import datetime
from decimal import Decimal

def truncate_all_tables():
    """Truncate all tables except User"""
    with app.app_context():
        print("=" * 60)
        print("TRUNCATING ALL TABLES EXCEPT USER")
        print("=" * 60)
        
        # List of all models to truncate (in order to avoid foreign key issues)
        models_to_truncate = [
            # Blockchain models
            TransactionModel,
            BlockModel,
            
            # Hybrid bridge models
            IX3ChunkAuditLog,
            IX3SwapLog,
            GovernanceVote,
            GovernanceProposal,
            IX3ChunkRecord,
            IX3TunnelExchange,
            IX3SmartContract,
            IX3ConsensusNode,
            MusicChainLevelIdea,
            
            # Onchain models
            MusicChainGlobalBlock,
            UserPassiveChainBlock,
            UserActiveChainBlock,
            
            # ITC epoch models
            ITCAllocationEntry,
            ITCSourceEntry,
            ITCEpochBlock,
            
            # Treasury models
            MusicChainOnchainTreasury,
            MusicChain,
        ]
        
        for model in models_to_truncate:
            try:
                db.session.query(model).delete()
                print(f"✅ Truncated {model.__name__}")
            except Exception as e:
                print(f"⚠️  Error truncating {model.__name__}: {e}")
        
        db.session.commit()
        print("\n✅ All tables truncated successfully!")

def cleanup_users():
    """Keep only first 3 users, delete MusicChain user if exists"""
    with app.app_context():
        print("\n" + "=" * 60)
        print("CLEANING UP USERS")
        print("=" * 60)
        
        # Get all users
        all_users = User.query.all()
        print(f"Total users before cleanup: {len(all_users)}")
        
        # Delete MusicChain user if exists
        musicchain_user = User.query.filter_by(username='MusicChain').first()
        if musicchain_user:
            print(f"Deleting MusicChain user (id={musicchain_user.id})")
            db.session.delete(musicchain_user)
        
        # Keep only first 3 users by ID
        users_to_delete = User.query.filter(User.id > 3).all()
        for user in users_to_delete:
            print(f"Deleting user {user.username} (id={user.id})")
            db.session.delete(user)
        
        db.session.commit()
        
        remaining_users = User.query.all()
        print(f"\n✅ Users remaining after cleanup: {len(remaining_users)}")
        for user in remaining_users:
            print(f"  - User {user.id}: {user.username}")

def reset_user_balances():
    """Reset all user balances to zero"""
    with app.app_context():
        print("\n" + "=" * 60)
        print("RESETTING USER BALANCES TO ZERO")
        print("=" * 60)
        
        users = User.query.all()
        for user in users:
            user.mc_balance = Decimal("0")
            user.itc_balance = Decimal("0")
            user.fuel_balance = Decimal("0")
            user.gas_balance = Decimal("0")
            user.pinteraction_balance = 0
            user.tinteraction_balance = 0
            user.free_pinteractions = 0
            user.free_tinteractions = 0
            print(f"  Reset balances for {user.username}")
        
        db.session.commit()
        print("\n✅ All user balances reset to zero!")

def recreate_genesis_blocks():
    """Recreate genesis blocks with fresh transactions"""
    with app.app_context():
        print("\n" + "=" * 60)
        print("RECREATING GENESIS BLOCKS")
        print("=" * 60)
        
        # Get first user (should be I3LACKOUT or MusicChainI3)
        first_user = User.query.filter(User.id <= 3).first()
        if not first_user:
            print("❌ No users found! Cannot create genesis blocks.")
            return
        
        print(f"Using user {first_user.username} (id={first_user.id}) for genesis blocks")
        
        # Create genesis-pentablock
        genesis_pentablock = BlockModel(
            index=0,
            block_type="genesis-pentablock",
            hash="3e696d082496" + "0" * 29,
            previous_hash="0" * 32,
            timestamp=datetime.utcnow(),
            data=json.dumps({"type": "genesis-pentablock", "description": "Initial genesis pentablock"})
        )
        db.session.add(genesis_pentablock)
        
        # Create transaction for genesis-pentablock
        tx1 = TransactionModel(
            block_id=genesis_pentablock.id,
            from_user=first_user.id,
            to_user=first_user.id,
            amount=0.0,
            tx_type="genesis",
            timestamp=datetime.utcnow()
        )
        db.session.add(tx1)
        
        # Create pentablock
        pentablock = BlockModel(
            index=1,
            block_type="pentablock",
            hash="5b3b6b282ac5" + "0" * 29,
            previous_hash=genesis_pentablock.hash,
            timestamp=datetime.utcnow(),
            data=json.dumps({"type": "pentablock", "description": "Initial pentablock"})
        )
        db.session.add(pentablock)
        
        # Create transaction for pentablock
        tx2 = TransactionModel(
            block_id=pentablock.id,
            from_user=first_user.id,
            to_user=first_user.id,
            amount=0.0,
            tx_type="genesis",
            timestamp=datetime.utcnow()
        )
        db.session.add(tx2)
        
        # Create itc-genesis
        itc_genesis = BlockModel(
            index=2,
            block_type="itc-genesis",
            hash="be5ff9ba29c5" + "0" * 29,
            previous_hash=pentablock.hash,
            timestamp=datetime.utcnow(),
            data=json.dumps({"type": "itc-genesis", "description": "ITC genesis block"})
        )
        db.session.add(itc_genesis)
        
        # Create transaction for itc-genesis
        tx3 = TransactionModel(
            block_id=itc_genesis.id,
            from_user=first_user.id,
            to_user=first_user.id,
            amount=0.0,
            tx_type="genesis",
            timestamp=datetime.utcnow()
        )
        db.session.add(tx3)
        
        db.session.commit()
        print("\n✅ Genesis blocks recreated successfully!")
        print("  - genesis-pentablock (index 0)")
        print("  - pentablock (index 1)")
        print("  - itc-genesis (index 2)")

def distribute_freebie_itc():
    """Distribute 0.000476313 ITC to all users"""
    with app.app_context():
        print("\n" + "=" * 60)
        print("DISTRIBUTING FREEBIE ITC TO ALL USERS")
        print("=" * 60)
        
        freebie_amount = Decimal("0.000476313")
        users = User.query.all()
        
        for user in users:
            current_balance = Decimal(str(user.itc_balance)) if user.itc_balance is not None else Decimal("0")
            user.itc_balance = float(current_balance + freebie_amount)
            print(f"  +{freebie_amount} ITC to {user.username} (new balance: {user.itc_balance})")
        
        db.session.commit()
        print(f"\n✅ Distributed {freebie_amount} ITC to {len(users)} users!")

def main():
    print("\n" + "=" * 60)
    print("COMPLETE DATABASE RESET - FRESH START")
    print("=" * 60)
    
    try:
        truncate_all_tables()
        cleanup_users()
        reset_user_balances()
        recreate_genesis_blocks()
        distribute_freebie_itc()
        
        print("\n" + "=" * 60)
        print("✅ DATABASE RESET COMPLETE!")
        print("=" * 60)
        print("\nSummary:")
        print("  - All tables truncated except User")
        print("  - Only first 3 users kept")
        print("  - MusicChain user deleted if existed")
        print("  - All user balances reset to zero")
        print("  - Genesis blocks recreated fresh")
        print("  - 0.000476313 ITC distributed to all users")
        
    except Exception as e:
        print(f"\n❌ Error during reset: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
