#!/usr/bin/env python3
"""
Diagnose and fix cash/claim route timestamp issues
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta
from extensions import db
from blockchain_models import User

def check_user_timestamps():
    """Check user timestamp fields that affect claim calculations"""
    
    print("🔍 Checking user timestamp fields...")
    
    # Get current user (or first user for testing)
    user = User.query.first()
    
    if not user:
        print("❌ No users found in database")
        return
    
    print(f"👤 User ID: {user.id}")
    print(f"   Username: {user.username}")
    
    # Check relevant timestamp fields
    timestamp_fields = [
        'last_claim_time',
        'last_generation_time', 
        'last_daily_claim',
        'last_mccc_generation',
        'last_pinteraction_generation',
        'last_tinteraction_generation',
        'created_at',
        'updated_at'
    ]
    
    now = datetime.utcnow()
    print(f"\n📅 Current UTC time: {now}")
    
    for field in timestamp_fields:
        if hasattr(user, field):
            value = getattr(user, field)
            if value:
                if isinstance(value, str):
                    try:
                        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
                    except:
                        pass
                
                if isinstance(value, datetime):
                    diff = now - value
                    print(f"   ✅ {field}: {value} ({diff.total_seconds():.0f}s ago)")
                else:
                    print(f"   ⚠️  {field}: {value} (invalid format)")
            else:
                print(f"   ❌ {field}: NULL")

def check_claim_calculations():
    """Test the claim time calculations"""
    
    print("\n🧮 Testing claim time calculations...")
    
    user = User.query.first()
    if not user:
        return
    
    now = datetime.utcnow()
    CLAIM_COOLDOWN = timedelta(hours=24)
    GENERATION_INTERVAL = timedelta(days=3)
    
    # Daily claim calculation
    if user.last_daily_claim:
        seconds_left = ((user.last_daily_claim + CLAIM_COOLDOWN) - now).total_seconds()
        minutes_left = int(seconds_left // 60)
        print(f"📊 Daily Claim: {minutes_left} minutes left")
        
        if seconds_left < 0:
            print(f"   ⚠️  NEGATIVE TIME! Last claim: {user.last_daily_claim}")
            print(f"   🔧 Should be available now!")
    
    # Generation calculation  
    if user.last_generation_time:
        seconds_left = ((user.last_generation_time + GENERATION_INTERVAL) - now).total_seconds()
        hours_left = int(seconds_left // 3600)
        print(f"📊 3-Day Generation: {hours_left} hours left")
        
        if seconds_left < 0:
            print(f"   ⚠️  NEGATIVE TIME! Last generation: {user.last_generation_time}")
            print(f"   🔧 Should be available now!")

def fix_timestamp_issues():
    """Fix common timestamp issues"""
    
    print("\n🔧 Fixing timestamp issues...")
    
    user = User.query.first()
    if not user:
        return
    
    now = datetime.utcnow()
    CLAIM_COOLDOWN = timedelta(hours=24)
    GENERATION_INTERVAL = timedelta(days=3)
    
    fixes_applied = []
    
    # Fix daily claim timestamp
    if user.last_daily_claim:
        time_since_claim = now - user.last_daily_claim
        if time_since_claim > CLAIM_COOLDOWN:
            print("   🔄 Resetting last_daily_claim (cooldown expired)")
            user.last_daily_claim = now - CLAIM_COOLDOWN - timedelta(minutes=1)
            fixes_applied.append("daily_claim")
    
    # Fix generation timestamp
    if user.last_generation_time:
        time_since_gen = now - user.last_generation_time
        if time_since_gen > GENERATION_INTERVAL:
            print("   🔄 Resetting last_generation_time (interval expired)")
            user.last_generation_time = now - GENERATION_INTERVAL - timedelta(hours=1)
            fixes_applied.append("generation")
    
    # Fix NULL timestamps
    if not user.last_daily_claim:
        print("   🔄 Setting initial last_daily_claim")
        user.last_daily_claim = now - CLAIM_COOLDOWN - timedelta(minutes=1)
        fixes_applied.append("daily_claim_init")
    
    if not user.last_generation_time:
        print("   🔄 Setting initial last_generation_time")
        user.last_generation_time = now - GENERATION_INTERVAL - timedelta(hours=1)
        fixes_applied.append("generation_init")
    
    if fixes_applied:
        try:
            db.session.commit()
            print(f"✅ Applied fixes: {', '.join(fixes_applied)}")
        except Exception as e:
            print(f"❌ Failed to apply fixes: {e}")
            db.session.rollback()
    else:
        print("ℹ️  No fixes needed")

def check_blockchain_errors():
    """Check for blockchain commit errors"""
    
    print("\n🔍 Checking for blockchain issues...")
    
    # Check if blockchain instance exists
    try:
        from blockchain_instance import blockchain
        print("✅ Blockchain instance found")
        
        # Check pending transactions
        if hasattr(blockchain, 'pending_transactions'):
            pending_count = len(blockchain.pending_transactions)
            print(f"📦 Pending transactions: {pending_count}")
        
        # Check chain length
        if hasattr(blockchain, 'chain'):
            chain_length = len(blockchain.chain)
            print(f"⛓️  Chain length: {chain_length}")
            
    except Exception as e:
        print(f"❌ Blockchain issue: {e}")

if __name__ == "__main__":
    print("🚀 Starting cash/claim route diagnosis...")
    
    try:
        from app import app
        with app.app_context():
            check_user_timestamps()
            check_claim_calculations()
            fix_timestamp_issues()
            check_blockchain_errors()
            
            print("\n🎯 Diagnosis complete!")
            
    except Exception as e:
        print(f"❌ Critical error: {e}")
