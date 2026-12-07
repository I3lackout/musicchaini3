#!/usr/bin/env python3
"""
Setup MusicChain user ID 2 with proper permissions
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

def check_musicchain_user():
    """Check current MusicChain user (ID 2)"""
    
    print("🔍 Checking MusicChain user ID 2...")
    
    with app.app_context():
        try:
            user = db.session.query(User).filter_by(id=2).first()
            
            if user:
                print(f"✅ User ID 2 found: {user.username}")
                print(f"   Email: {user.email}")
                print(f"   Admin: {getattr(user, 'is_admin', 'Not set')}")
                print(f"   ME3R Flag: {getattr(user, 'me3r_flag', 'Not set')}")
                print(f"   Badge: {getattr(user, 'badge', 'Not set')}")
                print(f"   Tier: {getattr(user, 'tier', 'Not set')}")
                return user
            else:
                print("❌ User ID 2 not found!")
                return None
                
        except Exception as e:
            print(f"❌ Error checking user: {e}")
            traceback.print_exc()
            return None

def setup_musicchain_permissions():
    """Setup MusicChain user with proper permissions"""
    
    print("\n👑 Setting up MusicChain user permissions...")
    
    with app.app_context():
        try:
            # Update user ID 2 to be MusicChain system user
            print("📝 Updating MusicChain user...")
            
            db.session.execute(text("""
                UPDATE user 
                SET 
                    username = 'MusicChain',
                    email = 'system@musicchain.io',
                    is_admin = 1,
                    is_active = 1,
                    is_verified = 1,
                    is_moderator = 1,
                    is_creator = 1,
                    is_premium = 1,
                    me3r_flag = 'MUSICCHAIN',
                    role = 'musicchain_system',
                    badge = 'Diamond',
                    tier = 'Diamond',
                    updated_at = datetime('now')
                WHERE id = 2
            """))
            
            db.session.commit()
            print("✅ MusicChain user permissions updated")
            
            # Refresh user object
            user = db.session.query(User).filter_by(id=2).first()
            
            print(f"\n📊 Updated MusicChain User:")
            print(f"  - Username: {user.username}")
            print(f"  - Email: {user.email}")
            print(f"  - Admin: {user.is_admin}")
            print(f"  - ME3R Flag: {getattr(user, 'me3r_flag', 'Not set')}")
            print(f"  - Role: {getattr(user, 'role', 'Not set')}")
            print(f"  - Badge: {user.badge}")
            print(f"  - Tier: {user.tier}")
            
            return user
            
        except Exception as e:
            print(f"❌ Error updating permissions: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def give_musicchain_balances():
    """Give MusicChain user substantial balances"""
    
    print("\n💰 Giving MusicChain user balances...")
    
    with app.app_context():
        try:
            # Give MusicChain user system-level balances
            balance_updates = {
                'mccc_balance': 50000.0,  # System-level McCC
                'fuel_balance': 25000.0,  # System-level Fuel
                'gas_balance': 15000.0,   # System-level Gas
                'itc_balance': 5000.0,   # System-level ITC
                'pinter': 10000.0,     # Platform interactions
                'track_interactions': 5000.0,  # Track interactions
                'total_listening_time': 864000.0,  # 10 days in seconds
                'total_received_playtime': 432000.0,  # 5 days in seconds
                'total_earned_mccc': 25000.0,
                'total_spent_mccc': 5000.0
            }
            
            for field, value in balance_updates.items():
                try:
                    db.session.execute(text(f"""
                        UPDATE user 
                        SET {field} = :value 
                        WHERE id = 2
                    """), {"value": value})
                    print(f"  ✅ Set {field}: {value}")
                except Exception as update_error:
                    print(f"  ⚠️  Could not update {field}: {update_error}")
            
            db.session.commit()
            print("✅ MusicChain user balances updated")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating balances: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def connect_to_musicchain_system():
    """Connect MusicChain user ID 2 to MusicChain system"""
    
    print("\n💼 Connecting to MusicChain system...")
    
    with app.app_context():
        try:
            # Get MusicChain record
            musicchain = db.session.query(MusicChain).first()
            if not musicchain:
                print("❌ MusicChain record not found!")
                return False
            
            print(f"📊 Current MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            # Update MusicChain to include MusicChain user (ID 2)
            try:
                db.session.execute(text("""
                    UPDATE musicchain 
                    SET 
                        system_user_id = 2,
                        musicchain_user_id = 2,
                        notes = 'Connected to MusicChain system user ID 2',
                        last_updated = datetime('now')
                    WHERE id = 1
                """))
                print("✅ MusicChain connected to user ID 2")
            except Exception as link_error:
                print(f"⚠️  Could not link MusicChain: {link_error}")
            
            db.session.commit()
            
            return True
            
        except Exception as e:
            print(f"❌ Error connecting to MusicChain: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def create_musicchain_permissions():
    """Create MusicChain-specific permissions"""
    
    print("\n🔐 Creating MusicChain permissions...")
    
    with app.app_context():
        try:
            # Create MusicChain system permissions if tables exist
            permission_tables = [
                'musicchain_permissions',
                'system_permissions',
                'user_permissions'
            ]
            
            for table in permission_tables:
                try:
                    db.session.execute(text(f"""
                        INSERT OR REPLACE INTO {table} (
                            user_id, permission_type, can_manage_blocks,
                            can_manage_transactions, can_manage_musicchain,
                            can_manage_users, can_view_analytics,
                            created_at, updated_at
                        ) VALUES (
                            2, 'MUSICCHAIN_SYSTEM', 1, 1, 1, 1, 1,
                            datetime('now'), datetime('now')
                        )
                    """))
                    print(f"  ✅ Created permissions in {table}")
                except Exception as perm_error:
                    print(f"  ⚠️  Table {table} may not exist: {perm_error}")
            
            db.session.commit()
            print("✅ MusicChain permissions created")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating permissions: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_musicchain_setup():
    """Verify MusicChain user setup"""
    
    print("\n🔍 Verifying MusicChain user setup...")
    
    with app.app_context():
        try:
            # Check MusicChain user
            musicchain_user = db.session.query(User).filter_by(id=2).first()
            if musicchain_user:
                print("✅ MusicChain User (ID 2):")
                print(f"  - Username: {musicchain_user.username}")
                print(f"  - Email: {musicchain_user.email}")
                print(f"  - Admin: {musicchain_user.is_admin}")
                print(f"  - ME3R Flag: {getattr(musicchain_user, 'me3r_flag', 'Not set')}")
                print(f"  - Role: {getattr(musicchain_user, 'role', 'Not set')}")
                print(f"  - Badge: {musicchain_user.badge}")
                print(f"  - Tier: {musicchain_user.tier}")
                print(f"  - McCC Balance: {getattr(musicchain_user, 'mccc_balance', 'Not set')}")
                print(f"  - ITC Balance: {getattr(musicchain_user, 'itc_balance', 'Not set')}")
            
            # Check MusicChain connection
            musicchain = db.session.query(MusicChain).first()
            if musicchain:
                print("\n✅ MusicChain Record:")
                print(f"  - System User ID: {getattr(musicchain, 'system_user_id', 'Not set')}")
                print(f"  - MusicChain User ID: {getattr(musicchain, 'musicchain_user_id', 'Not set')}")
                print(f"  - Notes: {musicchain.notes}")
            
            print("\n🎉 MusicChain user setup verification completed!")
            
        except Exception as e:
            print(f"❌ Error during verification: {e}")
            traceback.print_exc()

def main():
    """Main function"""
    
    print("🚀 Starting MusicChain user ID 2 setup...")
    
    # Check current user
    current_user = check_musicchain_user()
    
    if current_user:
        # Setup permissions
        permissions_ok = setup_musicchain_permissions()
        
        # Give balances
        balances_ok = give_musicchain_balances()
        
        # Connect to MusicChain system
        connected = connect_to_musicchain_system()
        
        # Verify setup
        verify_musicchain_setup()
        
        if permissions_ok and balances_ok and connected:
            print("\n🎉 MusicChain user setup completed successfully!")
            print("💡 User ID 2 is now the MusicChain system user!")
            print("💼 Connected to MusicChain with system-level permissions!")
            print("🔐 Ready to manage the entire MusicChain ecosystem!")
        else:
            print("\n⚠️  Some issues occurred. Check the logs above.")
    else:
        print("\n❌ Failed to find MusicChain user ID 2!")

if __name__ == "__main__":
    main()
