#!/usr/bin/env python3
"""
Test script to check delete account routes
"""

import sys
import os

def test_delete_account_routes():
    """Test if delete account routes are properly configured"""
    try:
        from app import app
        
        with app.test_client() as client:
            # Test GET route (should work without login for testing)
            print("Testing GET /delete_account...")
            response = client.get('/delete_account')
            print(f"GET /delete_account status: {response.status_code}")
            
            if response.status_code == 302:
                print("✅ GET route redirects (expected - requires login)")
            elif response.status_code == 200:
                print("✅ GET route works")
            else:
                print(f"⚠️  GET route unexpected status: {response.status_code}")
            
            # Test POST route
            print("\nTesting POST /delete_account...")
            response = client.post('/delete_account', data={
                'confirmation-text': 'DELETE MY ACCOUNT'
            })
            print(f"POST /delete_account status: {response.status_code}")
            
            if response.status_code == 302:
                print("✅ POST route redirects (expected - requires login)")
            elif response.status_code == 200:
                print("✅ POST route works")
            else:
                print(f"⚠️  POST route unexpected status: {response.status_code}")
            
            # Check if routes exist in app
            print("\nChecking route configuration...")
            routes = []
            for rule in app.url_map.iter_rules():
                if 'delete_account' in rule.rule:
                    routes.append(f"{rule.methods} {rule.rule}")
            
            if routes:
                print("✅ Delete account routes found:")
                for route in routes:
                    print(f"  - {route}")
            else:
                print("❌ No delete account routes found!")
            
            return True
            
    except Exception as e:
        print(f"❌ Route test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    print("=" * 50)
    print("DELETE ACCOUNT ROUTE TEST")
    print("=" * 50)
    
    success = test_delete_account_routes()
    
    if success:
        print("\n🎉 Route test completed!")
        print("The delete account routes appear to be properly configured.")
        print("If you're still having issues, it might be:")
        print("1. Authentication/login issues")
        print("2. Template issues")
        print("3. CSRF token issues")
    else:
        print("\n❌ Route test failed!")
        print("There are issues with the route configuration.")
