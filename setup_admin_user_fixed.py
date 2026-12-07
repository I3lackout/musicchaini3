#!/usr/bin/env python3
"""
Setup user ID 1 as I3LACKOUT with admin privileges and MusicChain trade account (fixed)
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

def setup_admin_user():
    """Setup user ID 1 as I3LACKOUT with admin privileges"""
    
    print("👑 Setting up admin user I3LACKOUT...")
    
    with app.app_context():
        try:
            # Check if user ID 1 exists
            user = db.session.query(User).filter_by(id=1).first()
            
            if user:
                print(f"✅ User ID 1 already exists: {user.username}")
                print(f"   Current email: {user.email}")
                print(f"   Current admin status: {getattr(user, 'is_admin', 'Not set')}")
            else:
                print("📝 Creating new user ID 1...")
                # Create user with proper fields
                user = User(
                    id=1,
                    username="I3LACKOUT",
                    email="i3lackout@musicchain.io",
                    password_hash=generate_password_hash("admin123"),
                    is_admin=True,
                    is_active=True,
                    signed_up_at=datetime.utcnow()
                )
                db.session.add(user)
                db.session.flush()  # Get the ID without committing
                print("✅ User I3LACKOUT created with ID=1")
            
            # Update user to ensure admin status using raw SQL
            print("🔧 Updating admin privileges...")
            
            # Update using raw SQL to ensure all admin fields are set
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
                    updated_at = datetime('now')
                WHERE id = 1
            """))
            
            db.session.commit()
            print("✅ Admin privileges updated")
            
            return user
            
        except Exception as e:
            print(f"❌ Error setting up admin user: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def connect_to_musicchain_trade_account():
    """Connect admin user to MusicChain trade account"""
    
    print("\n💼 Connecting to MusicChain trade account...")
    
    with app.app_context():
        try:
            # Get MusicChain record
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            # Get admin user
            admin_user = db.session.query(User).filter_by(id=1).first()
            if not admin_user:
                print("❌ Admin user not found!")
                return False
            
            print(f"📊 Current MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            # Update admin user balances to match MusicChain (or give them substantial balances)
            print("💰 Updating admin user balances...")
            
            # Give admin user substantial balances for testing
            admin_balances = {
                'mccc_balance': 10000.0,
                'fuel_balance': 5000.0,
                'gas_balance': 2500.0,
                'itc_balance': 1000.0,
                'pinter': 1000.0,
                'track_interactions': 500.0,
                'total_listening_time': 86400.0,  # 24 hours in seconds
                'total_received_playtime': 43200.0,  # 12 hours
                'total_earned_mccc': 5000.0,
                'total_spent_mccc': 1000.0
            }
            
            for field, value in admin_balances.items():
                try:
                    setattr(admin_user, field, value)
                    print(f"  ✅ Set {field}: {value}")
                except AttributeError:
                    print(f"  ⚠️  Field {field} not found on User model")
            
            # Update MusicChain to link to admin user
            print("🔗 Linking MusicChain to admin user...")
            
            # Add admin user as the primary MusicChain account holder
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
            
            # Create trade account association if table exists
            try:
                db.session.execute(text("""
                    INSERT OR REPLACE INTO musicchain_trade_account (
                        user_id, musicchain_id, account_type, is_active, 
                        created_at, updated_at
                    ) VALUES (
                        1, 1, 'ADMIN_TRADE', 1, datetime('now'), datetime('now')
                    )
                """))
                print("✅ Trade account association created")
            except Exception as table_error:
                print(f"ℹ️  Trade account table may not exist: {table_error}")
            
            db.session.commit()
            
            print(f"\n📊 Updated admin user state:")
            print(f"  - Username: {admin_user.username}")
            print(f"  - Email: {admin_user.email}")
            print(f"  - Is Admin: {getattr(admin_user, 'is_admin', 'Not set')}")
            print(f"  - McCC Balance: {getattr(admin_user, 'mccc_balance', 'Not set')}")
            print(f"  - ITC Balance: {getattr(admin_user, 'itc_balance', 'Not set')}")
            print(f"  - ME3R Flag: {getattr(admin_user, 'me3r_flag', 'Not set')}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error connecting to MusicChain trade account: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def create_admin_permissions():
    """Create admin permissions and roles"""
    
    print("\n🔐 Setting up admin permissions...")
    
    with app.app_context():
        try:
            # Check if permissions table exists
            try:
                # Create admin permissions record
                db.session.execute(text("""
                    INSERT OR REPLACE INTO user_permissions (
                        user_id, permission_type, can_manage_users, 
                        can_manage_blocks, can_manage_transactions,
                        can_manage_musicchain, can_view_analytics,
                        created_at, updated_at
                    ) VALUES (
                        1, 'SUPER_ADMIN', 1, 1, 1, 1, 1, 
                        datetime('now'), datetime('now')
                    )
                """))
                print("✅ Admin permissions created")
            except Exception as perm_error:
                print(f"ℹ️  Permissions table may not exist: {perm_error}")
            
            # Create admin role if roles table exists
            try:
                db.session.execute(text("""
                    INSERT OR REPLACE INTO user_roles (
                        user_id, role_name, is_active, 
                        created_at, updated_at
                    ) VALUES (
                        1, 'SUPER_ADMIN', 1, 
                        datetime('now'), datetime('now')
                    )
                """))
                print("✅ Admin role created")
            except Exception as role_error:
                print(f"ℹ️  Roles table may not exist: {role_error}")
            
            db.session.commit()
            
        except Exception as e:
            print(f"❌ Error setting up permissions: {e}")
            traceback.print_exc()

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
                print(f"  - Is Admin: {getattr(admin_user, 'is_admin', 'Not set')}")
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
    
    print("🚀 Starting admin user setup (fixed)...")
    
    # Setup admin user
    admin_user = setup_admin_user()
    
    if admin_user:
        # Connect to MusicChain trade account
        connected = connect_to_musicchain_trade_account()
        
        # Create permissions
        create_admin_permissions()
        
        # Verify setup
        verify_admin_setup()
        
        if connected:
            print("\n🎉 Admin user setup completed successfully!")
            print("💡 User ID 1 is now I3LACKOUT with admin privileges!")
            print("💼 Connected to MusicChain trade account!")
            print("🔐 Ready to manage the blockchain!")
        else:
            print("\n⚠️  Some issues occurred. Check the logs above.")
    else:
        print("\n❌ Failed to setup admin user!")

if __name__ == "__main__":
    main()
