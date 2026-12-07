#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/i3lackout/Documents/musicchaini3_backup_extracted')

from app import app, db, LiveSession

with app.app_context():
    session = LiveSession.query.get(6)
    print('Session exists:', session is not None)
    if session:
        print('Session title:', session.title)
        print('Session active:', session.is_active)
        print('Session host_id:', session.host_id)
    else:
        print('Session not found')
