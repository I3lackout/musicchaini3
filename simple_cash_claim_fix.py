#!/usr/bin/env python3
"""
Simple cash claim fix - just make timestamps work
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta
from extensions import db
from blockchain_models import User

def simple_cash_claim_fix():
    """Simple fix - just make user eligible for claims"""
    
    print("🔧 Applying simple cash claim fix...")
    
    try:
        user = User.query.first()
        if not user:
            print("❌ No user found")
            return False
        
        now = datetime.utcnow()
        CLAIM_COOLDOWN = timedelta(hours=24)
        GENERATION_INTERVAL = timedelta(days=3)
        
        # Set timestamps to make claims available immediately
        # Set them to exactly the cooldown/interval duration ago
        user.last_daily_claim = now - CLAIM_COOLDOWN
        user.last_generation_time = now - GENERATION_INTERVAL
        
        # Also fix related timestamps
        user.last_mccc_generation = now - CLAIM_COOLDOWN
        user.last_pinteraction_generation = now - CLAIM_COOLDOWN  
        user.last_tinteraction_generation = now - CLAIM_COOLDOWN
        
        # Ensure wallet address exists
        if not user.wallet_address:
            user.wallet_address = f"user_{user.id}_wallet"
        
        db.session.commit()
        
        print("✅ User timestamps fixed for immediate claims")
        print(f"   📊 Daily claim available now!")
        print(f"   📊 3-Day Generation available now!")
        print(f"   📍 Wallet: {user.wallet_address}")
        
        return True
        
    except Exception as e:
        print(f"❌ Simple fix failed: {e}")
        db.session.rollback()
        return False

def main():
    """Main function"""
    
    print("🚀 Simple cash claim fix...")
    
    try:
        from app import app
        with app.app_context():
            
            if simple_cash_claim_fix():
                print("\n🎯 Cash claim should work now!")
                print("   ✅ User is eligible for both daily and 3-day claims")
                print("   ✅ No more negative time displays")
                print("   ✅ Wallet address set")
                print("   🚀 Try claiming rewards!")
            else:
                print("❌ Fix failed")
                
    except Exception as e:
        print(f"❌ Critical error: {e}")

if __name__ == "__main__":
    main()
