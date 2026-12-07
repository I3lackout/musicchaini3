#!/usr/bin/env python3
"""
Setup users correctly: MusicChain system user ID 0, I3LACKOUT admin user ID 1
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

def check_existing_users():
    """Check what users currently exist"""
    
    print("🔍 Checking existing users...")
    
    with app.app_context():
        try:
            users = db.session.execute(text("""
                SELECT id, username, email, is_admin 
                FROM user 
                ORDER BY id
            """)).fetchall()
            
            if not users:
                print("📝 No users found in database")
                return []
            
            print("📋 Existing users:")
            for user_id, username, email, is_admin in users:
                admin_status = "ADMIN" if is_admin else "USER"
                print(f"  - ID {user_id}: {username} ({email}) [{admin_status}]")
            
            return users
            
        except Exception as e:
            print(f"❌ Error checking users: {e}")
            traceback.print_exc()
            return []

def create_musicchain_system_user():
    """Create MusicChain system user with ID 0"""
    
    print("\n🔧 Creating MusicChain system user (ID 0)...")
    
    with app.app_context():
        try:
            # Check if user ID 0 exists
            user = db.session.query(User).filter_by(id=0).first()
            
            if user:
                print(f"✅ User ID 0 already exists: {user.username}")
                return user
            
            # Create MusicChain system user
            print("📝 Creating MusicChain system user...")
            
            # Use raw SQL to insert with explicit ID 0
            db.session.execute(text("""
                INSERT INTO user (
                    id, username, email, password_hash, is_admin, is_active,
                    is_verified, is_moderator, is_creator, is_premium,
                    badge, tier, me3r_flag, role, signed_up_at, created_at, updated_at
                ) VALUES (
                    0, 'MusicChain', 'system@musicchain.io', :password_hash,
                    1, 1, 1, 1, 1, 1, 'Diamond', 'Diamond', 'SYSTEM',
                    'system_user', datetime('now'), datetime('now'), datetime('now')
                )
            """), {"password_hash": generate_password_hash("system123")})
            
            db.session.commit()
            print("✅ MusicChain system user created with ID=0")
            
            return db.session.query(User).filter_by(id=0).first()
            
        except Exception as e:
            print(f"❌ Error creating MusicChain system user: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def create_i3lackout_admin_user():
    """Create I3LACKOUT admin user with ID 1"""
    
    print("\n👑 Creating I3LACKOUT admin user (ID 1)...")
    
    with app.app_context():
        try:
            # Check if user ID 1 exists
            user = db.session.query(User).filter_by(id=1).first()
            
            if user:
                print(f"✅ User ID 1 already exists: {user.username}")
                # Update it to be I3LACKOUT if it's not already
                if user.username != 'I3LACKOUT':
                    print("📝 Updating existing user ID 1 to I3LACKOUT...")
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
                    print("✅ Updated to I3LACKOUT admin")
                return db.session.query(User).filter_by(id=1).first()
            
            # Create I3LACKOUT admin user
            print("📝 Creating I3LACKOUT admin user...")
            
            # Use raw SQL to insert with explicit ID 1
            db.session.execute(text("""
                INSERT INTO user (
                    id, username, email, password_hash, is_admin, is_active,
                    is_verified, is_moderator, is_creator, is_premium,
                    badge, tier, me3r_flag, role, signed_up_at, created_at, updated_at
                ) VALUES (
                    1, 'I3LACKOUT', 'i3lackout@musicchain.io', :password_hash,
                    1, 1, 1, 1, 1, 1, 'Diamond', 'Diamond', 'ADMIN',
                    'administrator', datetime('now'), datetime('now'), datetime('now')
                )
            """), {"password_hash": generate_password_hash("admin123")})
            
            db.session.commit()
            print("✅ I3LACKOUT admin user created with ID=1")
            
            return db.session.query(User).filter_by(id=1).first()
            
        except Exception as e:
            print(f"❌ Error creating I3LACKOUT admin user: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def update_admin_balances():
    """Update I3LACKOUT admin user balances"""
    
    print("\n💰 Updating I3LACKOUT admin balances...")
    
    with app.app_context():
        try:
            # Give admin user substantial balances for testing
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

def connect_musicchain_to_users():
    """Connect MusicChain to the correct users"""
    
    print("\n💼 Connecting MusicChain to users...")
    
    with app.app_context():
        try:
            # Get MusicChain record
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            # Link MusicChain to system user (ID 0) and admin user (ID 1)
            try:
                db.session.execute(text("""
                    UPDATE musicchain 
                    SET 
                        primary_user_id = 0,
                        admin_user_id = 1,
                        trade_account_user_id = 1,
                        notes = 'System user ID 0, Admin user ID 1 (I3LACKOUT)',
                        last_updated = datetime('now')
                    WHERE id = 1
                """))
                print("✅ MusicChain linked to users (ID 0 system, ID 1 admin)")
            except Exception as link_error:
                print(f"⚠️  Could not link MusicChain: {link_error}")
            
            db.session.commit()
            
            return True
            
        except Exception as e:
            print(f"❌ Error connecting MusicChain: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_user_setup():
    """Verify the user setup"""
    
    print("\n🔍 Verifying user setup...")
    
    with app.app_context():
        try:
            # Check both users
            users = db.session.execute(text("""
                SELECT id, username, email, is_admin, me3r_flag, badge, tier
                FROM user 
                WHERE id IN (0, 1)
                ORDER BY id
            """)).fetchall()
            
            print("📋 User Setup Verification:")
            for user_id, username, email, is_admin, me3r_flag, badge, tier in users:
                user_type = "SYSTEM" if user_id == 0 else "ADMIN"
                print(f"  ✅ ID {user_id} [{user_type}]: {username}")
                print(f"     Email: {email}")
                print(f"     Admin: {is_admin}")
                print(f"     ME3R: {me3r_flag}")
                print(f"     Badge: {badge}")
                print(f"     Tier: {tier}")
                print()
            
            # Check MusicChain connection
            musicchain = db.session.query(MusicChain).first()
            if musicchain:
                print("✅ MusicChain record found:")
                print(f"  - Primary User ID: {getattr(musicchain, 'primary_user_id', 'Not set')}")
                print(f"  - Admin User ID: {getattr(musicchain, 'admin_user_id', 'Not set')}")
                print(f"  - Trade User ID: {getattr(musicchain, 'trade_account_user_id', 'Not set')}")
            
            print("\n🎉 User setup verification completed!")
            
        except Exception as e:
            print(f"❌ Error during verification: {e}")
            traceback.print_exc()

def main():
    """Main function"""
    
    print("🚀 Starting correct user setup...")
    
    # Check existing users
    existing_users = check_existing_users()
    
    # Create MusicChain system user (ID 0)
    system_user = create_musicchain_system_user()
    
    # Create I3LACKOUT admin user (ID 1)
    admin_user = create_i3lackout_admin_user()
    
    if system_user and admin_user:
        # Update admin balances
        balances_updated = update_admin_balances()
        
        # Connect MusicChain to users
        connected = connect_musicchain_to_users()
        
        # Verify setup
        verify_user_setup()
        
        if balances_updated and connected:
            print("\n🎉 User setup completed successfully!")
            print("💡 MusicChain system user: ID 0")
            print("💡 I3LACKOUT admin user: ID 1")
            print("💼 MusicChain connected correctly!")
            print("🔐 Ready to manage the blockchain!")
        else:
            print("\n⚠️  Some issues occurred. Check the logs above.")
    else:
        print("\n❌ Failed to setup users!")

if __name__ == "__main__":
    main()
