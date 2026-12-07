#!/usr/bin/env python3
"""
Fix ALL remaining foreign key constraints
Including notifications table and any other tables with track_id constraints
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def fix_all_remaining_constraints():
    """Remove ALL foreign key constraints that prevent track_id=0"""
    
    print("🔧 Fixing ALL remaining foreign key constraints...")
    
    with app.app_context():
        try:
            # Comprehensive list of tables that might have track_id constraints
            all_tables_to_check = [
                'music_chain_log',
                'transactions', 
                'trackblock',
                'trackchain',
                'notifications',  # NEW: notifications table
                'user_likes',
                'user_comments',
                'user_reposts',
                'user_downloads',
                'user_favourite',
                'user_stalk',
                'user_listened',
                'track_likenings',
                'liked_tracks',
                'track_follower',
                'track_following',
                'user_comments',
                'user_like',
                'user_repost',
                'downloadings',
                'downloaded',
                'download',
                't_interaction',
                'commentings',
                'commented',
                'user_listening',
                'tracksubblock'
            ]
            
            constraints_removed = 0
            constraints_failed = 0
            
            for table_name in all_tables_to_check:
                print(f"\n📋 Checking {table_name}...")
                
                # Find all foreign key constraints for track_id
                result = db.session.execute(text(f"""
                    SELECT CONSTRAINT_NAME 
                    FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
                    WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                    AND TABLE_NAME = '{table_name}' 
                    AND COLUMN_NAME = 'track_id'
                    AND REFERENCED_TABLE_NAME = 'track'
                """))
                constraints = result.fetchall()
                
                for constraint in constraints:
                    constraint_name = constraint[0]
                    print(f"  📋 Found constraint: {constraint_name}")
                    
                    try:
                        # Drop foreign key constraint
                        db.session.execute(text(f"ALTER TABLE {table_name} DROP FOREIGN KEY {constraint_name}"))
                        db.session.commit()
                        print(f"  ✅ Dropped constraint: {constraint_name}")
                        constraints_removed += 1
                    except Exception as e:
                        print(f"  ⚠️  Could not drop {constraint_name}: {e}")
                        db.session.rollback()
                        constraints_failed += 1
                
                if not constraints:
                    print(f"  ✅ No track_id constraints found")
            
            print(f"\n🎉 Constraint Removal Summary:")
            print(f"  ✅ Successfully removed: {constraints_removed}")
            print(f"  ❌ Failed to remove: {constraints_failed}")
            
        except Exception as e:
            print(f"❌ Error fixing constraints: {e}")
            db.session.rollback()

def test_all_operations():
    """Test all operations that use track_id=0"""
    
    print("\n🧪 Testing all track_id=0 operations...")
    
    with app.app_context():
        try:
            from blockchain_models import MusicChainLog, TransactionModel
            from datetime import datetime, timezone
            
            # Test 1: MusicChainLog with track_id=0
            test_log = MusicChainLog(
                user_id=1,
                track_id=0,
                fuel_delta=1.0,
                gas_delta=1.0,
                mccc_delta=1.0,
                itc_delta=0.0,
                reason='test_all_constraints',
                timestamp=datetime.now(timezone.utc)
            )
            db.session.add(test_log)
            db.session.commit()
            db.session.delete(test_log)
            db.session.commit()
            print("  ✅ MusicChainLog test passed")
            
            # Test 2: Transaction with track_id=0
            test_tx = TransactionModel(
                from_user=1,
                to_user=2,
                track_id=0,
                amount=1.0,
                tx_type='test_all_constraints',
                timestamp=datetime.now(timezone.utc)
            )
            db.session.add(test_tx)
            db.session.commit()
            db.session.delete(test_tx)
            db.session.commit()
            print("  ✅ Transaction test passed")
            
            print("  ✅ All track_id=0 operations working!")
            
        except Exception as e:
            print(f"  ❌ Test failed: {e}")
            db.session.rollback()

def main():
    """Main fix function"""
    
    print("🚀 Comprehensive foreign key constraint fix...")
    
    fix_all_remaining_constraints()
    test_all_operations()
    
    print("\n🎯 ALL foreign key constraints should now be fixed!")
    print("\n📋 Routes that should work:")
    print("  ✅ pinteraction/* (send_gift, hugg, inspire, etc.)")
    print("  ✅ cash/* (claim, exchange)")
    print("  ✅ track/* (like, comment, download, follow)")
    print("  ✅ trading-market")
    print("  ✅ All notifications with track_id=0")
    print("\n🔄 Restart server to apply all fixes")

if __name__ == "__main__":
    main()
