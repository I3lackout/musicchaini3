#!/usr/bin/env python3
"""
Debug script to test cash claim functionality
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, timedelta
from flask import Flask
from extensions import db
from blockchain_models import User

def debug_cash_claim():
    """Debug cash claim functionality"""
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    
    with app.app_context():
        # Check if the columns exist
        try:
            # Get a sample user
            user = User.query.first()
            if not user:
                print("❌ No users found in database")
                return
                
            print(f"✅ Found user: {user.username} (ID: {user.id})")
            
            # Check the critical fields
            print(f"📊 User last_daily_claim: {getattr(user, 'last_daily_claim', 'MISSING')}")
            print(f"📊 User last_generation_time: {getattr(user, 'last_generation_time', 'MISSING')}")
            
            # Test eligibility logic
            now = datetime.utcnow()
            CLAIM_COOLDOWN = timedelta(hours=24)
            GENERATION_INTERVAL = timedelta(days=3)
            
            print(f"⏰ Current time: {now}")
            
            # Daily claim eligibility
            last_daily = getattr(user, 'last_daily_claim', None)
            if last_daily is None:
                daily_eligible = True
                print("🎯 Daily claim: ELIGIBLE (never claimed)")
            else:
                time_since = now - last_daily
                daily_eligible = time_since >= CLAIM_COOLDOWN
                remaining = CLAIM_COOLDOWN - time_since if time_since < CLAIM_COOLDOWN else timedelta(0)
                print(f"🎯 Daily claim: {'ELIGIBLE' if daily_eligible else 'NOT ELIGIBLE'}")
                print(f"   Time since last claim: {time_since}")
                print(f"   Time remaining: {remaining}")
            
            # Generation eligibility
            last_gen = getattr(user, 'last_generation_time', None)
            if last_gen is None:
                gen_eligible = True
                print("🎯 3-Day Generation: ELIGIBLE (never generated)")
            else:
                time_since = now - last_gen
                gen_eligible = time_since >= GENERATION_INTERVAL
                remaining = GENERATION_INTERVAL - time_since if time_since < GENERATION_INTERVAL else timedelta(0)
                print(f"🎯 3-Day Generation: {'ELIGIBLE' if gen_eligible else 'NOT ELIGIBLE'}")
                print(f"   Time since last generation: {time_since}")
                print(f"   Time remaining: {remaining}")
                
            # Check user balances
            print(f"💰 McCC balance: {getattr(user, 'mccc_balance', 0)}")
            print(f"⛽ Fuel balance: {getattr(user, 'fuel_balance', 0)}")
            print(f"🔥 Gas balance: {getattr(user, 'gas_balance', 0)}")
            print(f"🤝 PIA balance: {getattr(user, 'pinteraction_balance', 0)}")
            print(f"🤝 TIA balance: {getattr(user, 'tinteraction_balance', 0)}")
            
            # Check claim counters
            print(f"📈 Count one day: {getattr(user, 'count_one_day', 0)}")
            print(f"📈 Count three days: {getattr(user, 'count_three_days', 0)}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    debug_cash_claim()
