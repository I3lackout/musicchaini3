#!/usr/bin/env python3
"""
Full Database Reset and Setup

This script performs a complete database reset and setup in one run:
1. Truncates all tables
2. Creates pre-reserved users (MusicChain, I3LACKOUT, !iThreei3!)
3. Creates i3 tables
4. Initializes i3 profiles for pre-reserved users
5. Sets up genesis blocks (genesis, pentablock-genesis, itc-genesis)
6. Updates MusicChain entity and user balances
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from extensions import db
from blockchain_models import BlockModel as _BlockModel, TransactionModel, User, UserI3Profile, UserI3Block, MusicChain
from werkzeug.security import generate_password_hash
import hashlib
from datetime import datetime

# Pre-reserved users configuration
PRERESERVED_USERS = [
    {
        'user_id': 13,
        'username': 'MusicChain',
        'email': 'michaelkowol.mail@gmx.de',
        'password': 'MusicChain2026!',
        'reason': 'Pre-reserved system admin account'
    },
    {
        'user_id': 31,
        'username': 'I3LACKOUT',
        'email': 'I3lackout@gmx.de',
        'password': 'I3LACKOUT2026!',
        'reason': 'Pre-reserved admin account'
    },
    {
        'user_id': 103,
        'username': '!iThreei3!',
        'email': 'michaelkowol3.mail@gmx.de',
        'password': '!iThreei3!2026!',
        'reason': 'Pre-reserved admin account'
    }
]

# Pre-reserved i3 profiles configuration
PRERESERVED_I3_PROFILES = [
    {
        'user_id': 13,
        'username': 'MusicChain',
        'role': 'Admin',
        'state': 'verified',
        'trust_score': 10.0,
        'i3_code': 13,
        'permissions': {
            'can_stream': True,
            'can_upload': True,
            'can_trade': True,
            'can_moderate': True,
            'can_admin': True,
            'can_manage_users': True
        }
    },
    {
        'user_id': 31,
        'username': 'I3LACKOUT',
        'role': 'Admin',
        'state': 'verified',
        'trust_score': 10.0,
        'i3_code': 31,
        'permissions': {
            'can_stream': True,
            'can_upload': True,
            'can_trade': True,
            'can_moderate': True,
            'can_admin': True,
            'can_manage_users': True
        }
    },
    {
        'user_id': 103,
        'username': '!iThreei3!',
        'role': 'Admin',
        'state': 'verified',
        'trust_score': 10.0,
        'i3_code': 103,
        'permissions': {
            'can_stream': True,
            'can_upload': True,
            'can_trade': True,
            'can_moderate': True,
            'can_admin': True,
            'can_manage_users': True
        }
    }
]


def compute_block_hash(block):
    """Compute hash for a block"""
    block_string = f"{block.index}{block.timestamp}{block.nonce}{block.previous_hash}{block.block_type}"
    return hashlib.sha256(block_string.encode()).hexdigest()


def truncate_all_tables():
    """Truncate all tables in the database"""
    print("\n" + "=" * 60)
    print("STEP 1: TRUNCATING ALL TABLES")
    print("=" * 60)
    
    from sqlalchemy import inspect
    inspector = inspect(db.engine)
    table_names = inspector.get_table_names()
    
    print(f"Found {len(table_names)} tables")
    
    # Disable foreign key checks
    db.session.execute(db.text("SET FOREIGN_KEY_CHECKS = 0"))
    
    try:
        for table_name in table_names:
            try:
                db.session.execute(db.text(f"TRUNCATE TABLE `{table_name}`"))
                print(f"  ✓ Truncated: {table_name}")
            except Exception as e:
                print(f"  ✗ Error truncating {table_name}: {e}")
        
        db.session.commit()
        print("\n✅ All tables truncated successfully!")
    
    except Exception as e:
        db.session.rollback()
        print(f"\n❌ Error during truncation: {e}")
        raise
    
    finally:
        # Re-enable foreign key checks
        db.session.execute(db.text("SET FOREIGN_KEY_CHECKS = 1"))
        db.session.commit()


def create_prereserved_users():
    """Create pre-reserved users"""
    print("\n" + "=" * 60)
    print("STEP 2: CREATING PRE-RESERVED USERS")
    print("=" * 60)
    
    for user_config in PRERESERVED_USERS:
        user_id = user_config['user_id']
        username = user_config['username']
        email = user_config['email']
        password = user_config['password']
        
        # Create the user with specific ID
        user = User(
            id=user_id,
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            is_admin=True,
            is_verified=True
        )
        db.session.add(user)
        db.session.commit()
        
        print(f"✅ Created user {username} (ID: {user_id})")
        print(f"   Email: {email}")
    
    print("\n🎉 Pre-reserved users creation complete!")


def create_i3_tables():
    """Create i3 tables"""
    print("\n" + "=" * 60)
    print("STEP 3: CREATING I3 TABLES")
    print("=" * 60)
    
    # Create the tables
    db.create_all()
    print("✅ i3 tables created successfully!")


def init_i3_prereserved_users():
    """Initialize i3 profiles for pre-reserved users"""
    print("\n" + "=" * 60)
    print("STEP 4: INITIALIZING I3 PROFILES")
    print("=" * 60)
    
    for profile_config in PRERESERVED_I3_PROFILES:
        user_id = profile_config['user_id']
        username = profile_config['username']
        
        # Check if user exists
        user = db.session.get(User, user_id)
        if not user:
            print(f"⚠️  User {username} (ID: {user_id}) not found. Skipping.")
            continue
        
        # Check if profile already exists
        existing_profile = db.session.get(UserI3Profile, user_id)
        if existing_profile:
            print(f"ℹ️  Profile for {username} (ID: {user_id}) already exists. Skipping.")
            continue
        
        # Create i3 profile
        profile = UserI3Profile(
            user_id=user_id,
            primary_role=profile_config['role'],
            state=profile_config['state'],
            trust_score=profile_config['trust_score'],
            i3_code=profile_config['i3_code'],
            permissions=profile_config['permissions']
        )
        db.session.add(profile)
        db.session.commit()
        
        # Create initial i3 block
        i3_block = UserI3Block(
            user_id=user_id,
            event_type='profile_creation',
            new_value={'role': profile_config['role'], 'state': profile_config['state']},
            previous_hash='0'
        )
        i3_block.hash = hashlib.sha256(f"{user_id}{profile_config['role']}{profile_config['state']}".encode()).hexdigest()
        db.session.add(i3_block)
        db.session.commit()
        
        print(f"✅ Created i3 profile for {username} (ID: {user_id})")
        print(f"   Role: {profile_config['role']}")
        print(f"   State: {profile_config['state']}")
        print(f"   Trust Score: {profile_config['trust_score']}")
        print(f"   i3 Code: {profile_config['i3_code']}")
    
    print("\n🎉 Pre-reserved i3 users initialization complete!")


def setup_genesis_blocks():
    """Create genesis blocks"""
    print("\n" + "=" * 60)
    print("STEP 5: SETTING UP GENESIS BLOCKS")
    print("=" * 60)
    
    # Delete existing genesis blocks
    print("\n--- Deleting existing genesis blocks (indices 0, 1, 2) ---")
    existing_genesis = _BlockModel.query.filter(_BlockModel.index.in_([0, 1, 2])).all()
    for block in existing_genesis:
        print(f"  Deleting block #{block.index} ({block.block_type})")
        TransactionModel.query.filter_by(block_id=block.id).delete()
        db.session.delete(block)
    db.session.commit()
    print("✅ Existing genesis blocks deleted")
    
    # Block 0 (genesis)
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
    
    # Block 1 (pentablock-genesis)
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
    
    # Block 2 (itc-genesis)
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
    
    # Update MusicChain balances
    print("\n--- Updating MusicChain balances ---")
    
    # Calculate total amounts from genesis transactions
    total_itc = 31.0 + remaining_itc  # 31 + 31 = 62
    total_mccc = 213.0 - 52.0 + remaining_mccc  # 213 - 52 + 161 = 322
    total_fuel = -103.0 + 31.0  # -103 + 31 = -72
    total_gas = -301.0 + 93.0  # -301 + 93 = -208
    
    # Create or update MusicChain model (system entity)
    musicchain_entity = db.session.query(MusicChain).first()
    if not musicchain_entity:
        print("  Creating MusicChain entity...")
        musicchain_entity = MusicChain(id=1)
        db.session.add(musicchain_entity)
        db.session.commit()
    
    musicchain_entity.musicchain_balance_itc = total_itc
    musicchain_entity.musicchain_balance_mccc = total_mccc
    musicchain_entity.musicchain_balance_fuel = total_fuel
    musicchain_entity.musicchain_balance_gas = total_gas
    
    db.session.commit()
    print(f"  ✅ Updated MusicChain entity balances:")
    print(f"     ITC: {musicchain_entity.musicchain_balance_itc}")
    print(f"     MCCC: {musicchain_entity.musicchain_balance_mccc}")
    print(f"     Fuel: {musicchain_entity.musicchain_balance_fuel}")
    print(f"     Gas: {musicchain_entity.musicchain_balance_gas}")
    
    # Update MusicChain user (ID 13) balances - user acts as MusicChain
    musicchain_user = db.session.get(User, 13)
    if musicchain_user:
        musicchain_user.itc_balance = total_itc
        musicchain_user.mccc_balance = total_mccc
        musicchain_user.fuel_balance = total_fuel
        musicchain_user.gas_balance = total_gas
        
        db.session.commit()
        print(f"  ✅ Updated MusicChain user (ID: 13) balances:")
        print(f"     ITC: {musicchain_user.itc_balance}")
        print(f"     MCCC: {musicchain_user.mccc_balance}")
        print(f"     Fuel: {musicchain_user.fuel_balance}")
        print(f"     Gas: {musicchain_user.gas_balance}")
    else:
        print("  ⚠️  MusicChain user (ID: 13) not found")
    
    print("\n✅ Genesis blocks setup complete!")


def full_reset_and_setup():
    """Perform full database reset and setup"""
    with app.app_context():
        print("=" * 60)
        print("FULL DATABASE RESET AND SETUP")
        print("=" * 60)
        print("⚠️  WARNING: This will DELETE ALL DATA from ALL tables!")
        print("⚠️  Press Ctrl+C to cancel, or wait 5 seconds to continue...")
        
        import time
        time.sleep(5)
        
        # Step 1: Truncate all tables
        truncate_all_tables()
        
        # Step 2: Create pre-reserved users
        create_prereserved_users()
        
        # Step 3: Create i3 tables
        create_i3_tables()
        
        # Step 4: Initialize i3 profiles
        init_i3_prereserved_users()
        
        # Step 5: Setup genesis blocks
        setup_genesis_blocks()
        
        print("\n" + "=" * 60)
        print("✅ FULL RESET AND SETUP COMPLETE!")
        print("=" * 60)
        print("\nSummary:")
        print("  - All tables truncated")
        print("  - 3 pre-reserved users created (MusicChain, I3LACKOUT, !iThreei3!)")
        print("  - i3 tables created")
        print("  - i3 profiles initialized for pre-reserved users")
        print("  - 3 genesis blocks created (genesis, pentablock-genesis, itc-genesis)")
        print("  - MusicChain entity and user balances updated")
        print("\n🎉 System is ready for use!")


if __name__ == '__main__':
    full_reset_and_setup()
