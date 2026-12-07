#!/usr/bin/env python3
"""
Update existing user ID 1 to be I3LACKOUT with admin privileges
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

def update_existing_admin():
    """Update existing user ID 1 to be I3LACKOUT with admin privileges"""
    
    print("👑 Updating existing user to I3LACKOUT admin...")
    
    with app.app_context():
        try:
            # Check if user ID 1 exists
            user = db.session.query(User).filter_by(id=1).first()
            
            if user:
                print(f"✅ User ID 1 found: {user.username}")
                print(f"   Current email: {user.email}")
                print(f"   Current admin status: {getattr(user, 'is_admin', 'Not set')}")
            else:
                print("❌ User ID 1 not found!")
                return None
            
            # Update user using raw SQL to avoid ORM issues
            print("🔧 Updating user to I3LACKOUT with admin privileges...")
            
            db.session.execute(text("""
                UPDATE user 
                SET 
                    username = 'I3LACKOUT',
                    email = 'i3lackout@musicchain.io',
                    is_admin = 1,
                    is_active = 1,
                    is_verified = 1,
                    is_moderator = 1,
                    is_creator = 1,
                    is_premium = 1,
                    me3r_flag = 'ADMIN',
                    role = 'administrator',
                    badge = 'Diamond',
                    tier = 'Diamond',
                    updated_at = datetime('now')
                WHERE id = 1
            """))
            
            db.session.commit()
            print("✅ User updated to I3LACKOUT with admin privileges")
            
            # Refresh the user object
            db.session.refresh(user)
            print(f"📊 Updated user:")
            print(f"  - Username: {user.username}")
            print(f"  - Email: {user.email}")
            print(f"  - Is Admin: {user.is_admin}")
            print(f"  - Badge: {user.badge}")
            print(f"  - Tier: {user.tier}")
            
            return user
            
        except Exception as e:
            print(f"❌ Error updating admin user: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def update_admin_balances():
    """Update admin user balances"""
    
    print("\n💰 Updating admin user balances...")
    
    with app.app_context():
        try:
            # Get admin user
            admin_user = db.session.query(User).filter_by(id=1).first()
            if not admin_user:
                print("❌ Admin user not found!")
                return False
            
            # Give admin user substantial balances for testing
            print("📝 Setting admin balances...")
            
            # Update balances using raw SQL
            balance_updates = {
                'mccc_balance': 10000.0,
                'fuel_balance': 5000.0,
                'gas_balance': 2500.0,
                'itc_balance': 1000.0,
                'pinter': 1000.0,
                'track_interactions': 500.0,
                'total_listening_time': 86400.0,
                'total_received_playtime': 43200.0,
                'total_earned_mccc': 5000.0,
                'total_spent_mccc': 1000.0
            }
            
            for field, value in balance_updates.items():
                try:
                    db.session.execute(text(f"""
                        UPDATE user 
                        SET {field} = :value 
                        WHERE id = 1
                    """), {"value": value})
                    print(f"  ✅ Set {field}: {value}")
                except Exception as update_error:
                    print(f"  ⚠️  Could not update {field}: {update_error}")
            
            db.session.commit()
            print("✅ Admin balances updated")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating admin balances: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def connect_to_musicchain():
    """Connect admin user to MusicChain"""
    
    print("\n💼 Connecting to MusicChain...")
    
    with app.app_context():
        try:
            # Get MusicChain record
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            print(f"📊 MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            # Update MusicChain to link to admin user
            try:
                db.session.execute(text("""
                    UPDATE musicchain 
                    SET 
                        primary_user_id = 1,
                        admin_user_id = 1,
                        trade_account_user_id = 1,
                        notes = 'Connected to admin user I3LACKOUT',
                        last_updated = datetime('now')
                    WHERE id = 1
                """))
                print("✅ MusicChain linked to admin user")
            except Exception as link_error:
                print(f"⚠️  Could not link MusicChain: {link_error}")
            
            db.session.commit()
            
            return True
            
        except Exception as e:
            print(f"❌ Error connecting to MusicChain: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_admin_setup():
    """Verify the admin setup"""
    
    print("\n🔍 Verifying admin setup...")
    
    with app.app_context():
        try:
            # Check admin user
            admin_user = db.session.query(User).filter_by(id=1).first()
            if admin_user:
                print("✅ Admin user found:")
                print(f"  - ID: {admin_user.id}")
                print(f"  - Username: {admin_user.username}")
                print(f"  - Email: {admin_user.email}")
                print(f"  - Is Admin: {admin_user.is_admin}")
                print(f"  - Badge: {admin_user.badge}")
                print(f"  - Tier: {admin_user.tier}")
                print(f"  - ME3R Flag: {getattr(admin_user, 'me3r_flag', 'Not set')}")
                print(f"  - McCC Balance: {getattr(admin_user, 'mccc_balance', 'Not set')}")
                print(f"  - ITC Balance: {getattr(admin_user, 'itc_balance', 'Not set')}")
            
            # Check MusicChain connection
            musicchain = db.session.query(MusicChain).first()
            if musicchain:
                print("\n✅ MusicChain record found:")
                print(f"  - ID: {musicchain.id}")
                print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
                print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            print("\n🎉 Admin setup verification completed!")
            
        except Exception as e:
            print(f"❌ Error during verification: {e}")
            traceback.print_exc()

def main():
    """Main function"""
    
    print("🚀 Starting existing admin user update...")
    
    # Update existing admin user
    admin_user = update_existing_admin()
    
    if admin_user:
        # Update balances
        balances_updated = update_admin_balances()
        
        # Connect to MusicChain
        connected = connect_to_musicchain()
        
        # Verify setup
        verify_admin_setup()
        
        if balances_updated and connected:
            print("\n🎉 Admin user setup completed successfully!")
            print("💡 User ID 1 is now I3LACKOUT with admin privileges!")
            print("💼 Connected to MusicChain trade account!")
            print("🔐 Ready to manage the blockchain!")
        else:
            print("\n⚠️  Some issues occurred. Check the logs above.")
    else:
        print("\n❌ Failed to update admin user!")

if __name__ == "__main__":
    main()
