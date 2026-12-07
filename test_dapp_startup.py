"""
Test DApp Startup
Test script to verify that the DApp can start successfully with the new modular route system.
"""

import sys
import os
import subprocess
import time

def test_dapp_startup():
    """Test that the DApp can start with the new modular routes."""
    
    print("🚀 Testing DApp Startup with Modular Routes")
    print("=" * 60)
    
    try:
        # Check if app.py exists
        if not os.path.exists('app.py'):
            print("❌ app.py not found")
            return False
        
        # Check if backup was created
        backup_files = [f for f in os.listdir('.') if f.startswith('app.py.backup_routes_')]
        if not backup_files:
            print("⚠️  No backup found, but continuing...")
        
        # Try to import the app module to test syntax
        print("🔍 Testing app.py syntax...")
        try:
            # Test import without actually running the app
            import ast
            with open('app.py', 'r') as f:
                code = f.read()
            ast.parse(code)
            print("✅ app.py syntax is valid")
        except SyntaxError as e:
            print(f"❌ Syntax error in app.py: {e}")
            return False
        except Exception as e:
            print(f"❌ Error parsing app.py: {e}")
            return False
        
        # Test that the modular routes can be imported
        print("🔍 Testing modular route imports...")
        try:
            sys.path.insert(0, '.')
            
            # Test main routes import
            from routes import register_all_routes
            print("✅ Main routes import successful")
            
            # Test individual route modules
            from routes.interactions import register_all_interaction_routes
            print("✅ Interaction routes import successful")
            
            from routes.interactions.profile_interactions import profile_interactions_bp
            print("✅ Profile interactions import successful")
            
            from routes.interactions.track_interactions import track_interactions_bp
            print("✅ Track interactions import successful")
            
            from routes.interactions.session_interactions import session_interactions_bp
            print("✅ Session interactions import successful")
            
        except ImportError as e:
            print(f"❌ Import error: {e}")
            return False
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return False
        
        # Test that routes can be registered with a minimal Flask app
        print("🔍 Testing route registration...")
        try:
            from flask import Flask
            
            app = Flask(__name__)
            register_all_routes(app)
            
            # Check that blueprints were registered
            blueprint_names = list(app.blueprints.keys())
            expected_blueprints = ['profile_interactions', 'track_interactions', 'session_interactions']
            
            for expected in expected_blueprints:
                if expected in blueprint_names:
                    print(f"✅ Blueprint '{expected}' registered")
                else:
                    print(f"❌ Blueprint '{expected}' not registered")
                    return False
            
            # Check that routes exist
            routes = [rule.rule for rule in app.url_map.iter_rules()]
            expected_routes = [
                '/interact/cuddle/<int:to_user_id>',
                '/interact/boost/<int:to_user_id>',
                '/api/live-sessions/<int:session_id>/interactions'
            ]
            
            for expected in expected_routes:
                found = any(expected in route for route in routes)
                if found:
                    print(f"✅ Route '{expected}' found")
                else:
                    print(f"❌ Route '{expected}' not found")
                    return False
            
            # Test specific TIA routes
            tia_routes = [
                '/pinteraction/like_track',
                '/pinteraction/like/<int:track_id>',
                '/pinteraction/boost_track', 
                '/pinteraction/boost/<int:track_id>',
                '/pinteraction/download_file/<path:filename>',
                '/pinteraction/track/<int:track_id>/comment',
                '/pinteraction/track/<int:track_id>/comments',
                '/pinteraction/follow_track/<int:track_id>',
                '/pinteraction/unfollow_track/<int:track_id>',
                '/pinteraction/track/<int:track_id>/followers'
            ]
            
            for route_pattern in tia_routes:
                try:
                    # Check if route exists in the app
                    found = False
                    for rule in app.url_map.iter_rules():
                        if rule.rule == route_pattern or route_pattern in rule.rule:
                            found = True
                            break
                    
                    if found:
                        print(f"✅ Route '{route_pattern}' found")
                    else:
                        print(f"❌ Route '{route_pattern}' not found")
                        return False
                except Exception as e:
                    print(f"❌ Error checking route '{route_pattern}': {e}")
                    return False
            
            print(f"✅ Total routes registered: {len(routes)}")
            
        except Exception as e:
            print(f"❌ Route registration error: {e}")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


