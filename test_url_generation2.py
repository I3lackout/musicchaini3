#!/usr/bin/env python3
"""
Test script to check URL generation for live_session routes
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app

def test_url_generation():
    """Test URL generation for live_session routes"""
    with app.app_context():
        print("🔍 Testing URL generation...\n")
        
        # Test live_session_view URL
        try:
            url = url_for('live_session_view', session_id=2)
            print(f"✅ live_session_view URL: {url}")
        except Exception as e:
            print(f"❌ Error building live_session_view URL: {e}")
        
        # Test live_session_discovery_new URL
        try:
            url = url_for('live_session_discovery_new')
            print(f"✅ live_session_discovery_new URL: {url}")
        except Exception as e:
            print(f"❌ Error building live_session_discovery_new URL: {e}")
        
        # Test live_session_discovery_new with genre
        try:
            url = url_for('live_session_discovery_new', genre='music')
            print(f"✅ live_session_discovery_new with genre URL: {url}")
        except Exception as e:
            print(f"❌ Error building live_session_discovery_new with genre URL: {e}")

if __name__ == "__main__":
    from flask import url_for
    print("🧪 Testing URL generation for live_session routes\n")
    print("=" * 60)
    
    test_url_generation()
    
    print("\n" + "=" * 60)
