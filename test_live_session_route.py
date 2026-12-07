#!/usr/bin/env python3
"""
Test script to check if the live_session view route is registered
and if session ID 2 exists in the database
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import LiveSession

def test_route_registration():
    """Check if the route is registered"""
    with app.app_context():
        print("🔍 Checking route registration...")
        routes = [rule.rule for rule in app.url_map.iter_rules()]
        
        # Look for the live_session view route
        live_session_routes = [r for r in routes if 'live_session' in r and 'view' in r]
        
        print(f"   Found {len(live_session_routes)} live_session routes with 'view':")
        for route in live_session_routes:
            print(f"     - {route}")
        
        if "/live_session/<int:session_id>/view" in routes:
            print("   ✅ Route is registered")
            return True
        else:
            print("   ❌ Route is NOT registered")
            return False

def test_session_exists():
    """Check if session ID 2 exists in the database"""
    with app.app_context():
        print("\n🔍 Checking if session ID 2 exists...")
        session = LiveSession.query.get(2)
        
        if session:
            print(f"   ✅ Session found:")
            print(f"     - ID: {session.id}")
            print(f"     - Title: {session.title}")
            print(f"     - Host ID: {session.host_id}")
            print(f"     - Is Active: {session.is_active}")
            return True
        else:
            print("   ❌ Session ID 2 does NOT exist")
            
            # Check what sessions do exist
            print("\n   Available sessions:")
            sessions = LiveSession.query.limit(10).all()
            for s in sessions:
                print(f"     - ID: {s.id}, Title: {s.title}, Active: {s.is_active}")
            
            return False

if __name__ == "__main__":
    print("🧪 Testing live_session view route\n")
    print("=" * 60)
    
    route_ok = test_route_registration()
    session_ok = test_session_exists()
    
    print("\n" + "=" * 60)
    print("📊 Summary:")
    print(f"   Route registered: {'✅' if route_ok else '❌'}")
    print(f"   Session ID 2 exists: {'✅' if session_ok else '❌'}")
    
    if route_ok and session_ok:
        print("\n✅ Both route and session exist - issue might be elsewhere")
    elif not route_ok:
        print("\n❌ Route is not registered - check app.py deployment")
    elif not session_ok:
        print("\n❌ Session ID 2 does not exist - user needs to access a valid session")
