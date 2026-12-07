#!/usr/bin/env python3
"""
Intensive cash claim debugging
Test every step of cash claim process to find exact failure point
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def intensive_cash_claim_debug():
    """Debug every step of cash claim process"""
    
    print("🔍 INTENSIVE Cash Claim Debug...")
    
    with app.app_context():
        try:
            # Step 1: Check user data
            print("\n📋 Step 1: Checking user data...")
            result = db.session.execute(text("""
                SELECT id, username, badge, last_daily_claim, last_generation_time,
                       tinteraction_balance, fuel_balance, gas_balance, mccc_balance
                FROM user 
                WHERE id = 1
                LIMIT 1
            """))
            user = result.fetchone()
            
            if not user:
                print("  ❌ User not found")
                return
            
            (user_id, username, badge, last_daily, last_gen, 
             tia_balance, fuel_bal, gas_bal, mccc_bal) = user
            
            print(f"  ✅ User: {username} (ID: {user_id})")
            print(f"  🏆 Badge: {badge}")
            print(f"  💰 Balances: TIA={tia_balance}, FUEL={fuel_bal}, GAS={gas_bal}, MCCC={mccc_bal}")
            
            # Step 2: Check claim eligibility
            print("\n📋 Step 2: Checking claim eligibility...")
            from datetime import datetime, timedelta
            now = datetime.utcnow()
            
            # Daily claim check
            daily_cooldown = 86400  # 24 hours
            daily_can_claim = True
            if last_daily:
                daily_elapsed = (now - last_daily).total_seconds()
                daily_can_claim = daily_elapsed >= daily_cooldown
                print(f"  📅 Daily: {daily_elapsed}s elapsed, can_claim={daily_can_claim}")
            else:
                print(f"  📅 Daily: Never claimed, can_claim=True")
            
            # Generation claim check
            gen_cooldown = 259200  # 3 days
            gen_can_claim = True
            if last_gen:
                gen_elapsed = (now - last_gen).total_seconds()
                gen_can_claim = gen_elapsed >= gen_cooldown
                print(f"  🏭 Generation: {gen_elapsed}s elapsed, can_claim={gen_can_claim}")
            else:
                print(f"  🏭 Generation: Never claimed, can_claim=True")
            
            if not daily_can_claim and not gen_can_claim:
                print("  ⚠️  User cannot claim (both on cooldown)")
                return
            
            print(f"  ✅ User can claim: Daily={daily_can_claim}, Generation={gen_can_claim}")
            
            # Step 3: Test MusicChainLog creation
            print("\n📋 Step 3: Testing MusicChainLog creation...")
            try:
                from blockchain_models import MusicChainLog
                from datetime import timezone
                
                test_log = MusicChainLog(
                    user_id=user_id,
                    track_id=0,
                    fuel_delta=1.0,
                    gas_delta=1.0,
                    mccc_delta=1.0,
                    itc_delta=0.0,
                    reason='test_intensive_debug',
                    timestamp=datetime.now(timezone.utc)
                )
                
                db.session.add(test_log)
                db.session.commit()
                db.session.delete(test_log)
                db.session.commit()
                print("  ✅ MusicChainLog with track_id=0: SUCCESS")
                
            except Exception as e:
                print(f"  ❌ MusicChainLog creation FAILED: {e}")
                db.session.rollback()
                return
            
            # Step 4: Test Transaction creation
            print("\n📋 Step 4: Testing Transaction creation...")
            try:
                from blockchain_models import TransactionModel
                
                test_tx = TransactionModel(
                    from_user=user_id,
                    to_user=user_id,
                    track_id=0,
                    amount=1.0,
                    tx_type='test_intensive_debug',
                    timestamp=datetime.now(timezone.utc)
                )
                
                db.session.add(test_tx)
                db.session.commit()
                db.session.delete(test_tx)
                db.session.commit()
                print("  ✅ Transaction with track_id=0: SUCCESS")
                
            except Exception as e:
                print(f"  ❌ Transaction creation FAILED: {e}")
                db.session.rollback()
                return
            
            # Step 5: Test Notification creation
            print("\n📋 Step 5: Testing Notification creation...")
            try:
                test_notif = {
                    'user_id': user_id,
                    'track_id': 0,
                    'message': 'Test notification',
                    'message2': 'Test message 2',
                    'timestamp': datetime.now(timezone.utc),
                    'is_read': 0,
                    'notif_type': 'test_debug',
                    'group_key': None,
                    'count': 1
                }
                
                db.session.execute(text("""
                    INSERT INTO notifications (user_id, track_id, message, message2, timestamp, is_read, notif_type, group_key, count)
                    VALUES (:user_id, :track_id, :message, :message2, :timestamp, :is_read, :notif_type, :group_key, :count)
                """), test_notif)
                db.session.commit()
                
                # Clean up test notification
                db.session.execute(text("DELETE FROM notifications WHERE notif_type = 'test_debug'"))
                db.session.commit()
                print("  ✅ Notification with track_id=0: SUCCESS")
                
            except Exception as e:
                print(f"  ❌ Notification creation FAILED: {e}")
                db.session.rollback()
                return
            
            # Step 6: Check actual cash claim route
            print("\n📋 Step 6: Checking cash claim route logic...")
            
            # Find the cash claim function
            import inspect
            cash_claim_func = None
            for name, obj in inspect.getmembers(sys.modules[__name__]):
                if name == 'cash_claim':
                    cash_claim_func = obj
                    break
            
            if not cash_claim_func:
                # Try to get from app module
                from app import cash_claim
                cash_claim_func = cash_claim
            
            if cash_claim_func:
                print("  ✅ Cash claim function found")
                print(f"  📋 Function signature: {inspect.signature(cash_claim_func)}")
            else:
                print("  ❌ Cash claim function NOT found")
            
            print("\n🎯 All intensive tests completed!")
            
        except Exception as e:
            print(f"  ❌ Intensive debug failed: {e}")
            import traceback
            traceback.print_exc()

def check_all_constraints_one_more_time():
    """One final comprehensive constraint check"""
    
    print("\n🔍 FINAL Constraint Check...")
    
    with app.app_context():
        try:
            # Get ALL constraints that reference track table
            result = db.session.execute(text("""
                SELECT TABLE_NAME, COLUMN_NAME, CONSTRAINT_NAME, REFERENCED_TABLE_NAME,
                       DELETE_RULE
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
                WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                AND REFERENCED_TABLE_NAME = 'track'
                ORDER BY TABLE_NAME, CONSTRAINT_NAME
            """))
            constraints = result.fetchall()
            
            if constraints:
                print(f"  📋 Found {len(constraints)} track reference constraints:")
                for table_name, column_name, constraint_name, ref_table, delete_rule in constraints:
                    print(f"    📋 {table_name}.{column_name} -> {ref_table} ({constraint_name}) DELETE={delete_rule}")
                    
                print(f"\n  🔧 These are the REMAINING constraints causing issues!")
            else:
                print("  ✅ NO track reference constraints found!")
                
        except Exception as e:
            print(f"  ❌ Final constraint check failed: {e}")

def main():
    """Main intensive debug function"""
    
    print("🚀 INTENSIVE Cash Claim Debug...")
    
    intensive_cash_claim_debug()
    check_all_constraints_one_more_time()
    
    print("\n🎯 INTENSIVE Debug Complete!")
    print("📝 This should identify EXACTLY what's failing in cash claim")

if __name__ == "__main__":
    main()
