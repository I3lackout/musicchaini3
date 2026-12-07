#!/usr/bin/env python3
"""
Setup MusicChain user ID 2 with unique username handling
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
import traceback

def setup_musicchain_user_unique():
    """Setup MusicChain user ID 2 with unique username handling"""
    
    print("🚀 Starting MusicChain user ID 2 setup (unique username handling)...")
    
    with app.app_context():
        try:
            # Check existing MusicChain users
            print("🔍 Checking existing MusicChain users...")
            
            musicchain_users = db.session.execute(text("""
                SELECT id, username, email FROM user 
                WHERE username LIKE '%MusicChain%' OR email LIKE '%musicchain%'
                ORDER BY id
            """)).fetchall()
            
            print("📋 Found MusicChain-related users:")
            for user_id, username, email in musicchain_users:
                print(f"  - ID {user_id}: {username} ({email})")
            
            # Update user ID 2 with a unique username
            print("📝 Updating user ID 2...")
            
            # Use a unique username for ID 2
            update_sql = """
                UPDATE user 
                SET 
                    username = 'MusicChainSystem',
                    email = 'system@musicchain.io',
                    is_admin = 1,
                    is_active = 1,
                    is_verified = 1,
                    badge = 'Diamond',
                    tier = 'Diamond'
                WHERE id = 2
            """
            
            db.session.execute(text(update_sql))
            print("  ✅ Updated user ID 2 to 'MusicChainSystem'")
            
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
                musicchain_update = """
                    UPDATE musicchain 
                    SET 
                        system_user_id = 2,
                        musicchain_user_id = 2,
                        notes = 'Connected to MusicChain system user ID 2 (MusicChainSystem)'
                    WHERE id = 1
                """
                
                db.session.execute(text(musicchain_update))
                print("  ✅ Connected to MusicChain record")
            except Exception as e:
                print(f"  ⚠️  Could not connect to MusicChain: {e}")
            
            db.session.commit()
            
            # Verify the setup
            print("🔍 Verifying setup...")
            
            user_result = db.session.execute(text("""
                SELECT id, username, email, is_admin, badge, tier,
                       mccc_balance, itc_balance
                FROM user WHERE id = 2
            """)).fetchone()
            
            if user_result:
                print(f"\n📊 Updated MusicChain System User:")
                print(f"  - ID: {user_result[0]}")
                print(f"  - Username: {user_result[1]}")
                print(f"  - Email: {user_result[2]}")
                print(f"  - Admin: {user_result[3]}")
                print(f"  - Badge: {user_result[4]}")
                print(f"  - Tier: {user_result[5]}")
                print(f"  - McCC Balance: {user_result[6]}")
                print(f"  - ITC Balance: {user_result[7]}")
            
            print("\n🎉 MusicChain user setup completed successfully!")
            print("💡 User ID 2 is now 'MusicChainSystem'!")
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
    
    print("🚀 Starting MusicChain user setup (unique username handling)...")
    
    # Setup MusicChain user
    success = setup_musicchain_user_unique()
    
    if success:
        print("\n✅ All operations completed successfully!")
    else:
        print("\n❌ Setup failed!")

if __name__ == "__main__":
    main()
