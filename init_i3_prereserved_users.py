"""
Initialize Pre-reserved i3 Users

Creates i3 profiles for special pre-reserved users with elevated roles.
"""
from app import app
from extensions import db
from blockchain_models import User, UserI3Profile, UserI3Block
from i3_helpers import log_i3_event

# Pre-reserved users configuration
PRERESERVED_USERS = [
    {
        'user_id': 13,
        'username': 'MusicChain',
        'primary_role': 'Admin',
        'i3_code': 13,
        'state': 'verified',
        'trust_score': 10.0,
        'permissions': {
            'can_stream': True,
            'can_upload': True,
            'can_trade': True,
            'can_moderate': True,
            'can_admin': True,
            'can_manage_users': True
        },
        'reason': 'Pre-reserved system admin account'
    },
    {
        'user_id': 31,
        'username': 'I3LACKOUT',
        'primary_role': 'Admin',
        'i3_code': 31,
        'state': 'verified',
        'trust_score': 10.0,
        'permissions': {
            'can_stream': True,
            'can_upload': True,
            'can_trade': True,
            'can_moderate': True,
            'can_admin': True,
            'can_manage_users': True
        },
        'reason': 'Pre-reserved admin account'
    },
    {
        'user_id': 103,
        'username': '!iThreei3!',
        'primary_role': 'Admin',
        'i3_code': 103,
        'state': 'verified',
        'trust_score': 10.0,
        'permissions': {
            'can_stream': True,
            'can_upload': True,
            'can_trade': True,
            'can_moderate': True,
            'can_admin': True,
            'can_manage_users': True
        },
        'reason': 'Pre-reserved admin account'
    }
]


def init_prereserved_users():
    """Initialize i3 profiles for pre-reserved users"""
    with app.app_context():
        print("🔐 Initializing pre-reserved i3 users...")
        
        for user_config in PRERESERVED_USERS:
            user_id = user_config['user_id']
            username = user_config['username']
            
            # Check if user exists
            user = db.session.get(User, user_id)
            if not user:
                print(f"⚠️  User {username} (ID: {user_id}) not found in database. Skipping.")
                continue
            
            # Check if profile already exists
            existing_profile = db.session.get(UserI3Profile, user_id)
            if existing_profile:
                print(f"ℹ️  Profile for {username} (ID: {user_id}) already exists. Skipping.")
                continue
            
            # Create the profile
            profile = UserI3Profile(
                user_id=user_id,
                primary_role=user_config['primary_role'],
                i3_code=user_config['i3_code'],
                state=user_config['state'],
                trust_score=user_config['trust_score'],
                permissions=user_config['permissions']
            )
            db.session.add(profile)
            db.session.commit()
            
            # Log the profile creation event
            log_i3_event(
                user_id=user_id,
                event_type='state_change',
                old_value=None,
                new_value={
                    'state': user_config['state'],
                    'role': user_config['primary_role'],
                    'trust_score': user_config['trust_score'],
                    'i3_code': user_config['i3_code']
                },
                reason=user_config['reason']
            )
            
            print(f"✅ Created i3 profile for {username} (ID: {user_id})")
            print(f"   Role: {user_config['primary_role']}")
            print(f"   State: {user_config['state']}")
            print(f"   Trust Score: {user_config['trust_score']}")
            print(f"   i3 Code: {user_config['i3_code']}")
        
        print("\n🎉 Pre-reserved i3 users initialization complete!")


if __name__ == '__main__':
    init_prereserved_users()
