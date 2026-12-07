#!/usr/bin/env python3
"""
Create MusicChainI3 user account with id 2
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import User
from datetime import datetime

def create_musicchaini3_user():
    """Create MusicChainI3 user account with id 2"""

    print("🔧 Creating MusicChainI3 user account with id 2...")

    with app.app_context():
        try:
            # Check if user with id 2 already exists
            existing_user = db.session.query(User).filter_by(id=2).first()
            if existing_user:
                if existing_user.username == "MusicChainI3":
                    print(f"✅ MusicChainI3 user already exists with id 2")
                    return True
                else:
                    print(f"⚠️  User with id 2 exists but has wrong username: {existing_user.username}")
                    print(f"🔧 Updating to MusicChainI3...")
                    existing_user.username = "MusicChainI3"
                    existing_user.email = "musicchaini3@musicchain.system"
                    existing_user.is_admin = True
                    existing_user.is_active = True
                    db.session.commit()
                    print(f"✅ Updated user id 2 to MusicChainI3")
                    return True
            
            # Create MusicChainI3 user
            musicchaini3_user = User(
                id=2,
                username="MusicChainI3",
                email="musicchaini3@musicchain.system",
                password_hash="musicchaini3_system_hash",  # This should be a proper hash in production
                is_admin=True,
                is_active=True,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            db.session.add(musicchaini3_user)
            db.session.commit()
            
            print(f"✅ Created MusicChainI3 user account with id 2")
            print(f"   Username: {musicchaini3_user.username}")
            print(f"   Email: {musicchaini3_user.email}")
            print(f"   Admin: {musicchaini3_user.is_admin}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating MusicChainI3 user: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

if __name__ == '__main__':
    try:
        success = create_musicchaini3_user()
        if success:
            print("\n🎉 MusicChainI3 user created successfully!")
            sys.exit(0)
        else:
            print("\n❌ Failed to create MusicChainI3 user")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
