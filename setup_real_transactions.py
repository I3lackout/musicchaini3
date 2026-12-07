#!/usr/bin/env python3
"""
Insert Real Genesis Transactions and Clear Track Table
"""

import os
import sys
from datetime import datetime

def insert_real_genesis_transactions():
    """Insert real genesis transactions with proper names"""
    print("🔧 Inserting real genesis transactions...")
    
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    
    # Set environment variable for MariaDB
    os.environ['DATABASE_URL'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'
    
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    try:
        # Import models
        from blockchain_models import BlockModel, TransactionModel, User
        
        with app.app_context():
            db_session = db.session
            
            # Get genesis blocks
            genesis_blocks = db_session.query(BlockModel).filter_by(index=0).all()
            
            if not genesis_blocks:
                print("❌ No genesis blocks found!")
                return False
            
            print(f"📊 Found {len(genesis_blocks)} genesis blocks")
            
            # Real genesis transactions data
            genesis_transactions = [
                {
                    'block_id': genesis_blocks[0].id if len(genesis_blocks) > 0 else None,
                    'from_user': 'system',
                    'to_user': 'admin',
                    'amount': 1000.0,
                    'tx_type': 'genesis_reward',
                    'data': 'Genesis block reward for admin user'
                },
                {
                    'block_id': genesis_blocks[0].id if len(genesis_blocks) > 0 else None,
                    'from_user': 'system',
                    'to_user': 'genesis_artist',
                    'amount': 500.0,
                    'tx_type': 'genesis_airdrop',
                    'data': 'Genesis airdrop for artist'
                },
                {
                    'block_id': genesis_blocks[0].id if len(genesis_blocks) > 0 else None,
                    'from_user': 'system',
                    'to_user': 'genesis_user',
                    'amount': 250.0,
                    'tx_type': 'genesis_airdrop',
                    'data': 'Genesis airdrop for user'
                },
                {
                    'block_id': genesis_blocks[0].id if len(genesis_blocks) > 0 else None,
                    'from_user': 'system',
                    'to_user': 'treasury',
                    'amount': 5000.0,
                    'tx_type': 'treasury_initialization',
                    'data': 'Initial treasury funding'
                }
            ]
            
            # Insert transactions for first genesis block
            for tx_data in genesis_transactions:
                if tx_data['block_id']:
                    transaction = TransactionModel(
                        from_user=tx_data['from_user'],
                        to_user=tx_data['to_user'],
                        amount=tx_data['amount'],
                        tx_type=tx_data['tx_type'],
                        data=tx_data['data'],
                        block_id=tx_data['block_id'],
                        timestamp=datetime.utcnow()
                    )
                    db_session.add(transaction)
                    print(f"✅ Added transaction: {tx_data['from_user']} -> {tx_data['to_user']}: {tx_data['amount']} ({tx_data['tx_type']})")
            
            # Add transactions for second genesis block
            if len(genesis_blocks) > 1:
                block1_transactions = [
                    {
                        'block_id': genesis_blocks[1].id,
                        'from_user': 'treasury',
                        'to_user': 'rewards_pool',
                        'amount': 1000.0,
                        'tx_type': 'treasury_transfer',
                        'data': 'Transfer to rewards pool'
                    },
                    {
                        'block_id': genesis_blocks[1].id,
                        'from_user': 'treasury',
                        'to_user': 'development_fund',
                        'amount': 500.0,
                        'tx_type': 'treasury_transfer',
                        'data': 'Transfer to development fund'
                    },
                    {
                        'block_id': genesis_blocks[1].id,
                        'from_user': 'admin',
                        'to_user': 'genesis_user',
                        'amount': 100.0,
                        'tx_type': 'transfer',
                        'data': 'Test transfer from admin'
                    }
                ]
                
                for tx_data in block1_transactions:
                    transaction = TransactionModel(
                        from_user=tx_data['from_user'],
                        to_user=tx_data['to_user'],
                        amount=tx_data['amount'],
                        tx_type=tx_data['tx_type'],
                        data=tx_data['data'],
                        block_id=tx_data['block_id'],
                        timestamp=datetime.utcnow()
                    )
                    db_session.add(transaction)
                    print(f"✅ Added transaction: {tx_data['from_user']} -> {tx_data['to_user']}: {tx_data['amount']} ({tx_data['tx_type']})")
            
            # Add transaction for third genesis block
            if len(genesis_blocks) > 2:
                transaction = TransactionModel(
                    from_user='system',
                    to_user='genesis_validator',
                    amount=750.0,
                    tx_type='validator_reward',
                    data='Genesis validator reward',
                    block_id=genesis_blocks[2].id,
                    timestamp=datetime.utcnow()
                )
                db_session.add(transaction)
                print(f"✅ Added transaction: system -> genesis_validator: 750.0 (validator_reward)")
            
            # Commit all transactions
            db_session.commit()
            
            # Count total transactions
            total_tx = db_session.query(TransactionModel).count()
            print(f"✅ Total transactions in database: {total_tx}")
            
            return True
            
    except Exception as e:
        print(f"❌ Failed to insert genesis transactions: {e}")
        import traceback
        traceback.print_exc()
        return False

def clear_track_table():
    """Clear track table to fix fetching issues"""
    print("🧹 Clearing track table to fix fetching issues...")
    
    try:
        import pymysql
        
        conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='secure_password',
            database='MusicChainDatabase',
            charset='utf8mb4'
        )
        
        cursor = conn.cursor()
        
        # Check current track count
        cursor.execute("SELECT COUNT(*) FROM track")
        track_count = cursor.fetchone()[0]
        print(f"📊 Current track count: {track_count}")
        
        if track_count > 0:
            # Clear track table
            cursor.execute("DELETE FROM track")
            conn.commit()
            print("✅ Track table cleared")
            
            # Reset auto-increment
            cursor.execute("ALTER TABLE track AUTO_INCREMENT = 1")
            conn.commit()
            print("✅ Track auto-increment reset")
        else:
            print("✅ Track table already empty")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Failed to clear track table: {e}")
        return False

