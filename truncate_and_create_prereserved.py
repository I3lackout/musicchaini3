"""
Truncate User Table and Create Pre-reserved Users

Truncates the user table and creates the special pre-reserved user accounts with specific IDs.
"""
from app import app
from extensions import db
from blockchain_models import User
from werkzeug.security import generate_password_hash

# Pre-reserved users configuration
PRERESERVED_USERS = [
    {
        'user_id': 13,
        'username': 'MusicChain',
        'email': 'musicchain@system.local',
        'password': 'MusicChain2026!',
        'reason': 'Pre-reserved system admin account'
    },
    {
        'user_id': 31,
        'username': 'I3LACKOUT',
        'email': 'i3lackout@system.local',
        'password': 'I3LACKOUT2026!',
        'reason': 'Pre-reserved admin account'
    },
    {
        'user_id': 103,
        'username': '!iThreei3!',
        'email': 'ithreei3@system.local',
        'password': '!iThreei3!2026!',
        'reason': 'Pre-reserved admin account'
    }
]


def truncate_and_create_prereserved():
    """Truncate user table and create pre-reserved users"""
    with app.app_context():
        print("⚠️  TRUNCATING USER TABLE - THIS WILL DELETE ALL USERS!")
        print("⚠️  Press Ctrl+C to cancel, or wait 5 seconds to continue...")
        
        import time
        time.sleep(5)
        
        # Truncate user table
        print("🗑️  Truncating user table...")
        db.session.execute(db.text("SET FOREIGN_KEY_CHECKS = 0"))
        db.session.execute(db.text("TRUNCATE TABLE user"))
        db.session.execute(db.text("SET FOREIGN_KEY_CHECKS = 1"))
        db.session.commit()
        print("✅ User table truncated")
        
        # Reset auto-increment
        db.session.execute(db.text("ALTER TABLE user AUTO_INCREMENT = 1"))
        db.session.commit()
        print("✅ Auto-increment reset")
        
        # Create pre-reserved users
        print("\n👤 Creating pre-reserved users...")
        
        for user_config in PRERESERVED_USERS:
            user_id = user_config['user_id']
            username = user_config['username']
            email = user_config['email']
            password = user_config['password']
            
            # Create the user with specific ID
            user = User(
                id=user_id,
                username=username,
                email=email,
                password_hash=generate_password_hash(password),
                is_admin=True,
                is_verified=True
            )
            db.session.add(user)
            db.session.commit()
            
            print(f"✅ Created user {username} (ID: {user_id})")
            print(f"   Email: {email}")
            print(f"   Password: {password}")
        
        print("\n🎉 Pre-reserved users creation complete!")


if __name__ == '__main__':
    truncate_and_create_prereserved()
