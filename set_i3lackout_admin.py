#!/usr/bin/env python3
"""
Set user id 1 (I3LACKOUT) is_admin flag to true
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import User

def set_i3lackout_admin():
    """Set user id 1 (I3LACKOUT) is_admin flag to true"""
    
    print("🔧 Setting user id 1 (I3LACKOUT) is_admin flag to true...")
    
    with app.app_context():
        try:
            # Check if user with id 1 exists
            user = db.session.query(User).filter_by(id=1).first()
            if not user:
                print(f"⚠️  User with id 1 does not exist")
                return False
            
            print(f"   Found user: {user.username}")
            print(f"   Current is_admin status: {user.is_admin}")
            
            # Set is_admin to true
            user.is_admin = True
            db.session.commit()
            
            print(f"✅ Set is_admin to True for user id 1 (I3LACKOUT)")
            print(f"   Username: {user.username}")
            print(f"   Email: {user.email}")
            print(f"   Admin: {user.is_admin}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error setting is_admin flag: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

if __name__ == '__main__':
    try:
        success = set_i3lackout_admin()
        if success:
            print("\n🎉 I3LACKOUT admin flag set successfully!")
            sys.exit(0)
        else:
            print("\n❌ Failed to set admin flag")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
