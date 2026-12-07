#!/usr/bin/env python3
"""
Test script to check validate_session_access for session ID 2
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from live_session_duration_manager import validate_session_access
from blockchain_models import User

def test_validate_access():
    """Test validate_session_access for session ID 2"""
    with app.app_context():
        print("🔍 Testing validate_session_access for session ID 2\n")
        
        # Test with user ID 2 (the host)
        user_id = 2
        can_access, session_obj, error_message = validate_session_access(2, user_id)
        
        print(f"User ID: {user_id}")
        print(f"Can access: {can_access}")
        print(f"Session object: {session_obj}")
        print(f"Error message: {error_message}")
        
        if session_obj:
            print(f"\nSession details:")
            print(f"  ID: {session_obj.id}")
            print(f"  Title: {session_obj.title}")
            print(f"  Host ID: {session_obj.host_id}")
            print(f"  Is Active: {session_obj.is_active}")
            print(f"  Start Time: {session_obj.start_time}")
            print(f"  Ended At: {session_obj.ended_at}")
        
        # Check if user exists
        user = User.query.get(user_id)
        if user:
            print(f"\nUser details:")
            print(f"  ID: {user.id}")
            print(f"  Username: {user.username}")
            print(f"  Is deleted: {user.is_deleted}")
        else:
            print(f"\nUser ID {user_id} not found")

if __name__ == "__main__":
    print("🧪 Testing validate_session_access for session ID 2\n")
    print("=" * 60)
    
    test_validate_access()
    
    print("\n" + "=" * 60)
