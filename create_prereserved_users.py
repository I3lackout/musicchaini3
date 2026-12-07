"""
Create Pre-reserved Users

Creates the special pre-reserved user accounts in the database.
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


def create_prereserved_users():
    """Create pre-reserved user accounts"""
    with app.app_context():
        print("👤 Creating pre-reserved users...")
        
        for user_config in PRERESERVED_USERS:
            user_id = user_config['user_id']
            username = user_config['username']
            email = user_config['email']
            password = user_config['password']
            
            # Check if user already exists
            existing_user = User.query.filter_by(username=username).first()
            if existing_user:
                print(f"ℹ️  User {username} already exists. Skipping.")
                continue
            
            # Check if user_id is already taken
            existing_by_id = User.query.get(user_id)
            if existing_by_id:
                print(f"⚠️  User ID {user_id} already taken by {existing_by_id.username}. Skipping.")
                continue
            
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
    create_prereserved_users()
