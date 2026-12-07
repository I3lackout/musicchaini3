#!/usr/bin/env python3
"""
Setup users correctly using only existing columns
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

def check_user_schema():
    """Check the actual user table schema"""
    
    print("🔍 Checking user table schema...")
    
    with app.app_context():
        try:
            schema = db.session.execute(text("PRAGMA table_info(user)")).fetchall()
            columns = []
            print("📋 User table columns:")
            for col in schema:
                col_name = col[1]
                col_type = col[2]
                nullable = col[3]  # 0 = NOT NULL, 1 = NULL
                columns.append(col_name)
                nullable_str = "NULL" if nullable == 1 else "NOT NULL"
                print(f"  - {col_name} ({col_type}) {nullable_str}")
            
            return columns
            
        except Exception as e:
            print(f"❌ Error checking schema: {e}")
            traceback.print_exc()
            return []

def update_existing_users():
    """Update existing users to correct IDs and roles"""
    
    print("\n🔧 Updating existing users...")
    
    with app.app_context():
        try:
            # Get existing users
            users = db.session.execute(text("""
                SELECT id, username, email, is_admin 
                FROM user 
                ORDER BY id
            """)).fetchall()
            
            print("📋 Current users:")
            for user_id, username, email, is_admin in users:
                admin_status = "ADMIN" if is_admin else "USER"
                print(f"  - ID {user_id}: {username} ({email}) [{admin_status}]")
            
            # Update MusicChain user (currently ID 3) to be ID 0
            print("\n📝 Moving MusicChain user to ID 0...")
            
            # First, delete any user with ID 0 if it exists
            db.session.execute(text("DELETE FROM user WHERE id = 0"))
            
            # Move MusicChain user from ID 3 to ID 0
            db.session.execute(text("""
                UPDATE user 
                SET id = 0 
                WHERE username = 'MusicChain'
            """))
            
            # Update I3LACKOUT user (currently ID 4) to be ID 1
            print("📝 Moving I3LACKOUT user to ID 1...")
            
            # First, delete any user with ID 1 if it exists
            db.session.execute(text("DELETE FROM user WHERE id = 1"))
            
            # Move I3LACKOUT user from ID 4 to ID 1
            db.session.execute(text("""
                UPDATE user 
                SET id = 1,
                    is_admin = 1,
                    badge = 'Diamond',
                    tier = 'Diamond'
                WHERE username = 'I3LACKOUT'
            """))
            
            # Update TestUser to remain as regular user
            print("📝 Keeping TestUser as regular user...")
            db.session.execute(text("""
                UPDATE user 
                SET is_admin = 0,
                    badge = 'Iron',
                    tier = 'Iron'
                WHERE username = 'TestUser'
            """))
            
            db.session.commit()
            print("✅ User IDs updated successfully!")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating users: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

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
                'total_received_playtime': 43200.0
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
            
            print(f"📊 MusicChain state:")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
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
            # Check all users
            users = db.session.execute(text("""
                SELECT id, username, email, is_admin, badge, tier
                FROM user 
                ORDER BY id
            """)).fetchall()
            
            print("📋 Final User Setup:")
            for user_id, username, email, is_admin, badge, tier in users:
                user_type = "SYSTEM" if user_id == 0 else ("ADMIN" if is_admin else "USER")
                print(f"  ✅ ID {user_id} [{user_type}]: {username}")
                print(f"     Email: {email}")
                print(f"     Admin: {is_admin}")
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
    
    print("🚀 Starting simple user setup...")
    
    # Check user schema first
    columns = check_user_schema()
    
    # Update existing users
    users_updated = update_existing_users()
    
    if users_updated:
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
