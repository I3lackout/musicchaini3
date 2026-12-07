#!/usr/bin/env python3
"""
Set !iThreeI3! user as admin
"""

import sys
sys.path.insert(0, '/home/i3lackout/Documents/musicchaini3_backup_extracted')

from app import app, db, User

with app.app_context():
    # Find the user with username !iThreeI3!
    user = User.query.filter_by(username='!iThreeI3!').first()
    
    if user:
        user.is_admin = True
        db.session.commit()
        print(f"✅ Set is_admin=True for user {user.username} (ID: {user.id})")
    else:
        print(f"❌ User !iThreeI3! not found")
        
        # Try to find by ID 2 or 3
        for user_id in [2, 3]:
            user = User.query.filter_by(id=user_id).first()
            if user:
                user.is_admin = True
                db.session.commit()
                print(f"✅ Set is_admin=True for user {user.username} (ID: {user.id})")
                break
