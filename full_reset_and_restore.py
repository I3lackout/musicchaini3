#!/usr/bin/env python3
"""
Script to:
1. Truncate all database tables (keep structure)
2. Restore 3 users with correct email, id & passwords
3. Restore genesis blocks
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import User, MusicChain
from tx_blockchain import TxBlockchain
from blockchain_models import BlockModel, TransactionModel
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash

def full_reset_and_restore():
    """Full database reset and restore."""
    
    with app.app_context():
        print("=" * 60)
        print("FULL DATABASE RESET AND RESTORE")
        print("=" * 60)
        
        # Step 1: Truncate all tables
        print("\n[1/3] Truncating all tables...")
        inspector = inspect(db.engine)
        table_names = inspector.get_table_names()
        
        # Disable foreign key checks
        db.session.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        
        try:
            for table_name in table_names:
                try:
                    db.session.execute(text(f"TRUNCATE TABLE `{table_name}`"))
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
            db.session.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
            db.session.commit()
        
        # Step 2: Restore 3 users
        print("\n[2/3] Restoring 3 users...")
        
        users_data = [
            {
                'id': 31,
                'username': 'I3LACKOUT',
                'email': 'I3lackout@gmx.de',
                'password': 'SystemZ123',
                'is_admin': True,
                'is_verified': True,
                'email_verified': True
            },
            {
                'id': 13,
                'username': 'MusicChain',
                'email': 'michaelkowol.mail@gmx.de',
                'password': 'SystemZ123',
                'is_admin': True,
                'is_verified': True,
                'email_verified': True
            },
            {
                'id': 103,
                'username': '!iThreei3!',
                'email': 'michaelkowol3.mail@gmx.de',
                'password': 'SystemZ123',
                'is_admin': True,
                'is_verified': True,
                'email_verified': True
            }
        ]
        
        for user_data in users_data:
            user = User(
                id=user_data['id'],
                username=user_data['username'],
                email=user_data['email'],
                password_hash=generate_password_hash(user_data['password']),
                is_admin=user_data['is_admin'],
                is_active=True,
                is_verified=user_data['is_verified'],
                email_verified=user_data['email_verified']
            )
            db.session.add(user)
            print(f"  ✓ Created user: {user_data['username']} (ID: {user_data['id']}) - Verified: {user_data['is_verified']}")
        
        db.session.commit()
        print("✅ 3 users restored successfully with verification and password 'SystemZ123'!")
        
        # Step 3: Restore genesis blocks
        print("\n[3/3] Restoring genesis blocks...")
        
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
            
            print("\n✅ Genesis blocks restored successfully!")
            
        except Exception as e:
            print(f"  ✗ Error creating genesis blocks: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False
        
        print("\n" + "=" * 60)
        print("✅ FULL RESET AND RESTORE COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print("\n📝 Summary:")
        print("  - All tables truncated")
        print("  - 3 users restored (I3LACKOUT, MusicChain, !iThreei3!) - All verified with password 'SystemZ123'")
        print("  - Genesis blocks restored")
        print("\n🔄 Restart your application to see the changes")
        
        return True

if __name__ == "__main__":
    full_reset_and_restore()
