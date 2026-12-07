"""
Update Pre-reserved User Emails

Updates the email addresses for the pre-reserved users.
"""
from app import app
from extensions import db
from blockchain_models import User

# Pre-reserved users email updates
EMAIL_UPDATES = [
    {
        'user_id': 13,
        'username': 'MusicChain',
        'new_email': 'michaelkowol.mail@gmx.de'
    },
    {
        'user_id': 31,
        'username': 'I3LACKOUT',
        'new_email': 'I3lackout@gmx.de'
    },
    {
        'user_id': 103,
        'username': '!iThreei3!',
        'new_email': 'michaelkowol3.mail@gmx.de'
    }
]


def update_prereserved_emails():
    """Update email addresses for pre-reserved users"""
    with app.app_context():
        print("📧 Updating pre-reserved user emails...")
        
        for update in EMAIL_UPDATES:
            user_id = update['user_id']
            username = update['username']
            new_email = update['new_email']
            
            # Get the user
            user = db.session.get(User, user_id)
            if not user:
                print(f"⚠️  User {username} (ID: {user_id}) not found. Skipping.")
                continue
            
            # Update email
            old_email = user.email
            user.email = new_email
            db.session.commit()
            
            print(f"✅ Updated {username} (ID: {user_id})")
            print(f"   Old email: {old_email}")
            print(f"   New email: {new_email}")
        
        print("\n🎉 Email updates complete!")


if __name__ == '__main__':
    update_prereserved_emails()