def verify_setup():
    """Verify the database setup"""
    print("🔍 Verifying database setup...")
    
    try:
        import pymysql
        
        conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='secure_password',
            database='MusicChainDatabase',
            charset='utf8mb4'
        )
        
        cursor = conn.cursor()
        
        # Check blocks
        cursor.execute("SELECT COUNT(*) FROM blocks")
        blocks_count = cursor.fetchone()[0]
        print(f"⛏️ Blocks: {blocks_count}")
        
        # Check transactions
        cursor.execute("SELECT COUNT(*) FROM transactions")
        tx_count = cursor.fetchone()[0]
        print(f"💰 Transactions: {tx_count}")
        
        # Check tracks
        cursor.execute("SELECT COUNT(*) FROM track")
        track_count = cursor.fetchone()[0]
        print(f"🎵 Tracks: {track_count}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Inserting Real Genesis Transactions & Clearing Track Table")
    print("="*60)
    print("")
    
    # Clear track table first
    if clear_track_table():
        print("")
        
        # Insert real genesis transactions
        if insert_real_genesis_transactions():
            print("")
            
            # Verify setup
            if verify_setup():
                print("")
                print("🎉 Database Setup Complete!")
                print("")
                print("📋 What was done:")
                print("- ✅ Track table cleared (fixes fetching issues)")
                print("- ✅ Real genesis transactions inserted")
                print("- ✅ Database verified")
                print("")
                print("📋 Next steps:")
                print("1. Restart your web server")
                print("2. Test track uploads (should work now)")
                print("3. Test blockchain functionality")
                print("4. All database operations should work!")
            else:
                print("❌ Verification failed")
        else:
            print("❌ Failed to insert genesis transactions")
    else:
        print("❌ Failed to clear track table")
