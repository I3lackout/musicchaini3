#!/usr/bin/env python3
"""
Test the cash claim logic directly
"""
from datetime import datetime, timedelta

def test_eligibility_logic():
    """Test the exact logic used in the cash claim route"""
    
    # Constants from app.py
    CLAIM_COOLDOWN_LOCAL = timedelta(hours=24)
    GENERATION_INTERVAL_LOCAL = timedelta(days=3)
    
    # Simulate a user with NULL timestamps (like in database)
    class MockUser:
        def __init__(self):
            self.last_daily_claim = None
            self.last_generation_time = None
            self.count_one_day = 0
            self.count_three_days = 0
    
    user = MockUser()
    now = datetime.utcnow()
    
    print(f"⏰ Current time: {now}")
    print(f"👤 User last_daily_claim: {user.last_daily_claim}")
    print(f"👤 User last_generation_time: {user.last_generation_time}")
    
    # Exact logic from app.py lines 32750-32751
    daily_claimed = (now - (user.last_daily_claim or datetime.min)) >= CLAIM_COOLDOWN_LOCAL
    gen_claimed = (now - (user.last_generation_time or datetime.min)) >= GENERATION_INTERVAL_LOCAL
    
    print(f"\n🎯 Daily claim eligible: {daily_claimed}")
    print(f"🎯 Generation eligible: {gen_claimed}")
    
    if daily_claimed:
        time_diff = now - datetime.min
        print(f"   Time since datetime.min: {time_diff}")
        print(f"   Cooldown required: {CLAIM_COOLDOWN_LOCAL}")
        print(f"   Comparison: {time_diff} >= {CLAIM_COOLDOWN_LOCAL} = {time_diff >= CLAIM_COOLDOWN_LOCAL}")
    
    if gen_claimed:
        time_diff = now - datetime.min  
        print(f"   Time since datetime.min: {time_diff}")
        print(f"   Generation interval required: {GENERATION_INTERVAL_LOCAL}")
        print(f"   Comparison: {time_diff} >= {GENERATION_INTERVAL_LOCAL} = {time_diff >= GENERATION_INTERVAL_LOCAL}")
    
    # Test what happens after first claim
    print(f"\n--- After first claim ---")
    user.last_daily_claim = now
    user.last_generation_time = now
    user.count_one_day = 1
    user.count_three_days = 1
    
    # Check eligibility immediately after claim
    daily_claimed_after = (now - (user.last_daily_claim or datetime.min)) >= CLAIM_COOLDOWN_LOCAL
    gen_claimed_after = (now - (user.last_generation_time or datetime.min)) >= GENERATION_INTERVAL_LOCAL
    
    print(f"🎯 Daily claim eligible immediately after: {daily_claimed_after}")
    print(f"🎯 Generation eligible immediately after: {gen_claimed_after}")
    
    # Check eligibility after 25 hours (should be eligible for daily, not for generation)
    future_time = now + timedelta(hours=25)
    daily_claimed_25h = (future_time - (user.last_daily_claim or datetime.min)) >= CLAIM_COOLDOWN_LOCAL
    gen_claimed_25h = (future_time - (user.last_generation_time or datetime.min)) >= GENERATION_INTERVAL_LOCAL
    
    print(f"\n--- After 25 hours ---")
    print(f"🎯 Daily claim eligible: {daily_claimed_25h}")
    print(f"🎯 Generation eligible: {gen_claimed_25h}")
    
    # Check eligibility after 4 days (should be eligible for both)
    future_time_4d = now + timedelta(days=4)
    daily_claimed_4d = (future_time_4d - (user.last_daily_claim or datetime.min)) >= CLAIM_COOLDOWN_LOCAL
    gen_claimed_4d = (future_time_4d - (user.last_generation_time or datetime.min)) >= GENERATION_INTERVAL_LOCAL
    
    print(f"\n--- After 4 days ---")
    print(f"🎯 Daily claim eligible: {daily_claimed_4d}")
    print(f"🎯 Generation eligible: {gen_claimed_4d}")

if __name__ == "__main__":
    test_eligibility_logic()