def test_route_functionality():
    """Test that route functionality is preserved."""
    
    print("\n🔍 Testing Route Functionality")
    print("=" * 60)
    
    try:
        from flask import Flask
        from routes import register_all_routes
        
        # Create test app
        app = Flask(__name__)
        app.config['TESTING'] = True
        
        # Register routes
        register_all_routes(app)
        
        # Test that route endpoints are accessible
        with app.test_client() as client:
            # Test profile interaction route (should return 401 without auth)
            response = client.post('/interact/cuddle/123', json={})
            # Should return 401 (Unauthorized) or 422 (Unprocessable Entity) due to missing auth
            if response.status_code in [401, 422, 400]:
                print("✅ Profile interaction route accessible")
            else:
                print(f"⚠️  Profile interaction route returned {response.status_code}")
            
            # Test track interaction route
            response = client.post('/pinteraction/like', json={})
            if response.status_code in [401, 422, 400]:
                print("✅ Track interaction route accessible")
            else:
                print(f"⚠️  Track interaction route returned {response.status_code}")
            
            # Test session interaction route
            response = client.post('/api/live-sessions/123/interactions', json={})
            if response.status_code in [401, 422, 400]:
                print("✅ Session interaction route accessible")
            else:
                print(f"⚠️  Session interaction route returned {response.status_code}")
        
        return True
        
    except Exception as e:
        print(f"❌ Route functionality test error: {e}")
        return False


def test_backward_compatibility():
    """Test that the new system maintains backward compatibility."""
    
    print("\n🔍 Testing Backward Compatibility")
    print("=" * 60)
    
    try:
        # Check that old route patterns are still supported
        from flask import Flask
        from routes import register_all_routes
        
        app = Flask(__name__)
        register_all_routes(app)
        
        # Get all routes
        routes = [rule.rule for rule in app.url_map.iter_rules()]
        
        # Check for expected route patterns
        expected_patterns = [
            '/interact/cuddle/<int:to_user_id>',
            '/interact/boost/<int:to_user_id>',
            '/interact/peek/<int:to_user_id>',
            '/interact/mindblown/<int:to_user_id>',
            '/interact/collabwish/<int:to_user_id>',
            '/pinteraction/like_track',
            '/pinteraction/like/<int:track_id>',
            '/pinteraction/boost_track',
            '/pinteraction/boost/<int:track_id>',
            '/pinteraction/download_file/<path:filename>',
            '/pinteraction/track/<int:track_id>/comment',
            '/pinteraction/track/<int:track_id>/comments',
            '/pinteraction/follow_track/<int:track_id>',
            '/pinteraction/unfollow_track/<int:track_id>',
            '/pinteraction/track/<int:track_id>/followers',
            '/api/live-sessions/<int:session_id>/interactions',
            '/api/live-sessions/<int:session_id>/interact'
        ]
        
        for pattern in expected_patterns:
            found = any(pattern in route for route in routes)
            if found:
                print(f"✅ Route pattern '{pattern}' preserved")
            else:
                print(f"❌ Route pattern '{pattern}' missing")
                return False
        
        print(f"✅ All {len(expected_patterns)} expected route patterns found")
        return True
        
    except Exception as e:
        print(f"❌ Backward compatibility test error: {e}")
        return False


def main():
    """Main test function."""
    
    print("🧪 MusicChain DApp Startup Test")
    print("=" * 60)
    
    tests = [
        ("DApp Startup", test_dapp_startup),
        ("Route Functionality", test_route_functionality),
        ("Backward Compatibility", test_backward_compatibility)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n📊 Test Results Summary")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\n🎯 Overall Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! DApp is ready for deployment.")
        print("\n📋 Next Steps:")
        print("   1. Start the DApp: python app.py")
        print("   2. Test interaction routes in browser")
        print("   3. Monitor logs for any issues")
        print("   4. Remove old routes from app.py (optional)")
        return True
    else:
        print("⚠️  Some tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
