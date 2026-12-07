#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/i3lackout/Documents/musicchaini3_backup_extracted')

from app import app, db, LiveSession

with app.app_context():
    session = LiveSession.query.get(6)
    if session:
        print(f"Session ID: {session.id}")
        print(f"Current is_active: {session.is_active}")
        print(f"Session title: {session.title}")
        print(f"Session host_id: {session.host_id}")
        
        # Set is_active to True
        session.is_active = True
        db.session.commit()
        
        print(f"Updated is_active to: {session.is_active}")
    else:
        print("Session not found")
