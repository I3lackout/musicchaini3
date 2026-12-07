#!/usr/bin/env python3
"""
Test script to check if the live_session_view route handler is working
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from blockchain_models import LiveSession, User
from extensions import db

def test_route_handler():
    """Test the route handler logic directly"""
    with app.app_context():
        print("🔍 Testing route handler logic\n")
        
        # Get session 2
        session = db.session.get(LiveSession, 2)
        if not session:
            print("❌ Session 2 not found in database")
            return
        
        print(f"✅ Session found: {session.title}")
        print(f"   Host ID: {session.host_id}")
        print(f"   Is Active: {session.is_active}")
        print(f"   Start Time: {session.start_time}")
        
        # Get host user
        host = db.session.get(User, session.host_id)
        if not host:
            print(f"❌ Host user {session.host_id} not found")
            return
        
        print(f"✅ Host user: {host.username}")
        
        # Test validate_session_access
        from live_session_duration_manager import validate_session_access
        can_access, session_obj, error_message = validate_session_access(2, session.host_id)
        
        print(f"\n🔍 validate_session_access result:")
        print(f"   Can access: {can_access}")
        print(f"   Session object: {session_obj}")
        print(f"   Error message: {error_message}")
        
        if can_access:
            print("\n✅ Session access should work - route should render")
        else:
            print(f"\n❌ Session access denied - route will redirect with error: {error_message}")

if __name__ == "__main__":
    print("🧪 Testing live_session_view route handler\n")
    print("=" * 60)
    
    test_route_handler()
    
    print("\n" + "=" * 60)
