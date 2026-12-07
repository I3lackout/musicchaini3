#!/usr/bin/env python3
"""
Simple setup for MusicChain user ID 2 (avoids datetime issues)
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import MusicChain, User
from sqlalchemy import text
from datetime import datetime
import traceback
from werkzeug.security import generate_password_hash

def setup_musicchain_user_simple():
    """Simple setup for MusicChain user ID 2"""
    
    print("🚀 Starting simple MusicChain user ID 2 setup...")
    
    with app.app_context():
        try:
            # Check if user ID 2 exists
            user = db.session.query(User).filter_by(id=2).first()
            
            if user:
                print(f"✅ User ID 2 found: {user.username}")
            else:
                print("❌ User ID 2 not found!")
                return False
            
            # Update user with MusicChain system permissions using raw SQL
            print("📝 Updating MusicChain user permissions...")
            
            db.session.execute(text("""
                UPDATE user 
                SET 
                    username = 'MusicChain',
                    email = 'system@musicchain.io',
                    is_admin = 1,
                    is_active = 1,
                    is_verified = 1,
                    badge = 'Diamond',
                    tier = 'Diamond',
                    me3r_flag = 'MUSICCHAIN',
                    role = 'musicchain_system'
                WHERE id = 2
            """))
            
            # Give system-level balances
            print("💰 Setting system-level balances...")
            
            balance_updates = [
                ("mccc_balance", 50000.0),
                ("fuel_balance", 25000.0),
                ("gas_balance", 15000.0),
                ("itc_balance", 5000.0),
                ("pinter", 10000.0),
                ("track_interactions", 5000.0)
            ]
            
            for field, value in balance_updates:
                try:
                    db.session.execute(text(f"UPDATE user SET {field} = :value WHERE id = 2"), {"value": value})
                    print(f"  ✅ Set {field}: {value}")
                except Exception as e:
                    print(f"  ⚠️  Could not update {field}: {e}")
            
            # Connect to MusicChain record
            print("💼 Connecting to MusicChain system...")
            
            try:
                db.session.execute(text("""
                    UPDATE musicchain 
                    SET 
                        system_user_id = 2,
                        musicchain_user_id = 2,
                        notes = 'Connected to MusicChain system user ID 2'
                    WHERE id = 1
                """))
                print("  ✅ Connected to MusicChain record")
            except Exception as e:
                print(f"  ⚠️  Could not connect to MusicChain: {e}")
            
            db.session.commit()
            
            # Refresh and verify
            db.session.refresh(user)
            
            print(f"\n📊 Updated MusicChain User:")
            print(f"  - ID: {user.id}")
            print(f"  - Username: {user.username}")
            print(f"  - Email: {user.email}")
            print(f"  - Admin: {user.is_admin}")
            print(f"  - ME3R Flag: {getattr(user, 'me3r_flag', 'Not set')}")
            print(f"  - Role: {getattr(user, 'role', 'Not set')}")
            print(f"  - Badge: {user.badge}")
            print(f"  - Tier: {user.tier}")
            print(f"  - McCC Balance: {getattr(user, 'mccc_balance', 'Not set')}")
            print(f"  - ITC Balance: {getattr(user, 'itc_balance', 'Not set')}")
            
            print("\n🎉 MusicChain user setup completed successfully!")
            print("💡 User ID 2 is now the MusicChain system user!")
            print("💼 Connected to MusicChain with system-level permissions!")
            print("🔐 Ready to manage the entire MusicChain ecosystem!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error setting up MusicChain user: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting simple MusicChain user setup...")
    
    # Setup MusicChain user
    success = setup_musicchain_user_simple()
    
    if success:
        print("\n✅ All operations completed successfully!")
    else:
        print("\n❌ Setup failed!")

if __name__ == "__main__":
    main()
