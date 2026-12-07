#!/usr/bin/env python3
"""
Check for any remaining foreign key constraints on track_id
Especially in notifications table which might be used by cash claim
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def check_all_track_id_constraints():
    """Check ALL tables for track_id foreign key constraints"""
    
    print("🔍 Checking ALL track_id foreign key constraints...")
    
    with app.app_context():
        try:
            # Get ALL tables with track_id columns
            result = db.session.execute(text("""
                SELECT TABLE_NAME, COLUMN_NAME, CONSTRAINT_NAME, REFERENCED_TABLE_NAME
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
                WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                AND COLUMN_NAME = 'track_id'
                AND REFERENCED_TABLE_NAME = 'track'
                ORDER BY TABLE_NAME, CONSTRAINT_NAME
            """))
            constraints = result.fetchall()
            
            if constraints:
                print(f"  📋 Found {len(constraints)} track_id constraints:")
                
                for constraint in constraints:
                    table_name, column_name, constraint_name, ref_table = constraint
                    print(f"    📋 {table_name}.{column_name} -> {ref_table} ({constraint_name})")
                
                print(f"\n  🔧 These constraints need to be dropped!")
                
                # Try to drop all of them
                dropped = 0
                failed = 0
                
                for constraint in constraints:
                    table_name, _, constraint_name, _ = constraint
                    
                    try:
                        db.session.execute(text(f"ALTER TABLE {table_name} DROP FOREIGN KEY {constraint_name}"))
                        db.session.commit()
                        print(f"    ✅ Dropped: {constraint_name}")
                        dropped += 1
                    except Exception as e:
                        print(f"    ❌ Failed to drop {constraint_name}: {e}")
                        db.session.rollback()
                        failed += 1
                
                print(f"\n  🎯 Constraint removal summary:")
                print(f"    ✅ Successfully dropped: {dropped}")
                print(f"    ❌ Failed to drop: {failed}")
                
            else:
                print("  ✅ No track_id foreign key constraints found!")
                
        except Exception as e:
            print(f"  ❌ Error checking constraints: {e}")
            import traceback
            traceback.print_exc()

def test_cash_claim_notification():
    """Test if cash claim creates notifications with track_id=0"""
    
    print("\n🧪 Testing cash claim notification creation...")
    
    with app.app_context():
        try:
            # Check if notifications table exists and has track_id
            result = db.session.execute(text("""
                SELECT COLUMN_NAME, IS_NULLABLE
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                AND TABLE_NAME = 'notifications'
                AND COLUMN_NAME = 'track_id'
            """))
            notif_track_id = result.fetchone()
            
            if notif_track_id:
                column_name, is_nullable = notif_track_id
                print(f"  📋 notifications.track_id: nullable={is_nullable}")
                
                if is_nullable == 'NO':
                    print("  ❌ notifications.track_id is NOT NULLABLE!")
                    print("  🔧 This is the problem - cash claim tries to insert track_id=0")
                    print("  📝 Need to make it nullable or drop constraint")
                else:
                    print("  ✅ notifications.track_id is nullable")
            else:
                print("  ❌ notifications.track_id column not found")
                
            # Test notification creation with track_id=0
            try:
                result = db.session.execute(text("""
                    INSERT INTO notifications (user_id, track_id, message, message2, timestamp, is_read, notif_type, group_key, count)
                    VALUES (1, 0, 'Test notification', 'Test message', NOW(), 0, 'test', NULL, 1)
                """))
                db.session.commit()
                db.session.execute(text("DELETE FROM notifications WHERE notif_type = 'test'"))
                db.session.commit()
                print("  ✅ Can create notification with track_id=0")
                
            except Exception as e:
                print(f"  ❌ Cannot create notification with track_id=0: {e}")
                db.session.rollback()
                
        except Exception as e:
            print(f"  ❌ Notification test failed: {e}")

def main():
    """Main check function"""
    
    print("🚀 Checking for remaining track_id constraints...")
    
    check_all_track_id_constraints()
    test_cash_claim_notification()
    
    print("\n🎯 Constraint Check Complete!")
    print("📝 If constraints found:")
    print("  🔧 Run constraint removal script again")
    print("📝 If no constraints:")
    print("  ✅ Check cash claim route logic")

if __name__ == "__main__":
    main()
