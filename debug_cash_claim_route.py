#!/usr/bin/env python3
"""
Debug cash claim route specifically
Test the cash claim functionality
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def test_cash_claim_debug():
    """Test cash claim route specifically"""
    
    print("🔍 Testing cash claim route...")
    
    with app.app_context():
        try:
            # Check if user exists and has proper data
            result = db.session.execute(text("""
                SELECT id, username, badge, last_daily_claim, last_generation_time,
                       tinteraction_balance, fuel_balance, gas_balance, mccc_balance
                FROM user 
                WHERE id = 1
                LIMIT 1
            """))
            user = result.fetchone()
            
            if user:
                (user_id, username, badge, last_daily, last_gen, 
                 tia_balance, fuel_bal, gas_bal, mccc_bal) = user
                
                print(f"  📋 User: ID={user_id}, Username={username}")
                print(f"  🏆 Badge: {badge}")
                print(f"  ⏰ Last Daily: {last_daily}")
                print(f"  ⏰ Last Generation: {last_gen}")
                print(f"  💰 Balances: TIA={tia_balance}, FUEL={fuel_bal}, GAS={gas_bal}, MCCC={mccc_bal}")
                
                # Check if user can claim
                from datetime import datetime, timedelta
                now = datetime.utcnow()
                
                # Daily claim check
                daily_cooldown = 86400  # 24 hours
                if last_daily:
                    daily_elapsed = (now - last_daily).total_seconds()
                    daily_can_claim = daily_elapsed >= daily_cooldown
                    print(f"  📅 Daily: {daily_elapsed}s elapsed, can_claim={daily_can_claim}")
                else:
                    daily_can_claim = True
                    print(f"  📅 Daily: Never claimed, can_claim=True")
                
                # Generation claim check (3 days)
                gen_cooldown = 259200  # 3 days
                if last_gen:
                    gen_elapsed = (now - last_gen).total_seconds()
                    gen_can_claim = gen_elapsed >= gen_cooldown
                    print(f"  🏭 Generation: {gen_elapsed}s elapsed, can_claim={gen_can_claim}")
                else:
                    gen_can_claim = True
                    print(f"  🏭 Generation: Never claimed, can_claim=True")
                
                print(f"  🎯 Summary: Daily={daily_can_claim}, Generation={gen_can_claim}")
                
                # Test cash claim logic
                if daily_can_claim or gen_can_claim:
                    print("  ✅ User should be able to claim")
                    
                    # Test MusicChainLog insertion with track_id=0
                    from blockchain_models import MusicChainLog
                    from datetime import timezone
                    
                    test_log = MusicChainLog(
                        user_id=user_id,
                        track_id=0,  # This should work after constraint fixes
                        fuel_delta=1.0,
                        gas_delta=1.0,
                        mccc_delta=1.0,
                        itc_delta=0.0,
                        reason='test_cash_claim',
                        timestamp=datetime.now(timezone.utc)
                    )
                    
                    db.session.add(test_log)
                    db.session.commit()
                    db.session.delete(test_log)
                    db.session.commit()
                    print("  ✅ MusicChainLog with track_id=0 works")
                    
                else:
                    print("  ⚠️  User cannot claim (cooldown)")
                    
            else:
                print("  ❌ User not found")
                
        except Exception as e:
            print(f"  ❌ Cash claim test failed: {e}")
            import traceback
            traceback.print_exc()

def check_cash_route_exists():
    """Check if cash claim route is properly registered"""
    
    print("\n🔍 Checking cash claim route...")
    
    with app.app_context():
        try:
            from flask import current_app
            
            # List all routes
            routes = []
            for rule in current_app.url_map.iter_rules():
                routes.append(rule.rule)
            
            # Check for cash routes
            cash_routes = [r for r in routes if 'cash' in r]
            print(f"  📋 Cash routes found: {cash_routes}")
            
            # Check specific routes
            if '/cash/' in routes:
                print("  ✅ Main cash route registered")
            else:
                print("  ❌ Main cash route NOT registered")
                
            if '/cash/claim' in routes:
                print("  ✅ Cash claim route registered")
            else:
                print("  ❌ Cash claim route NOT registered")
                
            if '/cash/exchange' in routes:
                print("  ✅ Cash exchange route registered")
            else:
                print("  ❌ Cash exchange route NOT registered")
                
        except Exception as e:
            print(f"  ❌ Route check failed: {e}")

def main():
    """Main debug function"""
    
    print("🚀 Debugging cash claim route...")
    
    check_cash_route_exists()
    test_cash_claim_debug()
    
    print("\n🎯 Cash Claim Debug Complete!")
    print("📝 Common cash claim issues:")
    print("  ❌ User cooldown not elapsed")
    print("  ❌ Foreign key constraints (should be fixed)")
    print("  ❌ Route not registered")
    print("  ❌ Database connection issues")

if __name__ == "__main__":
    main()
